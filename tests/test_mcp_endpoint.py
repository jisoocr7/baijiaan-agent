"""Automated tests for the Streamable HTTP /mcp endpoint (remote-mcp connector)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from baijiaan.api.mcp_endpoint import create_mcp_router


def _make_client() -> TestClient:
    app = FastAPI()
    app.include_router(create_mcp_router())
    return TestClient(app)


def test_mcp_handshake_and_tools_list() -> None:
    client = _make_client()

    # 1. Discovery GET for browser/curl check
    r_get = client.get("/mcp", headers={"Accept": "application/json"})
    assert r_get.status_code == 200
    assert r_get.json()["name"] == "home-assistant-iot-connector"
    assert len(r_get.json()["tools"]) == 3

    # 2. Strict SSE-only GET returns 405 per Streamable HTTP spec
    r_sse = client.get("/mcp", headers={"Accept": "text/event-stream"})
    assert r_sse.status_code == 405

    # 3. initialize handshake
    r_init = client.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "test", "version": "1.0"}},
        },
    )
    assert r_init.status_code == 200
    sid = r_init.headers.get("mcp-session-id")
    assert sid
    body = r_init.json()
    assert body["result"]["protocolVersion"] == "2025-03-26"
    assert body["result"]["serverInfo"]["version"] == "1.0.1"

    # 4. notifications/initialized -> 202 Accepted
    r_notif = client.post(
        "/mcp",
        headers={"Mcp-Session-Id": sid},
        json={"jsonrpc": "2.0", "method": "notifications/initialized"},
    )
    assert r_notif.status_code == 202

    # 5. tools/list
    r_list = client.post(
        "/mcp",
        headers={"Mcp-Session-Id": sid},
        json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    )
    assert r_list.status_code == 200
    names = [t["name"] for t in r_list.json()["result"]["tools"]]
    assert names == ["route_iot_event", "check_sensor_health", "get_iot_routing_metrics"]


def test_mcp_three_tier_routing_and_liveness() -> None:
    client = _make_client()

    def call_tool(req_id: int, name: str, arguments: dict) -> dict:
        resp = client.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "id": req_id,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            },
        )
        assert resp.status_code == 200
        res = resp.json()["result"]
        assert res["isError"] is False
        return json.loads(res["content"][0]["text"])

    # Tier-0: CO alarm -> urgent_bypass_llm, 0 tokens
    d0 = call_tool(10, "route_iot_event", {
        "subject_id": "elder_001",
        "device_id": "co_kitchen",
        "source": "ha.safety_alarm",
        "event_type": "co_alarm",
        "payload": {"room": "厨房", "ppm": 120},
    })
    assert d0["route"] == "urgent_bypass_llm"
    assert d0["should_call_llm"] is False

    # Tier-1: Routine smart plug -> rule_fast_path, 0 tokens
    d1 = call_tool(11, "route_iot_event", {
        "subject_id": "elder_001",
        "device_id": "kettle_plug_01",
        "source": "ha.smart_plug",
        "event_type": "power",
        "payload": {"power_w": 1520.0, "state": "on"},
    })
    assert d1["route"] == "rule_fast_path"
    assert d1["should_call_llm"] is False

    # Tier-1: Offline plug -> device_fault (never false-alarm human absence)
    d_off = call_tool(12, "route_iot_event", {
        "subject_id": "elder_001",
        "device_id": "kettle_plug_01",
        "source": "ha.smart_plug",
        "event_type": "power",
        "payload": {"online": False, "state": "unavailable"},
    })
    assert d_off["route"] == "device_fault"
    assert d_off["device_health_ok"] is False

    # Tier-2: Ambiguous anomaly -> delegate_to_openjiuwen_agent
    d2 = call_tool(13, "route_iot_event", {
        "subject_id": "elder_001",
        "device_id": "kitchen_hub",
        "source": "ha.composite",
        "event_type": "morning_silence_anomaly",
        "payload": {"minutes_late": 25},
    })
    assert d2["route"] == "delegate_to_openjiuwen_agent"
    assert d2["should_call_llm"] is True

    # Frozen reading check: 3 identical values -> healthy=False
    h1 = call_tool(14, "check_sensor_health", {"device_id": "mmwave_01", "numeric_value": 42})
    h2 = call_tool(15, "check_sensor_health", {"device_id": "mmwave_01", "numeric_value": 42})
    h3 = call_tool(16, "check_sensor_health", {"device_id": "mmwave_01", "numeric_value": 42})
    assert h1["healthy"] is True
    assert h2["healthy"] is True
    assert h3["healthy"] is False

    # Metrics check: 3 of 4 routed events used 0 LLM tokens => 75.0%
    m = call_tool(17, "get_iot_routing_metrics", {})
    assert m["total_events"] == 4
    assert m["llm_saved_pct"] == 75.0


if __name__ == "__main__":
    test_mcp_handshake_and_tools_list()
    test_mcp_three_tier_routing_and_liveness()
    print("ALL STREAMABLE HTTP /mcp ENDPOINT TESTS PASSED!")
