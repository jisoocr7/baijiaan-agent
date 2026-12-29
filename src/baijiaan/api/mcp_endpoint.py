"""Standards-compliant Streamable HTTP MCP endpoint (/mcp) for Home Assistant IoT Connector.

Exposes three deterministic pre-LLM IoT routing tools over JSON-RPC 2.0 (MCP 2025-03-26 / 2024-11-05):
- route_iot_event: Tier-0 (<5ms, 0-token urgent bypass), Tier-1 (rule fast-path + Liveness), Tier-2 (Agent handoff)
- check_sensor_health: Liveness detector distinguishing offline / frozen readings from normal standby
- get_iot_routing_metrics: Cumulative routing counts and LLM token-savings percentage

Apache-2.0 License | Team BaiShiKeAn (BaiJiaAn)
"""
from __future__ import annotations

import json
import math
import re
import time
import uuid
from collections.abc import Hashable
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse

from baijiaan.schemas.events import valid_radar_frame

SUPPORTED_PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
DEFAULT_PROTOCOL_VERSION = "2025-03-26"

URGENT_EVENT_TYPES: frozenset[str] = frozenset(
    {"co_alarm", "gas_alarm", "smoke_alarm", "water_leak", "sos_button", "voice_sos"}
)
ROUTINE_EVENT_TYPES: frozenset[str] = frozenset(
    {"power", "door_open", "presence", "temperature", "humidity"}
)
OFFLINE_STATES: frozenset[str] = frozenset({"offline", "unavailable", "unknown"})


@dataclass
class _IoTEvent:
    subject_id: str
    device_id: str
    source: str
    event_type: str
    payload: dict[str, Any] = field(default_factory=dict)
    ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    confidence: float = 0.98
    is_real_hardware: bool = False


class _FrozenSensorSelfCheck:
    """Keep sensor windows separate by household, device and data origin."""

    def __init__(self, freeze_window: int = 3) -> None:
        self.freeze_window = max(2, freeze_window)
        self._history: dict[tuple[str, str, bool], list[Hashable]] = {}

    def record_and_check(
        self, device_id: str, value: Hashable, *, subject_id: str = "", hardware: bool = False
    ) -> tuple[bool, str]:
        key = (subject_id, device_id, hardware)
        if key not in self._history and len(self._history) >= 2048:
            self._history.pop(next(iter(self._history)))
        hist = self._history.setdefault(key, [])
        hist.append(value)
        hist[:] = hist[-self.freeze_window :]
        if len(hist) == self.freeze_window and len(set(hist)) == 1:
            return (
                False,
                f"Sensor '{device_id}' reported identical value {value} for {self.freeze_window} consecutive windows (online != working).",
            )
        return True, f"Sensor '{device_id}' reading active ({value})."

    def disconnect(self, subject_id: str, device_id: str, hardware: bool) -> None:
        self._history.pop((subject_id, device_id, hardware), None)


def _liveness_sample(event: _IoTEvent, hardware: bool) -> Hashable | None:
    p = event.payload
    if hardware and event.event_type == "presence":
        # A quiet room can stay at 0, and static energy can saturate at 100.
        # The counter belongs to the UART parser, never to the HTTP upload loop.
        if valid_radar_frame(p):
            return ("frame", p["frame_seq"])
        moving, still = p.get("moving_energy"), p.get("static_energy")
        if (type(moving) is int and 0 <= moving <= 100 and type(still) is int
                and 0 <= still <= 100 and type(p.get("occupied")) is bool):
            return ("legacy", p["occupied"], moving, still)
    for key in ("energy", "temperature_c", "humidity_pct"):
        if key in p:
            try:
                return float(p[key])
            except (TypeError, ValueError):
                return None
    return None


class RemoteIoTRouter:
    """Isolated 3-tier deterministic IoT router serving the public /mcp endpoint."""

    def __init__(self, freeze_window: int = 3) -> None:
        self.self_check = _FrozenSensorSelfCheck(freeze_window=freeze_window)
        self.metrics: dict[str, int] = {
            "total_events": 0,
            "urgent_bypass_llm": 0,
            "rule_fast_path": 0,
            "device_fault": 0,
            "delegate_to_openjiuwen_agent": 0,
        }

    def route(self, event: _IoTEvent) -> dict[str, Any]:
        t0 = time.perf_counter()
        self.metrics["total_events"] += 1

        # Tier 0: Immediate life-safety bypass (<5ms, 0 LLM tokens)
        if event.event_type in URGENT_EVENT_TYPES:
            self.metrics["urgent_bypass_llm"] += 1
            location = event.payload.get("room") or event.payload.get("location") or "site"
            return {
                "route": "urgent_bypass_llm",
                "should_call_llm": False,
                "severity": "critical",
                "summary": f"Critical event '{event.event_type}' at {location}: bypassed LLM for deterministic sub-second alarm.",
                "latency_ms": round((time.perf_counter() - t0) * 1000, 3),
                "device_health_ok": True,
                "suggested_action": "broadcast_local_alarm_and_notify_all_contacts",
                "event": asdict(event),
            }

        # Tier 1A: Reachability / Liveness offline separation
        raw_state = str(event.payload.get("state", "")).strip().lower()
        hardware = event.is_real_hardware or event.payload.get("is_real_hardware") is True
        if event.payload.get("online") is False or raw_state in OFFLINE_STATES:
            self.self_check.disconnect(event.subject_id, event.device_id, hardware)
            self.metrics["device_fault"] += 1
            return {
                "route": "device_fault",
                "should_call_llm": False,
                "severity": "warning",
                "summary": f"Device '{event.device_id}' is offline/unavailable (state='{raw_state or 'offline'}'); routed to maintenance channel without false-alarming human absence.",
                "latency_ms": round((time.perf_counter() - t0) * 1000, 3),
                "device_health_ok": False,
                "suggested_action": "notify_maintainer_hardware_offline",
                "event": asdict(event),
            }

        # Tier 1B: Frozen-reading Liveness check ("online != working")
        sample = _liveness_sample(event, hardware)
        if sample is not None:
            healthy, note = self.self_check.record_and_check(
                event.device_id, sample, subject_id=event.subject_id, hardware=hardware
            )
            if not healthy:
                self.metrics["device_fault"] += 1
                return {
                    "route": "device_fault",
                    "should_call_llm": False,
                    "severity": "warning",
                    "summary": note,
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 3),
                    "device_health_ok": False,
                    "suggested_action": "notify_maintainer_hardware_check",
                    "event": asdict(event),
                }

        # Tier 1C: Routine telemetry fast path (0 LLM tokens)
        if event.event_type in ROUTINE_EVENT_TYPES and not event.payload.get("force_agent_review"):
            self.metrics["rule_fast_path"] += 1
            return {
                "route": "rule_fast_path",
                "should_call_llm": False,
                "severity": "info",
                "summary": f"Routine event {event.source}/{event.event_type} from '{event.device_id}' processed by deterministic rule engine (0 LLM tokens).",
                "latency_ms": round((time.perf_counter() - t0) * 1000, 3),
                "device_health_ok": True,
                "suggested_action": "update_device_state_and_baseline",
                "event": asdict(event),
            }

        # Tier 2: Ambiguous / composite anomaly -> openJiuwen Agent
        self.metrics["delegate_to_openjiuwen_agent"] += 1
        return {
            "route": "delegate_to_openjiuwen_agent",
            "should_call_llm": True,
            "severity": "warning",
            "summary": f"Non-standard anomaly '{event.event_type}' escalated to openJiuwen ReActAgent / Workflow for reasoning.",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 3),
            "device_health_ok": True,
            "suggested_action": "invoke_openjiuwen_agent",
            "event": asdict(event),
        }

    def get_metrics(self) -> dict[str, Any]:
        total = self.metrics["total_events"]
        zero_token = (
            self.metrics["rule_fast_path"]
            + self.metrics["urgent_bypass_llm"]
            + self.metrics["device_fault"]
        )
        saved_pct = round(zero_token * 100.0 / total, 1) if total > 0 else 0.0
        return {**self.metrics, "llm_saved_pct": saved_pct}


TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "route_iot_event",
        "description": (
            "Route a normalized Home Assistant / ESP32 IoT sensor event through 3-tier pre-LLM safeguards: "
            "Tier-0 (<5ms, 0-token urgent bypass for CO/gas/smoke/SOS), Tier-1 (0-token rule fast-path + "
            "offline/frozen Liveness self-check), or Tier-2 (delegate ambiguous anomalies to an openJiuwen Agent)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "subject_id": {"type": "string", "description": "Monitored household/site identifier (e.g. 'elder_001')."},
                "device_id": {"type": "string", "description": "Unique sensor/device identifier (e.g. 'kettle_plug_01')."},
                "source": {"type": "string", "description": "Event source (e.g. 'ha.smart_plug', 'ha.mmwave_radar', 'ha.safety_alarm')."},
                "event_type": {
                    "type": "string",
                    "description": "Event type: co_alarm, gas_alarm, smoke_alarm, water_leak, sos_button, power, door_open, presence, temperature, humidity, or custom anomaly.",
                },
                "payload": {
                    "type": "object",
                    "description": "Event payload object (e.g. {'power_w': 1520, 'state': 'on'} or {'energy': 42}).",
                },
                "payload_json": {
                    "type": "string",
                    "description": "Optional JSON-encoded string alternative to 'payload'.",
                },
                "is_real_hardware": {"type": "boolean", "default": False, "description": "Whether the event originated from physical hardware."},
            },
            "required": ["subject_id", "device_id", "source", "event_type"],
        },
    },
    {
        "name": "check_sensor_health",
        "description": (
            "Record a sensor telemetry reading and detect whether the device is frozen/stuck ('online != working') "
            "or offline so maintenance alerts stay separate from human safety emergencies."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "device_id": {"type": "string", "description": "Sensor identifier (e.g. 'mmwave_living_room')."},
                "numeric_value": {"type": "number", "description": "Latest numeric reading (e.g. mmWave energy, temperature, humidity)."},
                "online": {"type": "boolean", "default": True, "description": "Optional connectivity flag; false immediately flags offline maintenance."},
            },
            "required": ["device_id", "numeric_value"],
        },
    },
    {
        "name": "get_iot_routing_metrics",
        "description": "Return cumulative Tier-0/1/2 routing counts and the percentage of LLM calls saved (llm_saved_pct).",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
]


def _jsonrpc_result(req_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _jsonrpc_error(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def create_mcp_router(router_engine: RemoteIoTRouter | None = None, *, trace_context=None) -> APIRouter:
    mcp_router = APIRouter(tags=["MCP Connector"])
    engine = router_engine or RemoteIoTRouter(freeze_window=3)

    def _call_tool(name: str, arguments: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        if name == "route_iot_event":
            missing = [k for k in ("subject_id", "device_id", "source", "event_type") if not arguments.get(k)]
            if missing:
                return {"error": f"Missing required arguments: {', '.join(missing)}"}, True
            payload: dict[str, Any] = {}
            if isinstance(arguments.get("payload"), dict):
                payload = arguments["payload"]
            elif isinstance(arguments.get("payload_json"), str) and arguments["payload_json"].strip():
                try:
                    parsed = json.loads(arguments["payload_json"])
                    if not isinstance(parsed, dict):
                        return {"error": "payload_json must decode to a JSON object"}, True
                    payload = parsed
                except json.JSONDecodeError as exc:
                    return {"error": f"Invalid payload_json: {exc}"}, True
            for key in ("energy", "temperature_c", "humidity_pct", "power_w"):
                if key in payload:
                    value = payload[key]
                    if type(value) not in (int, float) or abs(value) > 1e12 or not math.isfinite(value):
                        return {"error": "Invalid numeric measurement"}, True
            evt = _IoTEvent(
                subject_id=str(arguments["subject_id"]),
                device_id=str(arguments["device_id"]),
                source=str(arguments["source"]),
                event_type=str(arguments["event_type"]),
                payload=payload,
                is_real_hardware=bool(arguments.get("is_real_hardware", False)),
            )
            return engine.route(evt), False

        if name == "check_sensor_health":
            device_id = arguments.get("device_id")
            if not device_id or "numeric_value" not in arguments:
                return {"error": "Missing required arguments: device_id, numeric_value"}, True
            if arguments.get("online") is False:
                return {
                    "device_id": str(device_id),
                    "healthy": False,
                    "note": f"Sensor '{device_id}' is offline/unreachable (maintenance required).",
                }, False
            try:
                val = float(arguments["numeric_value"])
                if not math.isfinite(val) or isinstance(arguments["numeric_value"], bool):
                    raise ValueError()
            except (TypeError, ValueError):
                return {"error": "numeric_value must be a number"}, True
            healthy, note = engine.self_check.record_and_check(str(device_id), val)
            return {"device_id": str(device_id), "healthy": healthy, "note": note}, False

        if name == "get_iot_routing_metrics":
            return engine.get_metrics(), False

        return {"error": f"Unknown tool: {name}"}, True

    def _handle_one(msg: Any) -> dict[str, Any] | None:
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or "method" not in msg:
            req_id = msg.get("id") if isinstance(msg, dict) else None
            return _jsonrpc_error(req_id, -32600, "Invalid JSON-RPC 2.0 Request")

        method = str(msg["method"])
        params = msg.get("params") or {}
        if not isinstance(params, dict):
            return _jsonrpc_error(msg.get("id"), -32602, "params must be an object")

        # Notifications have no 'id' field -> no JSON-RPC response body
        if "id" not in msg:
            return None

        req_id = msg["id"]

        if method == "initialize":
            client_ver = str(params.get("protocolVersion", ""))
            negotiated = client_ver if client_ver in SUPPORTED_PROTOCOL_VERSIONS else DEFAULT_PROTOCOL_VERSION
            return _jsonrpc_result(
                req_id,
                {
                    "protocolVersion": negotiated,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {
                        "name": "home-assistant-iot-connector",
                        "version": "1.0.1",
                    },
                    "instructions": (
                        "Home Assistant / ESP32 3-tier pre-LLM IoT connector by Team BaiShiKeAn (BaiJiaAn). "
                        "Use route_iot_event for Tier-0/1/2 routing, check_sensor_health for Liveness self-checks, "
                        "and get_iot_routing_metrics for LLM token-savings statistics."
                    ),
                },
            )

        if method == "ping":
            return _jsonrpc_result(req_id, {})

        if method == "tools/list":
            return _jsonrpc_result(req_id, {"tools": TOOL_DEFINITIONS})

        if method == "resources/list":
            return _jsonrpc_result(req_id, {"resources": []})

        if method == "prompts/list":
            return _jsonrpc_result(req_id, {"prompts": []})

        if method == "tools/call":
            tool_name = str(params.get("name", ""))
            tool_args = params.get("arguments") or {}
            if not isinstance(tool_args, dict):
                return _jsonrpc_error(req_id, -32602, "tools/call arguments must be an object")
            try:
                result, is_err = _call_tool(tool_name, tool_args)
                json.dumps(result, allow_nan=False)
            except (OverflowError, ValueError, RecursionError):
                return _jsonrpc_error(req_id, -32602, "Invalid tool arguments")
            return _jsonrpc_result(
                req_id,
                {
                    "content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}],
                    "structuredContent": result,
                    "isError": is_err,
                },
            )

        return _jsonrpc_error(req_id, -32601, f"Method not found: {method}")

    @mcp_router.post("/mcp")
    async def mcp_post(request: Request) -> Response:
        try:
            body = await request.json()
            json.dumps(body, allow_nan=False)
        except Exception:
            return JSONResponse(_jsonrpc_error(None, -32700, "Parse error: invalid JSON"), status_code=400)

        session_id = request.headers.get("mcp-session-id") or uuid.uuid4().hex
        if not re.fullmatch(r"[!-~]{1,128}", session_id):
            return JSONResponse(_jsonrpc_error(None, -32600, "Invalid session"), status_code=400)
        headers = {"Mcp-Session-Id": session_id}

        if isinstance(body, list):
            if len(body) > 32:
                return JSONResponse(_jsonrpc_error(None, -32600, "Batch limit is 32"), status_code=413)
            if not body:
                return JSONResponse(_jsonrpc_error(None, -32600, "Empty batch request"), status_code=400)
            responses = [resp for item in body if (resp := _handle_one(item)) is not None]
            if not responses:
                return Response(status_code=202, headers=headers)
            return JSONResponse(responses, headers=headers)

        record = None
        if trace_context and request.headers.get("X-BaiJiaAn-Alert"):
            record = trace_context(request)
        started = time.perf_counter()
        resp = _handle_one(body)
        if record and resp and isinstance(body, dict) and body.get("method") == "tools/call":
            result = resp.get("result", {})
            if result.get("isError") is False:
                record(body["params"]["name"], round((time.perf_counter() - started) * 1000, 3))
        if resp is None:
            return Response(status_code=202, headers=headers)
        return JSONResponse(resp, headers=headers)

    @mcp_router.get("/mcp")
    async def mcp_get(request: Request) -> Response:
        accept = request.headers.get("accept", "").lower()
        # MCP Streamable HTTP spec allows returning 405 when a stateless server does not offer GET SSE streams
        if "text/event-stream" in accept and "application/json" not in accept and "text/html" not in accept:
            return Response(status_code=405, headers={"Allow": "POST, DELETE"})
        return JSONResponse(
            {
                "name": "home-assistant-iot-connector",
                "version": "1.0.1",
                "transport": "streamable-http",
                "protocol_versions": list(SUPPORTED_PROTOCOL_VERSIONS),
                "endpoint": "/mcp",
                "tools": [t["name"] for t in TOOL_DEFINITIONS],
                "status": "ready",
            }
        )

    @mcp_router.delete("/mcp")
    async def mcp_delete() -> dict[str, Any]:
        return {"ok": True, "session_closed": True}

    return mcp_router
