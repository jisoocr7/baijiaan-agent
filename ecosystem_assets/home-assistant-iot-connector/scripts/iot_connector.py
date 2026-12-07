"""Domain-agnostic Home Assistant / ESP32 IoT Connector for openJiuwen Agents.

Implements:
- Tier 0: UrgentBypassPolicy (sub-millisecond LLM bypass for life-safety events)
- Tier 1: RuleFastPathRouter (zero-token routine signal filter + token-savings metrics)
- FrozenSensorSelfCheck ("online != working" frozen numeric-reading detector)
- HomeAssistantBridge (async REST poller forwarding normalized events to any openJiuwen backend)

Apache-2.0 License | Contributed by Team BaiShiKeAn (BaiJiaAn) to openJiuwen Agentic Hub.
"""
from __future__ import annotations

import asyncio
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

import httpx

URGENT_EVENT_TYPES: frozenset[str] = frozenset(
    {"co_alarm", "gas_alarm", "smoke_alarm", "water_leak", "sos_button", "voice_sos"}
)

ROUTINE_EVENT_TYPES: frozenset[str] = frozenset(
    {"power", "door_open", "presence", "temperature", "humidity"}
)


@dataclass
class StandardIoTEvent:
    """Normalized physical-world event schema for openJiuwen Agents."""

    subject_id: str
    device_id: str
    source: str
    event_type: str
    payload: dict[str, Any] = field(default_factory=dict)
    ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    confidence: float = 0.98
    is_real_hardware: bool = False


@dataclass
class RoutingDecision:
    """Deterministic pre-LLM routing verdict."""

    route: str  # urgent_bypass_llm | device_fault | rule_fast_path | delegate_to_openjiuwen_agent
    should_call_llm: bool
    severity: str  # critical | warning | info
    summary: str
    latency_ms: float
    device_health_ok: bool = True
    suggested_action: str = ""
    event: dict[str, Any] = field(default_factory=dict)


class FrozenSensorSelfCheck:
    """Detects sensors that report online but output identical frozen numeric values."""

    def __init__(self, freeze_window: int = 3) -> None:
        self.freeze_window = max(2, freeze_window)
        self._history: dict[str, list[float]] = {}

    def record_and_check(self, device_id: str, value: float) -> tuple[bool, str]:
        hist = self._history.setdefault(device_id, [])
        hist.append(float(value))
        hist[:] = hist[-(self.freeze_window + 1) :]
        if len(hist) >= self.freeze_window and len(set(hist[-self.freeze_window :])) == 1:
            return (
                False,
                f"Sensor '{device_id}' reported identical value {value} for {self.freeze_window} consecutive windows (online != working).",
            )
        return True, f"Sensor '{device_id}' reading active ({value})."


class IoTEventRouter:
    """Three-tier pre-LLM router protecting openJiuwen Agents from latency and token waste."""

    def __init__(
        self,
        urgent_types: frozenset[str] = URGENT_EVENT_TYPES,
        routine_types: frozenset[str] = ROUTINE_EVENT_TYPES,
        freeze_window: int = 3,
    ) -> None:
        self.urgent_types = urgent_types
        self.routine_types = routine_types
        self.self_check = FrozenSensorSelfCheck(freeze_window=freeze_window)
        self.metrics: dict[str, int] = {
            "total_events": 0,
            "urgent_bypass_llm": 0,
            "rule_fast_path": 0,
            "device_fault": 0,
            "delegate_to_openjiuwen_agent": 0,
        }

    def route(self, event: StandardIoTEvent) -> RoutingDecision:
        t0 = time.perf_counter()
        self.metrics["total_events"] += 1

        # Tier 0: Immediate life-safety bypass (0 tokens, deterministic)
        if event.event_type in self.urgent_types:
            self.metrics["urgent_bypass_llm"] += 1
            location = event.payload.get("room") or event.payload.get("location") or "site"
            dt = round((time.perf_counter() - t0) * 1000, 3)
            return RoutingDecision(
                route="urgent_bypass_llm",
                should_call_llm=False,
                severity="critical",
                summary=f"Critical event '{event.event_type}' at {location}: bypassed LLM for deterministic sub-second alarm.",
                latency_ms=dt,
                suggested_action="broadcast_local_alarm_and_notify_all_contacts",
                event=asdict(event),
            )

        # Tier 1A: Frozen sensor self-check (e.g., mmWave energy or telemetry value)
        numeric_metric = None
        for key in ("energy", "temperature_c", "humidity_pct"):
            if key in event.payload:
                try:
                    numeric_metric = float(event.payload[key])
                except (TypeError, ValueError):
                    numeric_metric = None
                break

        if numeric_metric is not None:
            healthy, note = self.self_check.record_and_check(event.device_id, numeric_metric)
            if not healthy:
                self.metrics["device_fault"] += 1
                dt = round((time.perf_counter() - t0) * 1000, 3)
                return RoutingDecision(
                    route="device_fault",
                    should_call_llm=False,
                    severity="warning",
                    summary=note,
                    latency_ms=dt,
                    device_health_ok=False,
                    suggested_action="notify_maintainer_hardware_check",
                    event=asdict(event),
                )

        # Tier 1B: Routine normal telemetry -> zero-token rule fast path
        if event.event_type in self.routine_types and not event.payload.get("force_agent_review"):
            self.metrics["rule_fast_path"] += 1
            dt = round((time.perf_counter() - t0) * 1000, 3)
            return RoutingDecision(
                route="rule_fast_path",
                should_call_llm=False,
                severity="info",
                summary=f"Routine event {event.source}/{event.event_type} from '{event.device_id}' processed by rule engine (0 LLM tokens).",
                latency_ms=dt,
                suggested_action="update_device_state_and_baseline",
                event=asdict(event),
            )

        # Tier 2: Ambiguous / multi-signal anomaly -> delegate to openJiuwen Agent
        self.metrics["delegate_to_openjiuwen_agent"] += 1
        dt = round((time.perf_counter() - t0) * 1000, 3)
        return RoutingDecision(
            route="delegate_to_openjiuwen_agent",
            should_call_llm=True,
            severity="warning",
            summary=f"Non-standard anomaly '{event.event_type}' escalated to openJiuwen ReActAgent / Workflow for reasoning.",
            latency_ms=dt,
            suggested_action="invoke_openjiuwen_agent",
            event=asdict(event),
        )

    def get_metrics(self) -> dict[str, Any]:
        total = max(self.metrics["total_events"], 1)
        zero_token = (
            self.metrics["rule_fast_path"]
            + self.metrics["urgent_bypass_llm"]
            + self.metrics["device_fault"]
        )
        return {
            **self.metrics,
            "llm_saved_pct": round(zero_token * 100.0 / total, 1),
        }


class HomeAssistantBridge:
    """Async Home Assistant REST API poller that forwards normalized events to an openJiuwen endpoint."""

    def __init__(
        self,
        ha_url: str,
        ha_token: str,
        target_webhook_url: str,
        subject_id: str = "default_site",
        api_token: str = "",
    ) -> None:
        self.ha_url = ha_url.rstrip("/")
        self.ha_token = ha_token
        self.target_webhook_url = target_webhook_url
        self.subject_id = subject_id
        self.api_token = api_token
        self._last_states: dict[str, str] = {}

    async def fetch_entity_state(self, client: httpx.AsyncClient, entity_id: str) -> dict[str, Any] | None:
        resp = await client.get(
            f"{self.ha_url}/api/states/{entity_id}",
            headers={"Authorization": f"Bearer {self.ha_token}"},
        )
        return resp.json() if resp.is_success else None

    async def forward_event(self, client: httpx.AsyncClient, event: StandardIoTEvent) -> dict[str, Any]:
        headers = {"Content-Type": "application/json"}
        if self.api_token:
            headers["X-Connector-Token"] = self.api_token
        resp = await client.post(self.target_webhook_url, json=asdict(event), headers=headers)
        resp.raise_for_status()
        return resp.json()

    async def poll_loop(
        self,
        entity_map: dict[str, tuple[str, str]],
        interval_sec: float = 2.0,
    ) -> None:
        """Poll Home Assistant entities where entity_map maps entity_id -> (source, event_type)."""
        async with httpx.AsyncClient(timeout=12.0) as client:
            while True:
                for entity_id, (source, event_type) in entity_map.items():
                    data = await self.fetch_entity_state(client, entity_id)
                    if not data:
                        continue
                    raw_state = str(data.get("state", ""))
                    if raw_state == self._last_states.get(entity_id):
                        continue
                    self._last_states[entity_id] = raw_state
                    evt = StandardIoTEvent(
                        subject_id=self.subject_id,
                        device_id=entity_id,
                        source=source,
                        event_type=event_type,
                        payload={"raw_state": raw_state, "attributes": data.get("attributes", {})},
                        is_real_hardware=True,
                    )
                    await self.forward_event(client, evt)
                await asyncio.sleep(interval_sec)
