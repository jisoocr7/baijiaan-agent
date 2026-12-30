"""Read-only HTTP + persistent WS + synthetic MCP probes. Never invokes the notification hub."""

import argparse
import hashlib
import json
import subprocess
import time
from contextlib import ExitStack
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import httpx
from websockets.sync.client import connect

BASE = "http://47.110.151.209:8000"


def service():
    cmd = [
        "ssh",
        "-i",
        str(Path.home() / ".ssh" / "baijiaan_ecs"),
        "-o",
        "BatchMode=yes",
        "-o",
        "StrictHostKeyChecking=yes",
        "-o",
        "ConnectTimeout=5",
        "root@47.110.151.209",
        "cd /opt/baijiaan-agent && systemctl show baijiaan.service -p MainPID -p MemoryCurrent -p CPUUsageNSec -p NRestarts -p ActiveState",
    ]
    raw = subprocess.check_output(cmd, timeout=8, text=True, stderr=subprocess.DEVNULL)
    return {k: int(v) if v.isdigit() else v for k, v in (s.split("=", 1) for s in raw.splitlines())}


def run(output, seconds, monitor):
    key = uuid4().hex
    uid = "verify_" + hashlib.sha256(key.encode()).hexdigest()[:32]
    ws = None
    with (
        ExitStack() as sockets,
        httpx.Client(base_url=BASE, timeout=5, trust_env=False) as client,
        output.open("x", encoding="utf8", buffering=1) as log,
    ):
        start = time.monotonic()

        def record(name, ok, t, **extras):
            line = dict(
                time=datetime.now().astimezone().isoformat(timespec="milliseconds"),
                elapsed=round(time.monotonic() - start, 3),
                probe=name,
                ok=ok,
                ms=round((time.monotonic() - t) * 1000, 3),
                **extras,
            )
            log.write(json.dumps(line) + "\n")

        def rpc(tool, args):
            res = (
                client.post(
                    "/mcp",
                    json={
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": "tools/call",
                        "params": {"name": tool, "arguments": args},
                    },
                )
                .raise_for_status()
                .json()["result"]
            )
            return {} if res["isError"] else res["structuredContent"]

        def ping():
            nonlocal ws
            try:
                if ws is None:
                    ws = sockets.enter_context(
                        connect(
                            BASE.replace("http:", "ws:") + "/ws/events/" + uid,
                            proxy=None,
                            open_timeout=5,
                            additional_headers={"X-BaiJiaAn-Demo": key},
                            close_timeout=1,
                            ping_interval=None,
                        )
                    )
                    snap = json.loads(ws.recv(timeout=5))
                    if snap["kind"] != "snapshot" or snap["data"]["elder"]["user_id"] != uid:
                        raise ValueError()
                if not ws.ping().wait(4):
                    raise TimeoutError()
                return True
            except Exception:
                sockets.close()
                ws = None
                raise

        def check(name, fn):
            t = time.monotonic()
            try:
                result = fn()
                if isinstance(result, dict):
                    record(name, result.get("ActiveState") == "active", t, **result)
                else:
                    record(name, bool(result), t)
            except Exception as exc:
                record(name, False, t, error=type(exc).__name__)

        record("start", True, start, uid=uid, target_seconds=seconds)
        for i in range(0, seconds + 1, 10):
            time.sleep(max(0, start + i - time.monotonic()))
            check("health", lambda: client.get("/health").raise_for_status().json()["status"] == "ok")
            check(
                "catalog",
                lambda: {
                    "morning_anomaly_elder_ok", "morning_anomaly_no_reply", "co_emergency_bypass",
                    "scam_call_warning", "scam_transfer_warning", "prompt_injection_defense",
                    "daily_greeting_report", "mmwave_self_check_fault",
                } <= {
                    entry["scenario_id"]
                    for entry in client.get("/api/v1/scenarios").raise_for_status().json()["scenarios"]
                },
            )
            check("websocket", ping)
            check("mcp", lambda: len(client.get("/mcp").raise_for_status().json()["tools"]) == 3)
            for event in ("power", "co_alarm"):

                def route():
                    r = rpc(
                        "route_iot_event",
                        {
                            "subject_id": uid,
                            "device_id": uid,
                            "source": "fixture",
                            "event_type": event,
                            "payload_json": json.dumps({"power_w": 15}),
                        },
                    )
                    return (
                        r["route"] == ("rule_fast_path" if event == "power" else "urgent_bypass_llm")
                        and not r["should_call_llm"]
                    )

                check(event, route)
            check(
                "sensor",
                lambda: rpc("check_sensor_health", {"device_id": uid, "numeric_value": i % 99})["healthy"],
            )
            check("metrics", lambda: "total_events" in rpc("get_iot_routing_metrics", {}))
            if monitor and i % 60 == 0:
                check("service", service)
            if i % 300 == 0:
                print("elapsed", i, flush=True)
        sockets.close()
        record("end", True, time.monotonic())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--seconds", type=int, default=1800)
    parser.add_argument("--service", action="store_true")
    parser.add_argument("--local-port", type=int, help="Probe only the local demo on 127.0.0.1")
    args = parser.parse_args()
    if args.local_port is not None:
        if args.service or not 1024 <= args.local_port <= 65535:
            parser.error("Use a local port in 1024..65535 without --service")
        BASE = f"http://127.0.0.1:{args.local_port}"
    if args.seconds <= 0 or args.seconds % 10:
        parser.error("seconds must be a positive multiple of 10")
    run(args.output, args.seconds, args.service)
    with args.output.open(encoding="utf8") as log:
        if any(not json.loads(line)["ok"] for line in log):
            raise SystemExit(1)
