"""Feishu group bot interactive card adapter for child-side notifications."""
from __future__ import annotations

import re
from typing import Any

import httpx

from baijiaan.schemas.models import ActiveAlert
from baijiaan.memory.store import scrub_forbidden_fields


_STATUS_LABELS: dict[str, str] = {
    "WAITING_ELDER_REPLY": "等待老人语音/电视回应",
    "WAITING_CHILD_CONFIRM": "等待子女回拨确认",
    "EMERGENCY_TRIGGERED": "高危紧急 · 请立即核实",
    "NEIGHBOR_VISIT_REQUESTED": "已请求邻居协助（模拟）",
    "CALL_RISK_ADVISORY": "可疑来电待核实",
    "CALL_PAYMENT_ADVISORY": "来电与支付风险待核实",
    "PAYMENT_RISK_ADVISORY": "支付风险待核实",
    "RISK_REVIEW_ADVISORY": "风险提示待核实",
    "CHILD_NOTIFIED_ADVISORY": "来电与支付风险待核实",
    "GUARDRAIL_BLOCKED_ADVISORY": "安全护栏已拦截 · 请核实消息来源",
    "ESCALATED_TO_COMMUNITY": "社区协助阶段（模拟）",
    "ESCALATED_AFTER_DISTRESS_REPLY": "老人疑似不适 · 已紧急升级",
    "RESOLVED_BY_ELDER": "老人本人已确认安全",
    "CONFIRMED_SAFE_BY_CHILD": "子女已回拨确认安全",
    "NEIGHBOR_DISPATCHED": "已派发邻居上门核实",
    "DISMISSED_BY_CHILD": "子女已确认结束提醒",
}


def is_verification_user(user_id: str) -> bool:
    """Reserved synthetic accounts never deliver to any external chat."""
    return re.fullmatch(r"verify_[a-f0-9]{32}", user_id) is not None


class FeishuNotifier:
    """Sends BaiJiaAn safety reminder cards to a Feishu group webhook."""

    def __init__(self, webhook_url: str = "") -> None:
        self.webhook_url = webhook_url.strip()
        self.suppressed = 0

    def build_card_payload(self, alert: ActiveAlert, voice_prompt: str = "") -> dict[str, Any]:
        voice_prompt = scrub_forbidden_fields(voice_prompt)
        header_template = "red" if alert.level >= 4 else "orange"
        status_cn = _STATUS_LABELS.get(alert.status, alert.status)
        timeline_md = "\n".join(f"- **{item.time}**　{scrub_forbidden_fields(item.text)}" for item in alert.timeline)
        elements: list[dict[str, Any]] = [
            {
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": f"**⚠️ {scrub_forbidden_fields(alert.title)}**\n当前级别：第 {alert.level} 级（{status_cn}）",
                },
            },
            {"tag": "hr"},
            {
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": f"**事件时间线**\n{timeline_md}",
                },
            },
        ]
        if voice_prompt:
            elements.append(
                {
                    "tag": "note",
                    "elements": [{"tag": "plain_text", "content": f"提示内容：{voice_prompt}"}],
                }
            )
        return {
            "msg_type": "interactive",
            "card": {
                "header": {
                    "template": header_template,
                    "title": {"tag": "plain_text", "content": "安 · 百家安平安提醒"},
                },
                "elements": elements,
            },
        }

    async def notify(self, alert: ActiveAlert, voice_prompt: str = "") -> dict[str, Any]:
        payload = self.build_card_payload(alert, voice_prompt)
        if is_verification_user(alert.user_id):
            self.suppressed += 1
            return {"sent": False, "reason": "isolated_verification", "card": payload}
        if not self.webhook_url:
            return {"sent": False, "reason": "FEISHU_WEBHOOK_URL 未配置（已保留卡片预览）", "card": payload}
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(self.webhook_url, json=payload)
                result = resp.json()
                ok = isinstance(result, dict) and result.get("code", result.get("StatusCode")) == 0
                return {"sent": bool(resp.is_success and ok), "status_code": resp.status_code}
        except Exception as exc:
            return {"sent": False, "reason": type(exc).__name__}
