"""One openJiuwen transition per observation, reply, acknowledgement or expired deadline."""

from typing import Literal

from openjiuwen.core.workflow import End, Start, Workflow, WorkflowCard
from pydantic import BaseModel, Field

from .skill.escalation_engine import (
    AnomalyGateComponent,
    EscalationRequest,
    EscalationTier,
    PrimaryConfirmComponent,
    TieredEscalationComponent,
)

WAIT = {
    1: "WAITING_ELDER_REPLY",
    2: "WAITING_PHONE_CONFIRM",
    3: "WAITING_CHILD_CONFIRM",
    4: "ESCALATED_TO_COMMUNITY",
}
DELAYS = {1: 300, 2: 180, 3: 900}


class Observation(BaseModel):
    action: Literal[
        "check",
        "timeout",
        "activity",
        "reply",
        "callback_confirmed_safe",
        "request_neighbor_visit",
        "dismiss",
    ] = "check"
    level: int = Field(default=1, ge=1, le=4)
    summary: str = ""
    reply: str = ""
    normal: bool = False
    fault: bool = False
    early: bool = False
    veto_safe: bool = False
    protected: bool = False


class Decision(BaseModel):
    status: str
    level: int = Field(ge=0, le=4)
    resolved: bool = False
    notify: bool = False
    delay: int | None = None


class EvidenceGate(AnomalyGateComponent):
    async def invoke(self, inputs, session, context):
        obs = Observation.model_validate(inputs["observation"])
        req = EscalationRequest(
            "本人",
            obs.summary,
            [
                EscalationTier(i, ch, ch, DELAYS.get(i, 0))
                for i, ch in enumerate(("voice", "phone", "family", "community"), 1)
            ],
            has_normal_activity=obs.normal,
            subject_reply=obs.reply,
            tier_acks={"3": obs.action == "callback_confirmed_safe"},
        )
        data = await super().invoke(req.to_workflow_inputs(), session, context)
        return {"data": data, "obs": obs.model_dump()}


class Confirm(PrimaryConfirmComponent):
    async def invoke(self, inputs, session, context):
        data = await super().invoke(inputs["data"], session, context)
        return {"data": data, "obs": inputs["obs"]}


class Dispatch(TieredEscalationComponent):
    async def invoke(self, inputs, session, context):
        obs = Observation.model_validate(inputs["obs"])
        data = inputs["data"]
        if obs.veto_safe and data["confirm_outcome"] == "safe":
            data["confirm_outcome"] = "no_reply"
        # Skill computes the escalation plan. Only release a stage after its deadline.
        plan = await super().invoke(data, session, context)
        status = plan["status"]
        if status == "DISTRESS_IMMEDIATE_ESCALATION":
            result = Decision(status="ESCALATED_AFTER_DISTRESS_REPLY", level=4, notify=True)
        elif status == "RESOLVED_AT_TIER":
            result = Decision(status="CONFIRMED_SAFE_BY_CHILD", level=obs.level, resolved=True)
        elif obs.protected:
            result = Decision(status="ESCALATED_AFTER_DISTRESS_REPLY", level=4)
        elif obs.fault and obs.action == "activity":
            result = Decision(status="device_fault", level=obs.level, resolved=True)
        elif obs.action == "request_neighbor_visit":
            result = Decision(status="NEIGHBOR_VISIT_REQUESTED", level=4, notify=True)
        elif obs.action == "dismiss":
            result = Decision(status="DISMISSED_BY_CHILD", level=obs.level, resolved=True)
        elif status == "RESOLVED_BY_SUBJECT":
            result = Decision(status="RESOLVED_BY_ELDER", level=1, resolved=True)
        elif status == "NO_ANOMALY":
            result = Decision(
                status="AUTO_RESOLVED_BY_ACTIVITY",
                level=obs.level if obs.action == "activity" else 0,
                resolved=True,
            )
        elif obs.fault or obs.early:
            result = Decision(status="device_fault" if obs.fault else "BEFORE_BASELINE", level=0)
        else:
            level = min(obs.level + int(obs.action == "timeout"), plan["final_tier"])
            result = Decision(
                status=WAIT[level],
                level=level,
                delay=DELAYS.get(level),
                notify=level >= 3 and obs.action == "timeout",
            )
        return {"decision": result.model_dump()}


def build_morning_guard_workflow() -> Workflow:
    wf = Workflow(
        card=WorkflowCard(
            id="baijiaan_morning_guard_v1",
            name="morning_guard",
            version="1.0.0",
            description="按事件推进分级守护",
        )
    )
    wf.set_start_comp("start", Start(), inputs_schema={"observation": "${observation}"})
    wf.add_workflow_comp("gate", EvidenceGate(), inputs_schema={"observation": "${start.observation}"})
    for prev, name, node in [("gate", "confirm", Confirm()), ("confirm", "dispatch", Dispatch())]:
        wf.add_workflow_comp(
            name, node, inputs_schema={k: "${" + prev + "." + k + "}" for k in ("data", "obs")}
        )
    wf.set_end_comp("end", End(), inputs_schema={"decision": "${dispatch.decision}"})
    for a, b in zip(("start", "gate", "confirm", "dispatch"), ("gate", "confirm", "dispatch", "end")):
        wf.add_connection(a, b)
    return wf
