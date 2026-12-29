"""Pydantic contracts aligned 1:1 with docs/api_contract_v1.md."""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, Field, model_validator

from baijiaan.schemas.events import StandardEvent, valid_radar_frame


class EventIngestRequest(BaseModel):
    """Payload accepted by POST /api/v1/events from hardware bridge or web simulator."""

    user_id: str = "elder_001"
    source: str = Field(min_length=1, max_length=96)
    type: str = Field(min_length=1, max_length=48)
    ts: Optional[datetime] = None
    payload: dict[str, Any] = Field(default_factory=dict)
    confidence: float = Field(default=0.95, ge=0.0, le=1.0)
    sensitivity: Literal["low", "mid", "high"] = "low"

    @model_validator(mode="after")
    def validate_measurement(self):
        if self.type not in {"power", "door_open", "presence"}:
            return self
        p = self.payload
        for key in ("online", "is_real_hardware", "occupied", "is_open"):
            if key in p and type(p[key]) is not bool:
                raise ValueError("Expected a boolean")
        offline = p.get("online") is False or str(p.get("state", "")).strip().lower() in {
            "offline", "unavailable", "unknown"
        }
        if offline:
            p["online"] = False
            for key in ("power_w", "energy", "frame_seq", "moving_energy", "static_energy", "occupied"):
                p.pop(key, None)
            return self
        if self.type == "power" and "power_w" not in p:
            raise ValueError("Missing power measurement")
        if self.type == "door_open" and "is_open" not in p:
            raise ValueError("Missing door state")
        if self.type == "presence" and not ({"energy", "occupied"} & p.keys()):
            raise ValueError("Missing presence measurement")
        if self.type == "presence" and "frame_seq" in p and not valid_radar_frame(p):
            raise ValueError("Invalid radar frame")
        for key in ("power_w", "energy"):
            if key in p:
                v = p[key]
                if type(v) not in (int, float) or not 0 <= v <= 1e9 or not math.isfinite(v):
                    raise ValueError("Invalid measurement")
        return self

    def to_standard_event(self) -> StandardEvent:
        return StandardEvent(
            user_id=self.user_id,
            source=self.source,
            type=self.type,
            ts=self.ts or datetime.now(timezone.utc),
            payload=self.payload,
            confidence=self.confidence,
            sensitivity=self.sensitivity,
        )


class DeviceStatus(BaseModel):
    device_id: str
    name: str
    type: str
    online: bool = True
    self_check_ok: bool = True
    self_check_note: str = "读数正常"
    last_value: str = ""
    last_seen: str = ""
    is_real_hardware: bool = False
    source_kind: Literal["sample", "hardware", "simulated"] = "sample"
    power_w: float | None = None
    sample_ts: float | None = None
    last_event: str = ""
    liveness: Literal["unknown", "fresh", "stale", "offline", "fault"] = "unknown"


class TimelineItem(BaseModel):
    time: str
    text: str


class ActiveAlert(BaseModel):
    alert_id: str = Field(default_factory=lambda: f"alt_{uuid4().hex[:8]}")
    user_id: str = "elder_001"
    category: Literal["morning_anomaly", "emergency", "scam_risk", "sos", "device_fault"] = "morning_anomaly"
    level: int = Field(default=1, ge=1, le=4)
    title: str
    status: str = "WAITING_ELDER_REPLY"
    voice_prompt: str = ""
    timeline: list[TimelineItem] = Field(default_factory=list)
    created_at: str = Field(default_factory=lambda: datetime.now().strftime("%H:%M:%S"))
    resolved: bool = False
    deadline: float | None = None
    simulated: bool = False
    interactive: bool = False
    accelerated: bool = False
    owner: Literal["unassigned", "family"] = "unassigned"
    visit: Literal["none", "requested", "accepted", "arrived", "unavailable", "backup"] = "none"
    version: int = 1
    handling: str = ""
    outcome: str = ""


class AgentTrace(BaseModel):
    ts: str = Field(default_factory=lambda: datetime.now().strftime("%H:%M:%S"))
    stage: str
    detail: str
    route: Optional[str] = None
    model: Optional[str] = None
    latency_ms: Optional[int] = None
    tool_calls: list[str] = Field(default_factory=list)
    workflow_status: str | None = None


class ElderProfile(BaseModel):
    user_id: str = "elder_001"
    name: str = "王奶奶"
    age: int = 72
    dialect: str = "河南话"
    living_mode: Literal["alone", "couple"] = "alone"
    baseline_kettle_time: str = "06:50"
    baseline_summary: str = "平时 06:50 烧水，07:30 开大门，21:40 关电视；日常消费单笔约 20–150 元"
    child_name: str = "儿子小李（杭州）"
    neighbor_name: str = "邻居张婶 / 社区网格员"


class MemoryItem(BaseModel):
    mem_id: str = Field(default_factory=lambda: f"mem_{uuid4().hex[:8]}")
    user_id: str = "elder_001"
    category: Literal["profile", "baseline", "health", "episode", "feedback"] = "episode"
    content: str
    updated_at: str = Field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


class ConsentConfig(BaseModel):
    user_id: str = "elder_001"
    basic_guard: bool = True
    money_guard: bool = True
    ai_greeting: bool = True
    child_share_summary_only: bool = True


class Interaction(BaseModel):
    interaction_state: Literal["idle", "greeting", "listening", "thinking", "safe", "concerned", "emergency"] = "idle"
    awaiting_reply: bool = False
    alert_level: int = 0
    alert_id: str | None = None
    voice_tts_text: str = ""
    utterance_id: str | None = None


class DashboardSnapshot(BaseModel):
    interaction: Interaction = Field(default_factory=Interaction)
    elder: ElderProfile
    devices: list[DeviceStatus]
    active_alert: Optional[ActiveAlert] = None
    agent_traces: list[AgentTrace] = Field(default_factory=list)
    weekly_brief: Optional[str] = None
    consent: ConsentConfig = Field(default_factory=ConsentConfig)
    metrics: dict[str, Any] = Field(default_factory=dict)


class EventResponse(BaseModel):
    ok: bool = True
    event_id: str
    route: Literal["rule_fast_path", "urgent_bypass_llm", "openjiuwen_agent", "guardrail_blocked"]
    summary: str
    voice_tts_text: Optional[str] = None
    active_alert: Optional[ActiveAlert] = None
    traces: list[AgentTrace] = Field(default_factory=list)
    feishu_notified: bool = False
    interaction: Interaction | None = None


class ElderReplyRequest(BaseModel):
    client_reply_id: str | None = Field(default=None, min_length=1, max_length=80)
    utterance_id: str | None = Field(default=None, max_length=80)
    reply_text: str = Field(max_length=1024)
    channel: Literal["xiaozhi_voice", "tv_remote", "web_sim"] = "web_sim"


class ChildActionRequest(BaseModel):
    action: Literal[
        "callback_confirmed_safe", "request_neighbor_visit", "dismiss", "take_over",
        "callback_connected", "callback_no_answer", "neighbor_accepted", "neighbor_arrived", "neighbor_unavailable",
        "request_backup", "report_emergency", "confirm_resolution",
    ]
    client_action_id: str | None = Field(default=None, min_length=1, max_length=80)
    expected_version: int | None = Field(default=None, ge=1)
    note: str = Field(default="", max_length=512)
    outcome: Literal["safe", "professional", "handled"] | None = None


class ConsentUpdateRequest(BaseModel):
    basic_guard: Optional[bool] = None
    money_guard: Optional[bool] = None
    ai_greeting: Optional[bool] = None
    child_share_summary_only: Optional[bool] = None
