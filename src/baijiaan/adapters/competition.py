"""Feishu test-group notifications for server-authorized competition sessions only."""
from __future__ import annotations

import asyncio
import re
import time
from collections import deque
from collections.abc import Awaitable, Callable
from typing import Any

import httpx

from baijiaan.schemas.models import ActiveAlert

Receipt = dict[str, Any]
Update = Callable[[str, Receipt], Awaitable[None]]

_MORNING = {
    "WAITING_CHILD_CONFIRM": ("alert", "问安多次未获回应，请家属跟进"),
    "ESCALATED_TO_COMMUNITY": ("escalation", "问安已升级至社区协助阶段"),
    "ESCALATED_AFTER_DISTRESS_REPLY": ("emergency", "问安时收到求助，已紧急升级"),
    "NEIGHBOR_VISIT_REQUESTED": ("neighbor_request", "已请求协助人上门核实"),
}
_RESOLUTIONS = {
    "RESOLVED_BY_ELDER": "本人已确认平安",
    "CONFIRMED_SAFE_BY_CHILD": "家属已核实平安",
    "CASE_HANDLED": "家属已确认处置完成",
    "PROFESSIONAL_HANDOFF": "已移交专业人员",
    "DISMISSED_BY_CHILD": "家属已手动结束提醒，未确认安全",
    "AUTO_RESOLVED_BY_ACTIVITY": "已恢复生活活动，提醒结束",
    "device_fault": "设备异常，转入设备维护流程",
}


_RISK_CARDS = {
    "CALL_RISK_ADVISORY": (
        "钱袋子守护 · 可疑来电",
        "收到可疑来电提醒。请用平时的号码联系家人，核实对方身份。",
    ),
    "PAYMENT_RISK_ADVISORY": (
        "钱袋子守护 · 支付风险提醒",
        "收到支付风险提示。请联系家人，一起核实收款人身份。",
    ),
    "CALL_PAYMENT_ADVISORY": (
        "钱袋子守护 · 来电与支付提醒",
        "收到可疑来电与支付信号。请联系家人，一起核实对方身份。",
    ),
    "CHILD_NOTIFIED_ADVISORY": (
        "钱袋子守护 · 转账风险提醒",
        "检测到可疑来电与大额支付信号。请联系家人，提醒对方先暂停转账，核实收款人身份。",
    ),
    "GUARDRAIL_BLOCKED_ADVISORY": (
        "钱袋子守护 · 可疑指令已拦截",
        "发现外部消息试图干预守护提醒，系统已拦截其中的指令。请联系家人核实消息来源。",
    ),
}


def _card(alert_id: str, kind: str, label: str, risk_status: str = "") -> dict:
    # Only fixed copy and a server-generated case number may leave the service.
    number = alert_id if re.fullmatch(r"alt_[0-9a-f]{8}", alert_id) else "未编号"
    title, label = _RISK_CARDS.get(risk_status, ("联动测试", label))
    return {
        "msg_type": "interactive",
        "card": {
            "header": {
                "template": "red" if kind == "emergency" else "blue",
                "title": {"tag": "plain_text", "content": f"【比赛模拟】百家安{title}"},
            },
            "elements": [{
                "tag": "div",
                "text": {"tag": "plain_text", "content": f"{label}\n模拟事件 {number}，仅供测试。"},
            }],
        },
    }


class CompetitionNotifier:
    """The caller checks the session grant. This channel never uses the family webhook."""

    def __init__(
        self, url: str, *, clock: Callable[[], float] = time.time, on_update: Update | None = None,
        transport: httpx.AsyncBaseTransport | None = None, can_send: Callable[[str], bool] | None = None,
    ) -> None:
        self._url = url.strip()
        self._clock = clock
        self._on_update = on_update
        self._transport = transport
        self._can_send = can_send
        self._attempts: deque[float] = deque()
        self._history: dict[tuple[str, str, str], Receipt] = {}

    def latest(self, uid: str, alert_id: str | None = None) -> Receipt | None:
        # Order by event, not by completion of a possibly slower previous request.
        for (user, aid, _), receipt in reversed(self._history.items()):
            if user == uid and (alert_id is None or aid == alert_id):
                return receipt.copy()
        return None

    def clear(self, uid: str) -> None:
        for key in list(self._history):
            if key[0] == uid:
                del self._history[key]
        # The test group shares a single quota even across session resets.

    async def notify(self, alert: ActiveAlert, voice_prompt: str = "") -> dict:
        event = None
        if alert.category == "sos":
            event = ("emergency", "收到主动求助，请家属跟进")
        elif alert.category == "emergency":
            event = ("emergency", "收到环境安全告警，请家属跟进")
        elif alert.category == "scam_risk":
            event = ("alert", "收到风险提醒，请家属核实")
        elif alert.category == "morning_anomaly":
            event = _MORNING.get(alert.status)
        if alert.resolved or not event:
            return {"sent": False, "reason": "not_notifiable", "receipt": None}
        receipt = await self._deliver(
            alert.user_id, alert.alert_id, *event,
            risk_status=alert.status if alert.category == "scam_risk" else "",
        )
        return {"sent": receipt["feishu_notified"], "receipt": receipt}

    async def handle_frame(self, uid: str, kind: str, data: dict) -> None:
        """Observe case transitions only. Initial warnings are delivered by notify()."""
        if kind not in {"child_action", "elder_reply", "morning_guard"}:
            return
        alert = data.get("alert") or {}
        aid = alert.get("alert_id")
        if not aid or alert.get("user_id", uid) != uid:
            return
        if alert.get("resolved"):
            label = _RESOLUTIONS.get(alert.get("status"))
            # An ordinary greeting followed by "I'm OK" stays local.
            if label and (kind == "child_action" or self.latest(uid, aid)):
                await self._deliver(uid, aid, "resolution", label)
        elif kind == "child_action":
            if (alert.get("handling") == "take_over" and alert.get("owner") == "family"
                    and (uid, aid, "take_over") not in self._history):
                await self._deliver(uid, aid, "take_over", "家属已接手，正在核实")
            elif alert.get("status") == "NEIGHBOR_DISPATCHED":
                await self._deliver(uid, aid, "neighbor_request", "已请求协助人上门核实")

    async def _publish(self, uid: str, receipt: Receipt) -> None:
        if self._on_update:
            try:
                await self._on_update(uid, receipt.copy())
            except (OSError, RuntimeError, ValueError):
                # A disconnected WebSocket must not change the bot receipt.
                return

    async def _deliver(self, uid: str, aid: str, kind: str, label: str, *, risk_status: str = "") -> Receipt:
        key = (uid, aid, kind)
        if key in self._history:
            return self._history[key].copy()
        now = self._clock()
        while self._attempts and self._attempts[0] <= now - 60:
            self._attempts.popleft()
        reason = None
        if not self._url:
            reason = "not_configured"
        elif len(self._attempts) >= (12 if kind == "emergency" else 8):
            reason = "rate_limited"

        receipt = {
            "alert_id": aid, "kind": kind, "status": "suppressed" if reason else "pending",
            "feishu_notified": False, "sent_at": None, "reason": reason, "updated_at": now,
        }
        # Reserve before the first await so concurrent duplicates never post twice.
        if len(self._history) >= 256:
            del self._history[next(iter(self._history))]
        self._history[key] = receipt
        if reason:
            await self._publish(uid, receipt)
            return receipt.copy()
        self._attempts.append(now)
        try:
            await self._publish(uid, receipt)
            if self._history.get(key) is not receipt:
                return dict(receipt, status="suppressed", reason="cleared")
            if self._can_send is not None and not self._can_send(uid):
                receipt.update(status="suppressed", reason="inactive", updated_at=self._clock())
                if self._history.get(key) is receipt:
                    await self._publish(uid, receipt)
                return receipt.copy()
            failure = await self._send(_card(aid, kind, label, risk_status))
        except asyncio.CancelledError:
            receipt.update(status="failed", reason="cancelled", updated_at=self._clock())
            raise
        now = self._clock()
        receipt.update(status="failed" if failure else "sent", feishu_notified=not failure,
                       sent_at=None if failure else now, reason=failure, updated_at=now)
        # Do not let a slow warning overwrite a newer takeover or resolution on WS.
        if self._history.get(key) is receipt and self.latest(uid, aid) == receipt:
            await self._publish(uid, receipt)
        return receipt.copy()

    async def _send(self, card: dict) -> str | None:
        # The transport API avoids HTTP client's request URL logging at INFO.
        # No redirects, no ambient proxy, no retries on uncertain delivery.
        try:
            async with asyncio.timeout(4):
                async with self._transport or httpx.AsyncHTTPTransport(trust_env=False) as transport:
                    response = await transport.handle_async_request(httpx.Request("POST", self._url, json=card))
                    try:
                        if not response.is_success:
                            return "http_error"
                        await response.aread()
                        result = response.json()
                    finally:
                        await response.aclose()
        except (TimeoutError, httpx.TimeoutException):
            return "timeout"
        except ValueError:
            return "invalid_response"
        except (httpx.HTTPError, httpx.InvalidURL, OSError, RuntimeError):
            return "network_error"
        if not isinstance(result, dict):
            return "invalid_response"
        code = result.get("code", result.get("StatusCode"))
        if type(code) is not int:
            return "invalid_response"
        return None if code == 0 else "rejected"
