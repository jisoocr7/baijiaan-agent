"""Automated tests for confirm-then-escalate-skill on real openJiuwen 0.1.21 Workflow."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from escalation_engine import EscalationRequest, EscalationTier, run_confirm_then_escalate


def _sample_tiers() -> list[EscalationTier]:
    return [
        EscalationTier(1, "voice_terminal", "Subject", 5),
        EscalationTier(2, "phone", "Subject Mobile", 3),
        EscalationTier(3, "im_webhook", "Primary Contact", 10),
        EscalationTier(4, "on_site", "Backup Team", 0),
    ]


async def run_all() -> None:
    # 1. Normal activity short-circuit
    r0 = await run_confirm_then_escalate(
        EscalationRequest("User A", "Routine check", _sample_tiers(), has_normal_activity=True),
        session_id="test-normal",
    )
    assert r0["status"] == "NO_ANOMALY" and r0["final_tier"] == 0 and r0["notified_tiers"] == [], r0

    # 2. Safe reply at Tier 1 -> no downstream disturbance
    r1 = await run_confirm_then_escalate(
        EscalationRequest("User A", "Late wake-up", _sample_tiers(), subject_reply="没事，我起晚了"),
        session_id="test-safe",
    )
    assert r1["status"] == "RESOLVED_BY_SUBJECT" and r1["final_tier"] == 1 and r1["notified_tiers"] == [1], r1

    # 3. Distress reply -> immediate jump to top tier (even if mixed with '好')
    r2 = await run_confirm_then_escalate(
        EscalationRequest("User A", "Silence", _sample_tiers(), subject_reply="不好，我摔倒了快来人"),
        session_id="test-distress",
    )
    assert r2["status"] == "DISTRESS_IMMEDIATE_ESCALATION" and r2["final_tier"] == 4, r2

    # 4. No reply -> acked at Tier 3
    r3 = await run_confirm_then_escalate(
        EscalationRequest("User A", "Silence", _sample_tiers(), tier_acks={"2": False, "3": True}),
        session_id="test-tier3",
    )
    assert r3["status"] == "RESOLVED_AT_TIER" and r3["final_tier"] == 3 and r3["notified_tiers"] == [1, 2, 3], r3

    # 5. No reply -> reaches final Tier 4
    r4 = await run_confirm_then_escalate(
        EscalationRequest("User A", "Silence", _sample_tiers(), tier_acks={}),
        session_id="test-tier4",
    )
    assert r4["status"] == "ESCALATED_TO_FINAL_TIER" and r4["final_tier"] == 4 and r4["notified_tiers"] == [1, 2, 3, 4], r4

    print("ALL 5 confirm-then-escalate-skill TESTS PASSED!")


if __name__ == "__main__":
    asyncio.run(run_all())
