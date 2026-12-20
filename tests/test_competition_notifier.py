"""Isolated competition receipts. Every HTTP request goes through MockTransport."""
import asyncio
import json
import unittest

import httpx

from baijiaan.adapters.competition import CompetitionNotifier
from baijiaan.schemas.models import ActiveAlert, TimelineItem

UID = "verify_" + "a" * 32
URL = "https://example.invalid/competition"


def alert(category="sos", status="EMERGENCY_TRIGGERED", **kwargs):
    return ActiveAlert(
        user_id=UID, category=category, status=status, title="私密标题", voice_prompt="私密语音",
        timeline=[TimelineItem(time="00:00", text="私密时间线")], **kwargs,
    )


class CompetitionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.now = 120.0
        self.cards = []
        self.updates = []
        self.bot = self.notifier(self.accept)

    def notifier(self, handler, *, url=URL, callback=None):
        return CompetitionNotifier(
            url, clock=lambda: self.now, on_update=callback or self.record,
            transport=httpx.MockTransport(handler),
        )

    def accept(self, request):
        self.cards.append(json.dumps(json.loads(request.content), ensure_ascii=False))
        return httpx.Response(200, json={"code": 0})

    async def record(self, uid, receipt):
        self.updates.append((uid, receipt))

    async def test_receipt_and_card_are_redacted(self):
        a = alert()
        result = await self.bot.notify(a, "私密问候")
        self.assertTrue(result["sent"])
        self.assertEqual([r["status"] for _, r in self.updates], ["pending", "sent"])
        self.assertEqual(result["receipt"], self.bot.latest(UID, a.alert_id))
        self.assertEqual(result["receipt"]["sent_at"], self.now)
        self.assertTrue(result["receipt"]["feishu_notified"])
        self.assertIn("比赛模拟", self.cards[0])
        self.assertIn(a.alert_id, self.cards[0])
        self.assertNotIn(UID, self.cards[0])
        self.assertNotIn("私密", repr((self.cards, self.updates)))
        result["receipt"]["status"] = "corrupted"
        self.assertEqual(self.bot.latest(UID)["status"], "sent")

    async def test_greeting_and_unrelated_frames_remain_silent(self):
        a = alert("morning_anomaly", "WAITING_ELDER_REPLY")
        for status in ("WAITING_ELDER_REPLY", "WAITING_PHONE_CONFIRM", "BEFORE_BASELINE"):
            a.status = status
            self.assertFalse((await self.bot.notify(a))["sent"])
        a.status, a.resolved = "RESOLVED_BY_ELDER", True
        for kind in ("morning_guard", "elder_reply", "thinking", "notification"):
            await self.bot.handle_frame(UID, kind, {"alert": a.model_dump()})
        await self.bot.handle_frame("other", "child_action", {"alert": a.model_dump()})
        self.assertFalse(self.cards)
        self.assertIsNone(self.bot.latest(UID))

    async def test_escalations_and_elder_reply(self):
        a = alert("morning_anomaly", "WAITING_CHILD_CONFIRM")
        for status, expected in [
            ("WAITING_CHILD_CONFIRM", "alert"), ("ESCALATED_TO_COMMUNITY", "escalation"),
            ("NEIGHBOR_VISIT_REQUESTED", "neighbor_request"),
            ("ESCALATED_AFTER_DISTRESS_REPLY", "emergency"),
        ]:
            a.status = status
            await self.bot.notify(a)
            await self.bot.handle_frame(UID, "morning_guard", {"alert": a.model_dump()})
            self.assertEqual(self.bot.latest(UID)["kind"], expected)
        a.resolved, a.status = True, "RESOLVED_BY_ELDER"
        await self.bot.handle_frame(UID, "elder_reply", {"alert": a.model_dump()})
        self.assertEqual(len(self.cards), 5)
        self.assertIn("本人已确认平安", self.cards[-1])

    async def test_take_over_and_resolution_are_idempotent(self):
        a = alert("emergency")
        await self.bot.notify(a)
        a.owner, a.handling = "family", "take_over"
        for _ in range(2):
            await self.bot.handle_frame(UID, "child_action", {"alert": a.model_dump()})
        self.assertEqual(self.bot.latest(UID)["kind"], "take_over")
        a.status = "NEIGHBOR_DISPATCHED"
        await self.bot.handle_frame(UID, "child_action", {"alert": a.model_dump()})
        self.assertIn("上门核实", self.cards[-1])
        a.resolved, a.status = True, "CASE_HANDLED"
        for _ in range(2):
            await self.bot.handle_frame(UID, "child_action", {"alert": a.model_dump()})
        self.assertEqual(len(self.cards), 4)
        self.assertEqual(self.bot.latest(UID)["kind"], "resolution")
        self.assertIn("处置完成", self.cards[-1])
        self.assertNotIn("平安", self.cards[-1])

    async def test_resolution_wording(self):
        for status, text in [
            ("DISMISSED_BY_CHILD", "未确认安全"), ("PROFESSIONAL_HANDOFF", "移交专业人员"),
            ("CONFIRMED_SAFE_BY_CHILD", "核实平安"),
        ]:
            a = alert("scam_risk", "CHILD_NOTIFIED_ADVISORY")
            await self.bot.notify(a)
            a.status, a.resolved = status, True
            await self.bot.handle_frame(UID, "child_action", {"alert": a.model_dump()})
            self.assertIn(text, self.cards[-1])

    async def test_group_limit_reserves_urgent_slots_even_across_clears(self):
        for _ in range(8):
            self.assertTrue((await self.bot.notify(alert("scam_risk")))["sent"])
        self.bot.clear(UID)
        self.assertIsNone(self.bot.latest(UID))
        self.assertFalse((await self.bot.notify(alert("scam_risk")))["sent"])
        self.assertEqual(self.bot.latest(UID)["reason"], "rate_limited")
        for category in ("sos", "emergency", "sos", "emergency"):
            self.assertTrue((await self.bot.notify(alert(category)))["sent"])
        self.assertFalse((await self.bot.notify(alert()))["sent"])
        self.assertEqual(self.bot.latest(UID)["status"], "suppressed")
        self.assertEqual(len(self.cards), 12)
        self.now += 60
        self.assertTrue((await self.bot.notify(alert()))["sent"])
        empty = self.notifier(self.accept, url="")
        self.assertFalse((await empty.notify(alert()))["sent"])
        self.assertEqual(empty.latest(UID)["reason"], "not_configured")
        self.assertEqual(len(self.cards), 13)

    async def test_failure_receipts_never_echo_remote_content(self):
        for outcome, reason in [
            (httpx.Response(302, headers={"Location": URL}), "http_error"),
            (httpx.Response(503, json={"code": 0}), "http_error"),
            (httpx.Response(200, json={"code": 4, "msg": URL}), "rejected"),
            (httpx.Response(200, json={"code": False}), "invalid_response"),
            (httpx.Response(200, text=URL), "invalid_response"),
            (httpx.ReadTimeout(URL), "timeout"), (httpx.ConnectError(URL), "network_error"),
        ]:
            def handler(request, outcome=outcome):
                if isinstance(outcome, Exception):
                    raise outcome
                return outcome
            result = await self.notifier(handler).notify(alert())
            self.assertFalse(result["sent"])
            receipt = result["receipt"]
            self.assertEqual((receipt["status"], receipt["reason"]), ("failed", reason))
            self.assertIsNone(receipt["sent_at"])
            self.assertNotIn(URL, repr((result, self.updates)))

    async def test_revoked_during_pending_does_not_send(self):
        active = {UID}

        async def revoke(uid, receipt):
            await self.record(uid, receipt)
            active.discard(uid)

        bot = CompetitionNotifier(URL, transport=httpx.MockTransport(self.accept),
                                  on_update=revoke, can_send=active.__contains__)
        result = await bot.notify(alert())
        self.assertFalse(result["sent"])
        self.assertFalse(self.cards)
        self.assertEqual(bot.latest(UID)["reason"], "inactive")
        self.assertEqual([r["status"] for _, r in self.updates], ["pending", "suppressed"])

    async def test_inflight_duplicate_and_clear(self):
        started, release = asyncio.Event(), asyncio.Event()

        async def slow(request):
            started.set()
            await release.wait()
            return self.accept(request)

        bot = self.notifier(slow)
        a = alert()
        task = asyncio.create_task(bot.notify(a))
        await asyncio.wait_for(started.wait(), 1)
        self.assertEqual((await bot.notify(a))["receipt"]["status"], "pending")
        bot.clear(UID)
        release.set()
        await task
        self.assertEqual(len(self.cards), 1)
        self.assertIsNone(bot.latest(UID))
        self.assertEqual([r["status"] for _, r in self.updates], ["pending"])

    async def test_late_warning_cannot_overwrite_takeover(self):
        started, release = asyncio.Event(), asyncio.Event()

        async def slow_first(request):
            if not started.is_set():
                started.set()
                await release.wait()
            return self.accept(request)

        bot = self.notifier(slow_first)
        a = alert()
        task = asyncio.create_task(bot.notify(a))
        await asyncio.wait_for(started.wait(), 1)
        a.owner, a.handling = "family", "take_over"
        await bot.handle_frame(UID, "child_action", {"alert": a.model_dump()})
        release.set()
        await task
        self.assertEqual(bot.latest(UID)["kind"], "take_over")
        self.assertEqual(self.updates[-1][1]["kind"], "take_over")

    async def test_websocket_error_does_not_override_bot_receipt(self):
        async def disconnected(*args):
            raise RuntimeError("offline")

        bot = self.notifier(lambda request: httpx.Response(200, json={"StatusCode": 0}),
                            callback=disconnected)
        self.assertTrue((await bot.notify(alert()))["sent"])
        self.assertEqual(bot.latest(UID)["status"], "sent")
