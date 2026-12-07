"""Cross-industry CLI demo for confirm-then-escalate-skill on real openJiuwen Workflow."""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from escalation_engine import EscalationRequest, EscalationTier, run_confirm_then_escalate


async def main() -> None:
    print("=== Demo 1: Solo Resident Morning Check-in (Subject Replied Safely) ===")
    res1 = await run_confirm_then_escalate(
        EscalationRequest(
            subject_name="Grandma Li",
            anomaly_summary="No morning kettle or door activity 20 min past 06:50 baseline",
            tiers=[
                EscalationTier(1, "voice_terminal", "Grandma Li", 5),
                EscalationTier(2, "phone_call", "Grandma Li Mobile", 3),
                EscalationTier(3, "im_card", "Family Contact", 15),
                EscalationTier(4, "on_site_dispatch", "Community Responder", 0),
            ],
            subject_reply="I'm fine, just woke up late today.",
        ),
        session_id="demo-elder-safe",
    )
    print(json.dumps(res1, ensure_ascii=False, indent=2))

    print("\n=== Demo 2: Night-Shift Lone Worker Safety Check (No Reply -> Tier 3 Ack) ===")
    res2 = await run_confirm_then_escalate(
        EscalationRequest(
            subject_name="Technician Zhang",
            anomaly_summary="Substation patrol checkpoint missed by 15 minutes",
            tiers=[
                EscalationTier(1, "radio_prompt", "Technician Zhang", 3),
                EscalationTier(2, "phone_call", "Technician Mobile", 2),
                EscalationTier(3, "control_room", "Duty Supervisor", 5),
                EscalationTier(4, "site_security", "Plant Emergency Team", 0),
            ],
            subject_reply="",
            tier_acks={"2": False, "3": True},
        ),
        session_id="demo-worker-tier3",
    )
    print(json.dumps(res2, ensure_ascii=False, indent=2))

    print("\n=== Demo 3: Distress Reply -> Immediate Top-Tier Jump ===")
    res3 = await run_confirm_then_escalate(
        EscalationRequest(
            subject_name="Resident Chen",
            anomaly_summary="Prolonged bathroom stay detected",
            tiers=[
                EscalationTier(1, "voice_terminal", "Resident Chen", 5),
                EscalationTier(2, "phone_call", "Resident Phone", 3),
                EscalationTier(3, "im_card", "Emergency Contact", 10),
                EscalationTier(4, "on_site_dispatch", "Community Nurse", 0),
            ],
            subject_reply="Help, I fell down and can't stand up!",
        ),
        session_id="demo-distress",
    )
    print(json.dumps(res3, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
