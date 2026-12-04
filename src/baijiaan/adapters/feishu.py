"""Feishu group bot interactive card adapter for child-side notifications."""
from __future__ import annotations

from typing import Any

import httpx

from baijiaan.schemas.models import ActiveAlert


class FeishuNotifier:
    """Sends BaiJiaAn safety reminder cards to a Feishu group webhook."""

    def __init__(self, webhook_url: str = "") -> None:
        self.webhook_url = webhook_url.strip()

    def build_card_payload(self, alert: ActiveAlert, voice_prompt: str = "") -> dict[str, Any]:
        header_template = "red" if alert.level >= 4 else "orange"
        timeline_md = "\n".join(f"- **{item.time}**　{item.text}" for item in alert.timeline)
        elements: list[dict[str, Any]] = [
            {
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": f"**⚠️ {alert.title}**\n当前级别：第 {alert.level} 级（{alert.status}）",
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
                    "elements": [{"tag": "plain_text", "content": f"音箱/电视已播报：{voice_prompt}"}],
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
        if not self.webhook_url:
            return {"sent": False, "reason": "FEISHU_WEBHOOK_URL 未配置（已保留卡片预览）", "card": payload}
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(self.webhook_url, json=payload)
                return {"sent": resp.is_success, "status_code": resp.status_code, "body": resp.text[:200]}
        except Exception as exc:
            return {"sent": False, "reason": str(exc)}
