"""Minimal openJiuwen Workflow verifying BaiJiaAn's 'ask first, then escalate' flow."""
from __future__ import annotations

from openjiuwen.core.context_engine import ModelContext
from openjiuwen.core.graph.executable import Input, Output
from openjiuwen.core.session.node import Session
from openjiuwen.core.workflow import (
    End,
    Start,
    Workflow,
    WorkflowCard,
    WorkflowComponent,
)


class BaselineRiskCheckComponent(WorkflowComponent):
    """Node 1: Compare multi-signal morning activity against personal routine baseline."""

    async def invoke(self, inputs: Input, session: Session, context: ModelContext) -> Output:
        elder_name = inputs.get("elder_name", "王奶奶")
        baseline_time = inputs.get("baseline_kettle_time", "06:50")
        check_time = inputs.get("check_time", "07:10")
        kettle_active = bool(inputs.get("kettle_active", False))
        door_opened = bool(inputs.get("door_opened", False))
        phone_steps = int(inputs.get("phone_steps", 0))

        has_activity = kettle_active or door_opened or phone_steps > 0
        risk_level = "low" if has_activity else "high"
        reason = (
            "检测到晨间正常活动，作息符合基线。"
            if has_activity
            else f"平时 {baseline_time} 起床烧水，今日 {check_time} 仍未见智能插座、门磁与手机活动。"
        )
        return {
            "elder_name": elder_name,
            "check_time": check_time,
            "risk_level": risk_level,
            "reason": reason,
            "voice_reply": inputs.get("simulated_voice_reply", ""),
            "phone_answered": bool(inputs.get("simulated_phone_answered", False)),
            "child_confirmed": bool(inputs.get("simulated_child_confirmed", False)),
        }


class VoiceGreetingComponent(WorkflowComponent):
    """Node 2: 'Ask the elder first' via voice terminal / TV before alarming family."""

    async def invoke(self, inputs: Input, session: Session, context: ModelContext) -> Output:
        elder_name = inputs["elder_name"]
        risk_level = inputs["risk_level"]
        if risk_level == "low":
            return {
                **inputs,
                "greeting_sent": False,
                "elder_confirmed_safe": True,
                "memory_update": "无需更新基线，作息正常。",
            }

        greeting_text = f"{elder_name}，早上好呀，今天身体还好吗？说一声‘好着呢’就行。"
        reply = (inputs.get("voice_reply") or "").strip()
        confirmed_safe = any(k in reply for k in ("好", "没事", "起晚", "在呢"))
        memory_update = (
            f"记录本人反馈「{reply}」，微调晨间作息基线以减少类似误报。"
            if confirmed_safe
            else "07:10 语音终端主动问候 5 分钟内未回应。"
        )
        return {
            **inputs,
            "greeting_sent": True,
            "greeting_text": greeting_text,
            "elder_confirmed_safe": confirmed_safe,
            "memory_update": memory_update,
        }


class EscalationDispatchComponent(WorkflowComponent):
    """Node 3: Deterministic tiered escalation (elder phone -> child -> neighbor/community)."""

    async def invoke(self, inputs: Input, session: Session, context: ModelContext) -> Output:
        if inputs.get("elder_confirmed_safe"):
            return {
                "status": "RESOLVED_BY_ELDER",
                "escalation_level": 1,
                "actions": [
                    f"[07:10 语音终端] {inputs.get('greeting_text', '跳过问候')}",
                    f"[本人回应] {inputs.get('voice_reply') or '活动正常'} -> 解除本次告警，不打扰子女",
                ],
                "memory_update": inputs.get("memory_update", ""),
            }

        actions = [
            f"[07:10 语音终端] 播报：{inputs.get('greeting_text')} -> 未回应",
        ]
        if inputs.get("phone_answered"):
            actions.append("[07:15 老人手机] 自动外呼已接听 -> 确认安全，解除告警")
            return {
                "status": "RESOLVED_BY_PHONE",
                "escalation_level": 2,
                "actions": actions,
                "memory_update": "老人通过电话确认安全。",
            }

        actions.append("[07:15 老人手机] 自动拨打老人手机 -> 无人接听")
        actions.append("[07:18 子女端通知] 推送平安提醒卡片（附昨晚 21:40 至今时间线 + 立即回拨 / 联系邻居）")
        if inputs.get("child_confirmed"):
            actions.append("[07:20 子女确认] 子女已回拨或接管处理")
            return {
                "status": "HANDLED_BY_CHILD",
                "escalation_level": 3,
                "actions": actions,
                "memory_update": "已由子女跟进处理。",
            }

        actions.append("[07:33 邻居/社区兜底] 子女超时未确认或一键求助 -> 通知已授权邻居张婶与社区网格员上门核实")
        return {
            "status": "ESCALATED_TO_COMMUNITY",
            "escalation_level": 4,
            "actions": actions,
            "memory_update": "触发完整四级守护链路，等待上门核实反馈写入情景记忆。",
        }


def build_morning_guard_workflow() -> Workflow:
    """Build BaiJiaAn's minimal end-to-end guardian workflow on openJiuwen."""
    wf = Workflow(
        card=WorkflowCard(
            id="baijiaan_morning_guard_v1",
            name="baijiaan_morning_guard",
            description="百家安晨间无感异常检测与先问后升分级呼叫工作流",
            version="0.1.0",
        )
    )
    wf.set_start_comp(
        "start",
        Start(),
        inputs_schema={
            "elder_name": "${elder_name}",
            "baseline_kettle_time": "${baseline_kettle_time}",
            "check_time": "${check_time}",
            "kettle_active": "${kettle_active}",
            "door_opened": "${door_opened}",
            "phone_steps": "${phone_steps}",
            "simulated_voice_reply": "${simulated_voice_reply}",
            "simulated_phone_answered": "${simulated_phone_answered}",
            "simulated_child_confirmed": "${simulated_child_confirmed}",
        },
    )
    wf.add_workflow_comp(
        "risk_check",
        BaselineRiskCheckComponent(),
        inputs_schema={
            "elder_name": "${start.elder_name}",
            "baseline_kettle_time": "${start.baseline_kettle_time}",
            "check_time": "${start.check_time}",
            "kettle_active": "${start.kettle_active}",
            "door_opened": "${start.door_opened}",
            "phone_steps": "${start.phone_steps}",
            "simulated_voice_reply": "${start.simulated_voice_reply}",
            "simulated_phone_answered": "${start.simulated_phone_answered}",
            "simulated_child_confirmed": "${start.simulated_child_confirmed}",
        },
    )
    wf.add_workflow_comp(
        "voice_greeting",
        VoiceGreetingComponent(),
        inputs_schema={
            "elder_name": "${risk_check.elder_name}",
            "check_time": "${risk_check.check_time}",
            "risk_level": "${risk_check.risk_level}",
            "reason": "${risk_check.reason}",
            "voice_reply": "${risk_check.voice_reply}",
            "phone_answered": "${risk_check.phone_answered}",
            "child_confirmed": "${risk_check.child_confirmed}",
        },
    )
    wf.add_workflow_comp(
        "escalation",
        EscalationDispatchComponent(),
        inputs_schema={
            "elder_confirmed_safe": "${voice_greeting.elder_confirmed_safe}",
            "greeting_text": "${voice_greeting.greeting_text}",
            "voice_reply": "${voice_greeting.voice_reply}",
            "phone_answered": "${voice_greeting.phone_answered}",
            "child_confirmed": "${voice_greeting.child_confirmed}",
            "memory_update": "${voice_greeting.memory_update}",
        },
    )
    wf.set_end_comp(
        "end",
        End(),
        inputs_schema={
            "status": "${escalation.status}",
            "escalation_level": "${escalation.escalation_level}",
            "actions": "${escalation.actions}",
            "memory_update": "${escalation.memory_update}",
        },
    )
    wf.add_connection("start", "risk_check")
    wf.add_connection("risk_check", "voice_greeting")
    wf.add_connection("voice_greeting", "escalation")
    wf.add_connection("escalation", "end")
    return wf
