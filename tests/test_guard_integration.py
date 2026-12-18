"""Isolated regression suite. No live provider, hardware, or outgoing messages."""

import asyncio
import tempfile
import sqlite3
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, patch

from baijiaan.agents.evidence import TOOLS, evidence_scope
from baijiaan.agents.guardian_agents import BaiJiaAnAgentBrain
from baijiaan.config import Settings
from baijiaan.hub.event_hub import BaiJiaAnEventHub
from baijiaan.hub.morning import CST, DISTRESS
from baijiaan.memory.store import BaiJiaAnMemoryStore
from baijiaan.schemas.events import StandardEvent
from baijiaan.schemas.models import ChildActionRequest, ElderReplyRequest

UID = "elder_001"


class GuardTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.mem = BaiJiaAnMemoryStore(Path(tmp.name) / "temp.db")
        self.now = datetime(2026, 12, 19, 7, 15, tzinfo=CST)
        self.sent = []
        self.h = self.build()

    def build(self):
        async def notify(alert, voice):
            self.sent.append((alert.level, alert.status))
            return {"sent": True}

        brain = BaiJiaAnAgentBrain(Settings(llm_api_key="", feishu_webhook_url=""))
        hub = BaiJiaAnEventHub(self.mem, brain, on_notify_child=notify)
        hub.clock = lambda: self.now.timestamp()
        self.addAsyncCleanup(hub.close)
        return hub

    async def event(self, kind, uid=UID, **payload):
        return await self.h.ingest_event(
            StandardEvent(type=kind, user_id=uid, source="fixture", ts=self.now, payload=payload)
        )

    async def start(self, uid=UID):
        await self.event("power", uid, power_w=0)
        return (await self.event("morning_check", uid)).active_alert

    async def advance(self, a, seconds):
        self.now += timedelta(seconds=seconds)
        await self.h.expire(a.user_id, a.alert_id, a.deadline)

    async def test_priority_and_protected(self):
        for i, text in enumerate(["我摔倒了，救命", "我很好，快来人", "我没事，但是胸痛", "救 命"]):
            uid = "case" + str(i)
            await self.event("power", uid, power_w=1500)
            r = await self.event("morning_check", uid, simulated_voice_reply=text)
            self.assertEqual((r.active_alert.status, r.active_alert.resolved), (DISTRESS, False))
            self.assertIn(DISTRESS, r.traces[-1].detail)
            await self.event("door_open", uid, is_open=True)
            self.assertFalse(r.active_alert.resolved)
        self.assertEqual(len(self.sent), 4)

    async def test_ambiguous_never_clears_or_delays(self):
        a = await self.start()
        deadline = a.deadline
        for text in ["不好", "还不知道", "不安全", "我没事吗？", "好像不对", "unsafe", ""]:
            r = await self.h.handle_elder_reply(a.alert_id, ElderReplyRequest(reply_text=text))
            self.assertFalse(r["is_safe"], text)
            self.assertEqual(a.deadline, deadline)
        self.assertFalse(a.resolved)
        self.assertFalse(self.sent)

    async def test_real_reply_sos_bypasses_model(self):
        a = await self.start()
        with patch.object(self.h.brain, "classify_elder_reply", side_effect=AssertionError):
            r = await self.h.handle_elder_reply(a.alert_id, ElderReplyRequest(reply_text="救命"))
        self.assertEqual(r["alert"]["category"], "sos")
        self.assertFalse(r["alert"]["resolved"])
        self.assertFalse(self.h.reset_demo_state()["ok"])
        await self.advance(a, 900)
        self.assertEqual(len(self.sent), 1)

    async def test_safe_and_stale_callbacks(self):
        a = await self.start()
        stale = a.deadline
        for key in ["bad-id"]:
            self.assertFalse(
                (await self.h.handle_elder_reply(key, ElderReplyRequest(reply_text="没事")))["ok"]
            )
            self.assertFalse(
                (await self.h.handle_child_action(key, ChildActionRequest(action="dismiss")))["ok"]
            )
        result = await self.h.handle_elder_reply(
            a.alert_id, ElderReplyRequest(reply_text="我今天起晚了，好着呢")
        )
        self.assertTrue(result["is_safe"])
        self.assertTrue(result["saved_memories"])
        self.now += timedelta(minutes=30)
        await self.h.expire(UID, a.alert_id, stale)
        self.assertFalse(self.sent)
        self.assertFalse(self.mem.pending_guards())

    async def test_clock_restart_and_idempotency(self):
        a = await self.start()
        self.assertEqual(a.status, "WAITING_ELDER_REPLY")
        self.assertEqual((await self.event("morning_check")).active_alert.alert_id, a.alert_id)
        await self.advance(a, 299)
        self.assertEqual(a.level, 1)
        await self.advance(a, 1)
        self.assertEqual(a.level, 2)
        self.assertFalse(self.sent)
        await self.h.close()
        self.h = self.build()
        self.h.restore()
        old = a
        a = self.h.get_snapshot().active_alert
        self.assertEqual(old.alert_id, a.alert_id)
        await self.advance(a, 180)
        await self.h.expire(UID, old.alert_id, old.deadline)
        self.assertEqual(self.sent, [(3, "WAITING_CHILD_CONFIRM")])
        await self.advance(a, 900)
        self.assertEqual(self.sent[-1], (4, "ESCALATED_TO_COMMUNITY"))
        self.assertIsNone(a.deadline)

    async def test_callback_stops_chain(self):
        a = await self.start()
        await self.advance(a, 300)
        await self.advance(a, 180)
        old = a.deadline
        await self.h.handle_child_action(a.alert_id, ChildActionRequest(action="callback_confirmed_safe"))
        self.assertTrue(a.resolved)
        self.assertEqual(a.status, "CONFIRMED_SAFE_BY_CHILD")
        self.now += timedelta(hours=1)
        await self.h.expire(UID, a.alert_id, old)
        self.assertEqual(len(self.sent), 1)

    async def test_activity_and_fault(self):
        for kind, payload in [("power", {"power_w": 1500}), ("door_open", {"is_open": True})]:
            await self.event(kind, kind, **payload)
            r = await self.event("morning_check", kind)
            self.assertIsNone(r.active_alert)
            self.assertIn("AUTO_RESOLVED", r.traces[-1].detail)
        for state in ["unavailable", "offline"]:
            await self.event("power", state=state)
            r = await self.event("morning_check")
            self.assertIn("device_fault", r.summary)
            self.assertIsNone(r.active_alert)
        await self.event("power", power_w=0)
        self.now += timedelta(minutes=6)
        self.assertIn("device_fault", (await self.event("morning_check")).summary)
        self.assertFalse(self.sent)

    async def test_connector_freeze(self):
        await self.event("power", power_w=0)
        for _ in range(3):
            r = await self.event("presence", energy=42)
        self.assertIn("假在线", r.summary)
        self.assertIn("device_fault", (await self.event("morning_check")).summary)
        await self.event("presence", energy=13)
        self.assertEqual((await self.event("morning_check")).active_alert.level, 1)

    async def test_adaptive_and_separate_baselines(self):
        today = self.now
        for i in range(1, 4):
            self.now = today - timedelta(days=i)
            await self.event("power", power_w=1500, is_real_hardware=True)
        self.now = today
        self.assertIsNone(await self.start())
        other = await self.start("other")
        self.assertEqual(other.level, 1)
        self.assertEqual(len(self.mem.morning_history(UID, today)), 3)
        self.assertFalse(self.mem.morning_history("other", today))

    async def test_tier_zero(self):
        self.h.workflow.invoke = AsyncMock(side_effect=AssertionError)
        for kind in ["gas_alarm", "smoke_alarm", "co_alarm", "voice_sos", "sos_button"]:
            r = await self.event(kind)
            self.assertEqual((r.route, r.active_alert.level), ("urgent_bypass_llm", 4))
        self.assertEqual(self.h.metrics["openjiuwen_agent"], 0)

    async def test_seven_presets(self):
        for scenario in self.h.list_scenarios():
            key = scenario["scenario_id"]
            r = await self.h.trigger_preset_scenario(key)
            self.assertTrue(r.get("ok"), key)
            if key.startswith("morning"):
                wf = [t for t in r["traces"] if t["model"] == "openjiuwen-workflow"]
                self.assertEqual(r["active_alert"]["status"], wf[-1]["workflow_status"])
                self.assertEqual(r["active_alert"]["resolved"], key.endswith("_ok"))
            if key == "prompt_injection_defense":
                self.assertEqual(r["route"], "guardrail_blocked")
        self.assertFalse(self.mem.pending_guards())

    async def test_tool_isolation(self):
        async def check(uid):
            with evidence_scope({name: uid for name in TOOLS}) as calls:
                await asyncio.sleep(0)
                for tool in TOOLS.values():
                    self.assertEqual(await tool.invoke({}), uid)
                self.assertEqual(calls, list(TOOLS))

        await asyncio.gather(check("a"), check("b"))
        with self.assertRaises(LookupError):
            await TOOLS["get_elder_profile"].invoke({})

    async def test_sos_during_model(self):
        original = self.h.brain.assess_morning_silence

        async def interrupt(*a):
            await self.event("voice_sos")
            return await original(*a)

        self.h.brain.assess_morning_silence = interrupt
        self.assertEqual((await self.start()).category, "sos")
        self.assertEqual(len(self.sent), 1)

    async def test_offline_during_wait(self):
        a = await self.start()
        old = a.deadline
        await self.event("power", state="unavailable")
        self.assertEqual(a.status, "device_fault")
        self.now += timedelta(minutes=30)
        await self.h.expire(UID, a.alert_id, old)
        self.assertFalse(self.sent)

    async def test_hybrid_heartbeat_once(self):
        self.h.brain.settings = Settings(mode="hybrid", llm_api_key="", feishu_webhook_url="")
        await self.event("power", power_w=0, is_real_hardware=True)
        await asyncio.gather(*self.h._jobs)
        a = self.h.get_snapshot().active_alert
        self.assertEqual(a.level, 1)
        await self.event("door_open", is_open=True)
        self.assertTrue(a.resolved)
        await self.h.close()
        self.h = self.build()
        self.h.brain.settings = Settings(mode="hybrid", llm_api_key="", feishu_webhook_url="")
        await self.event("power", power_w=0, is_real_hardware=True)
        self.assertFalse(self.h._jobs)

    async def test_hybrid_signal_loss_before_family(self):
        self.h.brain.settings = Settings(mode="hybrid", llm_api_key="", feishu_webhook_url="")
        a = await self.start()
        await self.advance(a, 300)
        await self.advance(a, 180)
        self.assertEqual(a.status, "device_fault")
        self.assertFalse(self.sent)

    async def test_sos_storage_failure(self):
        with patch.object(self.mem, "save_guard", side_effect=sqlite3.OperationalError):
            r = await self.event("sos_button")
        self.assertTrue(r.feishu_notified)
        self.assertEqual(r.active_alert.level, 4)
        self.assertEqual(r.traces[-1].stage, "存储异常")

    async def test_real_timer(self):
        a = await self.start()
        a.deadline = self.h.clock() + 0.01
        self.h._schedule(a)
        self.now += timedelta(seconds=1)
        for _ in range(100):
            await asyncio.sleep(0.02)
            if a.level == 2:
                break
        self.assertEqual(a.level, 2)
        self.assertFalse(self.sent)

    async def test_timeout(self):
        self.h.brain.settings = Settings(llm_api_key="local-test-only", feishu_webhook_url="")
        fake = AsyncMock()
        fake.invoke.side_effect = asyncio.TimeoutError
        with patch.object(self.h.brain, "_get_agent", return_value=fake):
            a = await self.start()
            self.assertEqual(a.level, 1)
            self.assertTrue(a.voice_prompt)
            self.assertTrue(any("fallback" in (t.model or "") for t in self.h.get_snapshot().agent_traces))


if __name__ == "__main__":
    unittest.main(verbosity=2)
