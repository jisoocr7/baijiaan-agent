"""Domain-agnostic 'Confirm-First, Then Escalate' workflow built on openJiuwen Workflow.

Apache-2.0 License | Contributed by Team BaiShiKeAn (BaiJiaAn) to openJiuwen Agentic Hub.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from openjiuwen.core.context_engine import ModelContext
from openjiuwen.core.graph.executable import Input, Output
from openjiuwen.core.session.node import Session
from openjiuwen.core.workflow import (
    End,
    Start,
    Workflow,
    WorkflowCard,
    WorkflowComponent,
    create_workflow_session,
)

DEFAULT_SAFE_KEYWORDS: tuple[str, ...] = (
    "好",
    "没事",
    "安全",
    "在呢",
    "起晚",
    "正常",
    "ok",
    "fine",
    "safe",
    "all good",
)

DEFAULT_DISTRESS_KEYWORDS: tuple[str, ...] = (
    "救命", "摔", "快救", "救我", "求救", "晕", "胸口疼", "喘不上", "起不来", "呼救", "跌倒", "呼吸困难",
    "摔倒",
    "摔了",
    "头晕",
    "胸痛",
    "喘不过气",
    "不舒服",
    "快来人",
    "help",
    "fell",
    "emergency",
    "hurt",
)


@dataclass(frozen=True)
class EscalationTier:
    """Single step in a configurable escalation chain."""

    tier_level: int
    channel: str
    recipient: str
    timeout_minutes: int = 5
    prompt_template: str = ""


@dataclass
class EscalationRequest:
    """Generic input payload for confirm-then-escalate workflow."""

    subject_name: str
    anomaly_summary: str
    tiers: list[EscalationTier]
    has_normal_activity: bool = False
    subject_reply: str = ""
    tier_acks: dict[str, bool] = field(default_factory=dict)
    safe_keywords: list[str] = field(default_factory=lambda: list(DEFAULT_SAFE_KEYWORDS))
    distress_keywords: list[str] = field(default_factory=lambda: list(DEFAULT_DISTRESS_KEYWORDS))

    def to_workflow_inputs(self) -> dict[str, Any]:
        return {
            "subject_name": self.subject_name,
            "anomaly_summary": self.anomaly_summary,
            "tiers": [asdict(t) for t in sorted(self.tiers, key=lambda item: item.tier_level)],
            "has_normal_activity": self.has_normal_activity,
            "subject_reply": self.subject_reply,
            "tier_acks": {str(k): bool(v) for k, v in self.tier_acks.items()},
            "safe_keywords": list(self.safe_keywords),
            "distress_keywords": list(self.distress_keywords),
        }


def is_distress(text: str, keywords=None) -> bool:
    compact = "".join((text or "").casefold().split())
    return any(k.casefold() in compact for k in (keywords or DEFAULT_DISTRESS_KEYWORDS) if k)


def safe_reply(text: str, keywords=None) -> bool:
    import re
    normalized = text.strip().casefold().rstrip("。！!. ")
    if is_distress(text) or any(k in normalized for k in ("不", "别管", "?", "？", "难受", "但是", "可是", "危险", "疼", "痛")):
        return False
    # Parse whole statements with a bounded vocabulary. A substring like “好” in
    # “好像” must never end a check-in. Unknown clauses leave the alert open.
    if len(normalized) > 160:
        return False
    phrases = {k.casefold() for k in (keywords or DEFAULT_SAFE_KEYWORDS) if k}
    phrases.update(("好着呢", "很好", "挺好", "平安", "没事儿", "没问题", "我很好"))
    fillers = ("我", "今天", "今儿", "身体", "现在", "都", "一切", "只是", "就是")
    clauses = re.split(r"[，,。]+", normalized)
    confirmed = False
    for clause in clauses:
        clause = clause.strip()
        if not clause:
            continue
        for prefix in fillers:
            clause = clause.removeprefix(prefix)
        if confirmed and clause in ("有点咳嗽", "有点累", "有点困"):
            continue
        if clause not in phrases and clause.rstrip("了啊呀呢") not in phrases:
            return False
        confirmed = True
    return confirmed


class AnomalyGateComponent(WorkflowComponent):
    """Node 1: Short-circuit if normal activity confirms no real anomaly."""

    async def invoke(self, inputs: Input, session: Session, context: ModelContext) -> Output:
        has_normal = bool(inputs.get("has_normal_activity", False))
        return {
            "subject_name": inputs.get("subject_name", "Subject"),
            "anomaly_summary": inputs.get("anomaly_summary", ""),
            "tiers": inputs.get("tiers") or [],
            "has_normal_activity": has_normal,
            "subject_reply": (inputs.get("subject_reply") or "").strip(),
            "tier_acks": inputs.get("tier_acks") or {},
            "safe_keywords": inputs.get("safe_keywords") or list(DEFAULT_SAFE_KEYWORDS),
            "distress_keywords": inputs.get("distress_keywords") or list(DEFAULT_DISTRESS_KEYWORDS),
            "should_check_in": not has_normal or is_distress(inputs.get("subject_reply", ""), inputs.get("distress_keywords")),
        }


class PrimaryConfirmComponent(WorkflowComponent):
    """Node 2: Ask the subject gently first; classify safe reply vs distress vs silence."""

    async def invoke(self, inputs: Input, session: Session, context: ModelContext) -> Output:
        if not inputs.get("should_check_in", True):
            return {
                **inputs,
                "confirm_outcome": "no_anomaly",
                "primary_prompt": "",
                "baseline_feedback": "Normal activity observed; no intervention required.",
            }

        tiers = inputs.get("tiers") or []
        subject = inputs.get("subject_name", "Subject")
        summary = inputs.get("anomaly_summary", "Unusual inactivity detected.")
        first_tier = tiers[0] if tiers else {"prompt_template": ""}
        prompt_tpl = first_tier.get("prompt_template") or "{subject_name}，检测到「{anomaly_summary}」，请问一切安好吗？回复「正常/好着呢」即可解除提醒。"
        primary_prompt = prompt_tpl.format(subject_name=subject, anomaly_summary=summary)

        reply = (inputs.get("subject_reply") or "").strip()
        distress_kws = [k.lower() for k in (inputs.get("distress_keywords") or [])]
        safe_kws = [k.lower() for k in (inputs.get("safe_keywords") or [])]

        # Distress check ALWAYS takes priority over safe keywords
        if reply and is_distress(reply, distress_kws):
            outcome = "distress"
            feedback = f"Distress signal detected in reply ('{reply}'); bypassing intermediate waits."
        elif reply and safe_reply(reply, safe_kws):
            outcome = "safe"
            feedback = f"Subject confirmed safe ('{reply}'); adjust personal baseline to reduce false alerts."
        else:
            outcome = "no_reply"
            feedback = "No confirmation received from primary subject within Tier-1 window."

        return {
            **inputs,
            "confirm_outcome": outcome,
            "primary_prompt": primary_prompt,
            "baseline_feedback": feedback,
        }


class TieredEscalationComponent(WorkflowComponent):
    """Node 3: Deterministically advance through configured escalation tiers."""

    async def invoke(self, inputs: Input, session: Session, context: ModelContext) -> Output:
        outcome = inputs.get("confirm_outcome", "no_reply")
        tiers: list[dict[str, Any]] = inputs.get("tiers") or []
        feedback = inputs.get("baseline_feedback", "")
        primary_prompt = inputs.get("primary_prompt", "")
        subject_reply = inputs.get("subject_reply", "")

        if outcome == "no_anomaly":
            return {
                "status": "NO_ANOMALY",
                "final_tier": 0,
                "notified_tiers": [],
                "audit_trail": ["[Gate] Normal activity verified; skipped check-in and notifications."],
                "baseline_feedback": feedback,
                "primary_prompt": "",
            }

        tier1 = tiers[0] if tiers else {"tier_level": 1, "channel": "primary", "recipient": inputs.get("subject_name", "Subject"), "timeout_minutes": 5}
        trail = [f"[Tier {tier1['tier_level']} · {tier1['channel']} → {tier1['recipient']}] {primary_prompt}"]

        if outcome == "safe":
            trail.append(f"[Resolved] Subject replied '{subject_reply}' → closed silently without disturbing downstream contacts.")
            return {
                "status": "RESOLVED_BY_SUBJECT",
                "final_tier": int(tier1["tier_level"]),
                "notified_tiers": [int(tier1["tier_level"])],
                "audit_trail": trail,
                "baseline_feedback": feedback,
                "primary_prompt": primary_prompt,
            }

        if outcome == "distress":
            final_tier_obj = tiers[-1] if tiers else tier1
            notified = [int(tier1["tier_level"])]
            trail.append(f"[DISTRESS] Subject replied '{subject_reply}' → immediate jump to highest emergency tier!")
            for t in tiers[1:]:
                lvl = int(t["tier_level"])
                notified.append(lvl)
                trail.append(f"[URGENT Tier {lvl} · {t['channel']} → {t['recipient']}] Dispatched immediately.")
            return {
                "status": "DISTRESS_IMMEDIATE_ESCALATION",
                "final_tier": int(final_tier_obj["tier_level"]),
                "notified_tiers": notified,
                "audit_trail": trail,
                "baseline_feedback": feedback,
                "primary_prompt": primary_prompt,
            }

        # Silence / no reply -> walk tiers 2..N until acknowledged
        trail.append(f"[Timeout {tier1.get('timeout_minutes', 5)}m] No reply from primary subject.")
        tier_acks: dict[str, bool] = inputs.get("tier_acks") or {}
        notified = [int(tier1["tier_level"])]
        last_tier_num = int(tier1["tier_level"])

        for t in tiers[1:]:
            lvl = int(t["tier_level"])
            last_tier_num = lvl
            notified.append(lvl)
            acked = bool(tier_acks.get(str(lvl), False))
            if acked:
                trail.append(f"[Tier {lvl} · {t['channel']} → {t['recipient']}] Acknowledged and taken over.")
                return {
                    "status": "RESOLVED_AT_TIER",
                    "final_tier": lvl,
                    "notified_tiers": notified,
                    "audit_trail": trail,
                    "baseline_feedback": f"Handled by {t['recipient']} at Tier {lvl}.",
                    "primary_prompt": primary_prompt,
                }
            trail.append(
                f"[Tier {lvl} · {t['channel']} → {t['recipient']}] Notified; no ack within {t.get('timeout_minutes', 5)}m."
            )

        return {
            "status": "ESCALATED_TO_FINAL_TIER",
            "final_tier": last_tier_num,
            "notified_tiers": notified,
            "audit_trail": trail,
            "baseline_feedback": "Reached final escalation tier; awaiting responder confirmation.",
            "primary_prompt": primary_prompt,
        }


def build_confirm_then_escalate_workflow(workflow_id: str = "confirm_then_escalate_v1") -> Workflow:
    """Build the reusable openJiuwen Workflow graph."""
    wf = Workflow(
        card=WorkflowCard(
            id=workflow_id,
            name="confirm-then-escalate-skill",
            description="Domain-agnostic confirm-first, tiered-escalation openJiuwen Workflow.",
            version="1.0.0",
        )
    )
    fields = (
        "subject_name",
        "anomaly_summary",
        "tiers",
        "has_normal_activity",
        "subject_reply",
        "tier_acks",
        "safe_keywords",
        "distress_keywords",
    )
    wf.set_start_comp("start", Start(), inputs_schema={f: f"${{{f}}}" for f in fields})
    wf.add_workflow_comp(
        "anomaly_gate",
        AnomalyGateComponent(),
        inputs_schema={f: f"${{start.{f}}}" for f in fields},
    )
    wf.add_workflow_comp(
        "primary_confirm",
        PrimaryConfirmComponent(),
        inputs_schema={
            **{f: f"${{anomaly_gate.{f}}}" for f in fields},
            "should_check_in": "${anomaly_gate.should_check_in}",
        },
    )
    wf.add_workflow_comp(
        "tiered_escalation",
        TieredEscalationComponent(),
        inputs_schema={
            "subject_name": "${primary_confirm.subject_name}",
            "tiers": "${primary_confirm.tiers}",
            "tier_acks": "${primary_confirm.tier_acks}",
            "subject_reply": "${primary_confirm.subject_reply}",
            "confirm_outcome": "${primary_confirm.confirm_outcome}",
            "primary_prompt": "${primary_confirm.primary_prompt}",
            "baseline_feedback": "${primary_confirm.baseline_feedback}",
        },
    )
    wf.set_end_comp(
        "end",
        End(),
        inputs_schema={
            "status": "${tiered_escalation.status}",
            "final_tier": "${tiered_escalation.final_tier}",
            "notified_tiers": "${tiered_escalation.notified_tiers}",
            "audit_trail": "${tiered_escalation.audit_trail}",
            "baseline_feedback": "${tiered_escalation.baseline_feedback}",
            "primary_prompt": "${tiered_escalation.primary_prompt}",
        },
    )
    wf.add_connection("start", "anomaly_gate")
    wf.add_connection("anomaly_gate", "primary_confirm")
    wf.add_connection("primary_confirm", "tiered_escalation")
    wf.add_connection("tiered_escalation", "end")
    return wf


async def run_confirm_then_escalate(
    request: EscalationRequest,
    session_id: str = "cte-session-001",
) -> dict[str, Any]:
    """Execute the openJiuwen Workflow end-to-end and return structured escalation output."""
    wf = build_confirm_then_escalate_workflow()
    result = await wf.invoke(
        inputs=request.to_workflow_inputs(),
        session=create_workflow_session(session_id=session_id),
    )
    return (result.result or {}).get("output", {})
