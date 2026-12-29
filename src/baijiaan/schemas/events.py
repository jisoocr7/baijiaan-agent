"""Unified event schema for BaiJiaAn perception layer (platform-agnostic)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field


def valid_radar_frame(payload: dict[str, Any]) -> bool:
    """The C3 counter advances only after a complete, validated LD2410 frame."""
    seq = payload.get("frame_seq")
    moving, still = payload.get("moving_energy"), payload.get("static_energy")
    return (
        type(seq) is int and 0 <= seq < 2**32
        and type(payload.get("occupied")) is bool
        and type(moving) is int and 0 <= moving <= 100
        and type(still) is int and 0 <= still <= 100
        and type(payload.get("energy")) in (int, float)
        and payload["energy"] == max(moving, still)
    )


class StandardEvent(BaseModel):
    """Structured event emitted by all adapters (HA/MCP, voice terminal, mobile, TV)."""

    event_id: str = Field(default_factory=lambda: uuid4().hex)
    user_id: str = Field(..., description="De-identified elder identifier, e.g. elder_001")
    source: str = Field(..., description="e.g. ha.smart_plug | ha.door_sensor | xiaozhi.voice | android.activity")
    type: str = Field(..., description="e.g. power | door_open | motion | gas_alarm | voice_reply | morning_check")
    ts: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    payload: dict[str, Any] = Field(default_factory=dict, description="Structured fields without raw private text")
    confidence: float = Field(default=0.9, ge=0.0, le=1.0)
    sensitivity: Literal["low", "mid", "high"] = "low"
