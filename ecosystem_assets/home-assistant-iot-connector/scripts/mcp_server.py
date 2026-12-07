"""Local stdio MCP Server for home-assistant-iot-connector (openJiuwen Agentic Hub).

Exposes three production IoT connector tools to any openJiuwen Agent:
- route_iot_event: 3-tier pre-LLM routing (Tier-0 urgent bypass / Tier-1 rule fast-path / Tier-2 Agent)
- check_sensor_health: frozen-reading self-check ("online != working")
- get_iot_routing_metrics: live LLM token-savings metrics

Apache-2.0 License | Team BaiShiKeAn (BaiJiaAn)
"""
from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from iot_connector import IoTEventRouter, StandardIoTEvent

try:
    from fastmcp import FastMCP
except ImportError:
    from mcp.server.fastmcp import FastMCP  # type: ignore

mcp = FastMCP("home-assistant-iot-connector")
_router = IoTEventRouter(freeze_window=3)


@mcp.tool()
def route_iot_event(
    subject_id: str,
    device_id: str,
    source: str,
    event_type: str,
    payload_json: str = "{}",
    is_real_hardware: bool = False,
) -> dict[str, Any]:
    """Route a normalized Home Assistant / ESP32 sensor event through Tier-0/1/2 safeguards."""
    payload = json.loads(payload_json) if payload_json else {}
    evt = StandardIoTEvent(
        subject_id=subject_id,
        device_id=device_id,
        source=source,
        event_type=event_type,
        payload=payload,
        is_real_hardware=is_real_hardware,
    )
    decision = _router.route(evt)
    return asdict(decision)


@mcp.tool()
def check_sensor_health(device_id: str, numeric_value: float) -> dict[str, Any]:
    """Record a telemetry value and check if the sensor is stuck/frozen (online != working)."""
    healthy, note = _router.self_check.record_and_check(device_id, numeric_value)
    return {"device_id": device_id, "healthy": healthy, "note": note}


@mcp.tool()
def get_iot_routing_metrics() -> dict[str, Any]:
    """Return cumulative routing counts and percentage of LLM calls saved by rule fast-path & urgent bypass."""
    return _router.get_metrics()


if __name__ == "__main__":
    mcp.run()
