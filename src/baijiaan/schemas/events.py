"""Unified event schema for BaiJiaAn perception layer (platform-agnostic)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field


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
