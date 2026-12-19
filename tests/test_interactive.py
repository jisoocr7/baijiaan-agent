"""Synthetic households only. No credentials, microphone or external notifications."""
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from baijiaan.api.app import create_app
from baijiaan.config import Settings
from baijiaan.hub.event_hub import BaiJiaAnEventHub
from baijiaan.memory.store import BaiJiaAnMemoryStore
from baijiaan.agents.guardian_agents import BaiJiaAnAgentBrain
from baijiaan.schemas.events import StandardEvent

API = "/api/v1/"
START = API + "demo/interactive/start"
DASH = API + "dashboard/elder_001"


def headers():
    return {"X-BaiJiaAn-Demo": secrets.token_hex(16)}


class LiveDemo(unittest.TestCase):
    def setUp(self):
        path = self.enterContext(tempfile.TemporaryDirectory())
        self.h = headers()
        cfg = Settings(db_path=Path(path) / "test.db", llm_api_key="", mode="sim",
                       feishu_webhook_url="", api_token="", per_min_rate_limit=200)
        self.c = self.enterContext(TestClient(create_app(cfg)))
        self.external = self.enterContext(patch("baijiaan.adapters.feishu.httpx.AsyncClient"))
        self.addCleanup(self.external.assert_not_called)

    def post(self, path, **data):
        return self.c.post(API + path, headers=self.h, json=data).raise_for_status().json()

    def start(self):
        r = self.post("demo/interactive/start")
        self.assertFalse(r["feishu_notified"])
        self.assertEqual(r["interaction"]["interaction_state"], "greeting")
        self.assertTrue(r["interaction"]["utterance_id"])
        self.alert = r["active_alert"]["alert_id"]
        return r["active_alert"]

    def child(self, action, **kw):
        return self.post(f"alerts/{self.alert}/child-action", action=action, **kw)

    def reply(self, text):
        return self.post(f"alerts/{self.alert}/elder-reply", reply_text=text)

    def test_three_views_reset_and_isolation(self):
        self.assertEqual(self.c.post(START).status_code, 401)
        sockets = [self.enterContext(self.c.websocket_connect("/ws/events/elder_001", headers=self.h))
                   for _ in range(3)]
        for ws in sockets:
            self.assertEqual(ws.receive_json()["kind"], "snapshot")
        a = self.start()
        self.assertEqual(a["level"], 1)
        self.assertTrue(a["deadline"])
        self.assertEqual(self.c.post(START, headers=self.h).status_code, 409)
        for ws in sockets:
            self.assertEqual(ws.receive_json()["interaction"]["interaction_state"], "thinking")
            self.assertEqual(ws.receive_json()["alert"]["alert_id"], self.alert)
        self.assertIsNone(self.c.get(DASH, headers=headers()).json()["active_alert"])
        self.assertEqual(self.post("demo/session")["snapshot"]["active_alert"], a)
        self.assertEqual(self.reply("我在呢")["alert"]["deadline"], a["deadline"])
        r = self.reply("我今天起晚了，好着呢")
        self.assertTrue(r["is_safe"])
        self.assertEqual(r["interaction"]["interaction_state"], "safe")
        for ws in sockets:
            for kind in ["thinking", "elder_reply", "thinking", "elder_reply"]:
                self.assertEqual(ws.receive_json()["kind"], kind)
        self.post("demo/reset")
        for ws in sockets:
            self.assertIsNone(ws.receive_json()["data"]["active_alert"])
        self.assertFalse(self.reply("没事")["ok"])

    def test_trace_requires_same_session_and_real_call(self):
        self.start()
        path = API + "demo/trace/" + self.alert
        self.assertEqual(self.c.get(path, headers=headers()).status_code, 404)
        steps = self.c.get(path, headers=self.h).json()["steps"]
        self.assertFalse(any(s["source"] == "mcp" for s in steps))
        self.assertTrue(any(s["source"] == "workflow" for s in steps))
        msg = dict(jsonrpc="2.0", id=1, method="tools/call",
                   params={"name": "get_iot_routing_metrics", "arguments": {}})
        r = self.c.post("/mcp", headers={**self.h, "X-BaiJiaAn-Alert": self.alert}, json=msg)
        self.assertFalse(r.json()["result"]["isError"])
        steps = self.c.get(path, headers=self.h).json()["steps"]
        self.assertEqual(steps[-1]["source"], "mcp")
        self.assertFalse(any("detail" in s for s in steps))
        self.post("demo/reset")
        self.assertEqual(self.c.get(path, headers=self.h).status_code, 404)

    def test_distress_preempts_and_cannot_be_dismissed(self):
        self.start()
        r = self.reply("快来帮帮我")
        self.assertEqual(r["interaction"]["interaction_state"], "emergency")
        self.assertFalse(self.reply("我没事")["ok"])
        self.alert = r["alert"]["alert_id"]
        self.assertFalse(self.child("dismiss")["ok"])
        self.assertFalse(self.child("confirm_resolution", outcome="safe")["ok"])
        self.assertEqual(self.child("confirm_resolution", outcome="professional")["alert"]["status"],
                         "PROFESSIONAL_HANDOFF")
        self.assertEqual(self.c.get(DASH, headers=self.h).json()["interaction"]["interaction_state"], "idle")

    def test_standalone_sos_and_co(self):
        co = self.post("scenarios/co_emergency_bypass/trigger")
        self.assertEqual(co["route"], "urgent_bypass_llm")
        devices = self.c.get(DASH, headers=self.h).json()["devices"]
        self.assertTrue(any(d["type"] == "co_alarm" and d["source_kind"] == "simulated" for d in devices))
        self.post("demo/reset")
        r = self.post("events", source="web_sim", type="voice_sos")
        self.assertEqual(r["active_alert"]["level"], 4)
        self.assertFalse(r["feishu_notified"])

    def test_case_transitions_and_history(self):
        self.start()
        self.assertFalse(self.child("neighbor_arrived")["ok"])
        for act in ("take_over", "callback_no_answer", "request_neighbor_visit", "neighbor_unavailable",
                    "request_backup", "neighbor_accepted", "neighbor_arrived"):
            r = self.child(act)
            self.assertTrue(r["ok"], act)
            self.assertFalse(r["alert"]["resolved"])
        self.assertFalse(self.child("neighbor_accepted")["ok"])
        self.assertTrue(self.child("confirm_resolution", outcome="safe")["alert"]["resolved"])
        history = self.c.get(API + "history/elder_001", headers=self.h).json()
        self.assertEqual(history["completed"], 1)
        self.assertEqual(history, self.c.get(API + "weekly-report/elder_001", headers=self.h).json()["cases"])
        self.assertEqual(self.c.get(API + "history/elder_001", headers=headers()).json()["records"], [])

    def test_escalation_by_family(self):
        self.start()
        r = self.child("report_emergency")
        self.assertEqual(r["alert"]["level"], 4)
        self.assertFalse(self.child("dismiss")["ok"])

    def test_plug_provenance_does_not_stick(self):
        self.start()
        for real in (True, False):
            self.post("events", source="fixture", type="power", payload={"power_w": 1520, "is_real_hardware": real})
            snap = self.c.get(DASH, headers=self.h).json()
            dev = next(d for d in snap["devices"] if d["type"] == "smart_plug")
            self.assertEqual(dev["source_kind"], "hardware" if real else "simulated")
            self.assertEqual((dev["power_w"], dev["liveness"]), (1520, "fresh"))
            self.assertFalse(snap["active_alert"]["resolved"])


    def test_offline_and_explicit_reset(self):
        self.post("events", source="fixture", type="power", payload={"power_w": 8})
        self.post("events", source="fixture", type="power", payload={"online": False})
        d = self.c.get(DASH, headers=self.h).json()["devices"][0]
        self.assertIsNone(d["power_w"])
        self.assertEqual(d["liveness"], "offline")
        self.post("events", source="fixture", type="sos_button")
        self.assertTrue(self.post("demo/reset")["ok"])
        self.assertEqual(self.c.get(API + "history/elder_001", headers=self.h).json()["records"], [])


class Timing(unittest.IsolatedAsyncioTestCase):
    async def test_deadlines_and_reset(self):
        mem = BaiJiaAnMemoryStore(None)
        self.addCleanup(mem.close)
        hub = BaiJiaAnEventHub(mem, BaiJiaAnAgentBrain(Settings(llm_api_key="", feishu_webhook_url="")))
        self.addAsyncCleanup(hub.close)
        uid = "verify_fixture"
        now = 1000000000
        hub.clock = lambda: now
        event = StandardEvent(user_id=uid, source="test", type="morning_check")
        hub._ensure_user(uid)
        dev = hub._devices[uid]["kettle_plug_01"]
        dev.liveness, dev.sample_ts = "fresh", now - 301
        self.assertEqual(hub.get_snapshot(uid).devices[0].liveness, "stale")
        for fast, delays in [(False, (300, 180, 900)), (True, (30, 15, 45))]:
            a = (await hub.morning(event, demo=True, interactive=True, accelerated=fast)).active_alert
            for level, delay in enumerate(delays, 1):
                self.assertEqual((a.level, a.deadline), (level, now + delay))
                now += delay
                await hub.expire(uid, a.alert_id, now)
            self.assertEqual((a.level, a.deadline), (4, None))
            hub.reset_demo_state(uid)
            await hub.expire(uid, a.alert_id, now)
            self.assertNotIn(uid, hub._alerts)
