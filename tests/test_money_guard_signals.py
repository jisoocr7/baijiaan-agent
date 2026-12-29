"""Money-guard evidence through the event, WebSocket and notification boundaries."""
import json
import unittest

import httpx

from baijiaan.adapters.competition import CompetitionNotifier
from baijiaan.adapters.feishu import FeishuNotifier
from baijiaan.agents.guardian_agents import BaiJiaAnAgentBrain
from baijiaan.config import Settings
from baijiaan.hub.event_hub import BaiJiaAnEventHub
from baijiaan.memory.store import BaiJiaAnMemoryStore
from baijiaan.schemas.events import StandardEvent


class MoneyGuardSignals(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.frames = []
        self.cards = []
        memory = BaiJiaAnMemoryStore(None)
        self.addCleanup(memory.close)

        async def broadcast(uid, frame):
            self.frames.append(frame)

        def record(request):
            self.cards.append(json.loads(request.content))
            return httpx.Response(200, json={"code": 0})

        bot = CompetitionNotifier("https://example.invalid", transport=httpx.MockTransport(record))
        self.hub = BaiJiaAnEventHub(
            memory, BaiJiaAnAgentBrain(Settings(llm_api_key="")), broadcast, bot.notify,
        )
        self.addAsyncCleanup(self.hub.close)

    async def risk(self, **payload):
        return await self.hub.ingest_event(StandardEvent(
            user_id="elder_001", type="scam_risk", source="mobile.guard", payload=payload,
        ))

    async def test_call_alone_never_invents_a_purchase(self):
        self.hub.memory.update_consent("elder_001", child_share_summary_only=False)
        response = await self.risk(call_risk="疑似冒充客服")
        alert = response.active_alert
        self.assertTrue(response.feishu_notified)
        self.assertEqual(alert.level, 3)
        self.assertEqual(self.frames[-1]["kind"], "scam_alert")
        self.assertIn("来电", response.voice_tts_text)
        self.assertIn("来电", alert.title)
        self.assertIn("疑似冒充客服", alert.timeline[0].text)
        family = FeishuNotifier().build_card_payload(alert, response.voice_tts_text)
        self.assertEqual(len(self.cards), 1)
        self.assertIn("来电", str(self.cards))
        self.assertNotIn("冒充客服", str(self.cards))
        visible = str([response, family, self.frames, self.cards])
        for invented in ("大额", "8800", "直播间", "银行", "支付"):
            self.assertNotIn(invented, visible)

    async def test_related_amount_preserves_the_call_without_labeling_it_large(self):
        response = await self.risk(call_risk="疑似冒充客服", amount=12.5)
        for visible in (response.active_alert.title, str(self.cards)):
            self.assertIn("来电", visible)
            self.assertIn("支付", visible)
            self.assertNotIn("大额", visible)
        self.assertNotIn("12.5 元", str(self.frames))
        self.assertNotIn("冒充客服", str(self.frames))

    async def test_unusable_amount_and_false_app_flag_are_not_payment_evidence(self):
        for amount in (0, -1, None, True, float("nan"), "未知"):
            with self.subTest(amount=amount):
                response = await self.risk(
                    call_risk="陌生来电", amount=amount, opened_bank_app=False, large_payment=True,
                )
                self.assertIn("来电", response.active_alert.title)
                self.assertNotIn("支付", str([response, self.cards[-1]]))

    async def test_other_signals_do_not_invent_calls_or_echo_private_messages(self):
        self.hub.memory.update_consent("elder_001", child_share_summary_only=False)
        for payload in ({"raw_sms_hint": "短信原文不应外传"}, {"amount": 35}, {"opened_bank_app": True}):
            with self.subTest(payload=payload):
                response = await self.risk(**payload)
                visible = str([response, self.frames[-1], self.cards[-1]])
                self.assertNotIn("来电", visible)
                self.assertNotIn("短信原文", visible)
                self.assertNotIn("大额", visible)
                if "amount" in payload:
                    self.assertIn("35 元", response.active_alert.timeline[0].text)
                else:
                    self.assertNotIn("金额", visible)
