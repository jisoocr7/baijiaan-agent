"""Public checks on a fresh synthetic household. Fail closed before any write."""

import argparse
import json
import time
import uuid
import hashlib

import httpx
from websockets.sync.client import connect

SCENARIOS = {
    "morning_anomaly_elder_ok": "openjiuwen_agent",
    "co_emergency_bypass": "urgent_bypass_llm",
    "scam_call_warning": "openjiuwen_agent",
    "scam_transfer_warning": "openjiuwen_agent",
    "prompt_injection_defense": "guardrail_blocked",
    "daily_greeting_report": "openjiuwen_agent",
    "mmwave_self_check_fault": "rule_fast_path",
    "morning_anomaly_no_reply": "openjiuwen_agent",
}


def require(ok, label):
    if not ok:
        raise RuntimeError(label)


def verify(client, base):
    key = uuid.uuid4().hex
    client.headers["X-BaiJiaAn-Demo"] = key
    uid = "verify_" + hashlib.sha256(key.encode()).hexdigest()[:32]
    params = {"user_id": uid}
    print("Synthetic household", uid, flush=True)

    def get(path):
        return client.get(path).raise_for_status().json()

    def post(path, payload=None):
        result = client.post("/api/v1/" + path, params=params, json=payload).raise_for_status().json()
        require(result.get("ok") and not result.get("feishu_notified"), path)
        return result

    health = client.get("/health", params=params).raise_for_status().json()
    require(health.get("verification_silent") is True, "No server-side silence guarantee. Aborted.")
    require(health["openjiuwen_version"] == "0.1.21" and health["llm_configured"], "environment")
    require(get("/")["status"] == "running" and not get("/health")["verification_silent"], "root")
    require(set(SCENARIOS) <= {s["scenario_id"] for s in get("/api/v1/scenarios")["scenarios"]}, "catalog")
    start = get("/api/v1/metrics")["verification_suppressed"]
    print("PASS health, catalog, notification isolation", health["mode"], flush=True)
    ws_url = base.replace("http", "ws", 1) + "/ws/events/" + uid
    with connect(ws_url, additional_headers={"X-BaiJiaAn-Demo": key}, open_timeout=8, close_timeout=3, proxy=None) as ws:
        snap=json.loads(ws.recv(timeout=8))
        require(snap["kind"] == "snapshot" and snap["data"]["elder"]["user_id"]==uid,"WS session")
        for scenario, route in SCENARIOS.items():
            t0 = time.monotonic()
            r = post("scenarios/" + scenario + "/trigger")
            require(r["route"] == route and r["traces"], scenario)
            alert = r.get("active_alert") or {}
            if alert:
                require(alert["user_id"] == uid, "household isolation")
            if scenario.startswith("morning"):
                wf = [t["workflow_status"] for t in r["traces"] if t.get("workflow_status")]
                require(wf[-1] == alert["status"], "workflow state mismatch")
                models = [t for t in r["traces"] if t["stage"].startswith("ReActAgent")]
                require(
                    len(models) == 2
                    and all(
                        t["model"] == health["llm_model"] or t["model"] == health["llm_fast_model"]
                        for t in models
                    ),
                    "model fallback",
                )
                print("  workflow", wf, "tools", models[0]["tool_calls"], flush=True)
                if scenario.endswith("no_reply"):
                    require(
                        wf == ["WAITING_ELDER_REPLY", "WAITING_PHONE_CONFIRM", "WAITING_CHILD_CONFIRM"],
                        "timeouts",
                    )
                    require("check_sensor_health" in models[0]["tool_calls"], "missing model sensor check")
                else:
                    require(alert["resolved"], "safe")
            if scenario == "co_emergency_bypass":
                require(alert["level"] == 4 and not alert["resolved"], "CO bypass")
            if scenario == "scam_call_warning":
                require(alert.get("status") == "CALL_RISK_ADVISORY" and alert["level"] == 3, "call risk")
            if scenario == "mmwave_self_check_fault":
                require("device_fault" in r["summary"], "radar")
            print("PASS", scenario, route, round(time.monotonic() - t0, 3), "s", flush=True)

        def reply(text):
            return post(
                "alerts/" + alert["alert_id"] + "/elder-reply", {"reply_text": text, "channel": "web_sim"}
            )

        require(not reply("还不知道")["is_safe"], "ambiguous")
        require(reply("我今天起晚了，好着呢")["is_safe"], "safe confirmation")
        require(get("/api/v1/dashboard/" + uid)["active_alert"]["resolved"], "dashboard")
        require(get("/api/v1/weekly-report/" + uid)["weekly_brief"], "weekly")
        require(get("/api/v1/memory/" + uid), "memory")
        consent = "/api/v1/consent/" + uid
        for flag in (False, True):
            updated = client.patch(consent, json={"money_guard": flag}).raise_for_status().json()
            require(updated["money_guard"] == flag, "consent")
        print("PASS ambiguous reply, safe confirmation, dashboard, report, memory, consent", flush=True)

        def event(kind, **fields):
            return post(
                "events", {"user_id": uid, "source": "verification", "type": kind, "payload": fields}
            )

        require("device_fault" in event("power", state="unavailable")["summary"], "offline")
        require(event("power", power_w=15)["route"] == "rule_fast_path", "recovery")
        require("AUTO_RESOLVED_BY_ACTIVITY" in event("morning_check")["traces"][-1]["detail"], "activity")
        sos = reply("我摔倒了，救命")["alert"]
        require(sos["category"] == "sos" and sos["level"] == 4 and not sos["resolved"], "SOS")
        child = post("alerts/" + sos["alert_id"] + "/child-action", {"action": "callback_confirmed_safe"})
        require(child["alert"]["resolved"], "family acknowledgement")
        kinds = []
        for _ in range(32):
            kinds.append(json.loads(ws.recv(timeout=8))["kind"])
            if kinds[-1] == "child_action":
                break
        require(
            {"morning_guard", "device_update", "elder_reply", "emergency_alert", "child_action"}
            <= set(kinds),
            "WS updates",
        )
        print("PASS device offline/recovery, activity, SOS, family, WS events", len(kinds), flush=True)
    post("demo/reset")
    metrics = get("/api/v1/metrics")
    blocked = metrics["verification_suppressed"] - start
    require(blocked >= 5 and "quota" in metrics, "notification counter")
    print("PASS server suppressed", blocked, "notifications", flush=True)

    def rpc(method, rpc_params):
        data = (
            client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": rpc_params})
            .raise_for_status()
            .json()
        )
        return data["result"]

    require(
        rpc(
            "initialize",
            {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "verify", "version": "1"},
            },
        )["serverInfo"]["version"]
        == "1.0.1",
        "MCP initialize",
    )
    require(len(rpc("tools/list", {})["tools"]) == 3, "MCP tools")
    for name, args in [
        (
            "route_iot_event",
            {"subject_id": uid, "device_id": uid, "event_type": "co_alarm", "source": "fixture"},
        ),
        ("check_sensor_health", {"device_id": uid, "numeric_value": 12}),
        ("get_iot_routing_metrics", {}),
    ]:
        r = rpc("tools/call", {"name": name, "arguments": args})
        require(not r["isError"], name)
        if name == "route_iot_event":
            require(r["structuredContent"]["route"] == "urgent_bypass_llm", name)
        print("PASS MCP", name, flush=True)
    print("PUBLIC VERIFICATION PASSED", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://47.110.151.209:8000")
    base = parser.parse_args().base_url.rstrip("/")
    with httpx.Client(base_url=base, trust_env=False, timeout=50) as session:
        verify(session, base)
