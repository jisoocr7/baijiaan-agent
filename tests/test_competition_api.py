"""Exercise actual hub transitions with an in-process bot, never an external group."""

import json
import secrets
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from baijiaan.api.app import create_app
from baijiaan.config import Settings

API = "/api/v1/"
DEMO = API + "demo/"
ACT = DEMO + "competition/activate"
STOP = DEMO + "competition/deactivate"


def pair():
    return {"X-BaiJiaAn-Demo": secrets.token_hex(16)}


class CompetitionIntegration(unittest.TestCase):
    def setUp(self):
        path = self.enterContext(tempfile.TemporaryDirectory())
        self.packets = []
        self.code = 0
        self.room = pair()
        self.operator = {"X-BaiJiaAn-Operator": secrets.token_hex(24)}
        self.auth = self.room | self.operator
        self.cfg = Settings(
            db_path=Path(path) / "suite.db",
            llm_api_key="",
            mode="sim",
            api_token="",
            feishu_webhook_url="",
            per_min_rate_limit=200,
            competition_webhook="https://open.feishu.cn/open-apis/bot/v2/"
            + "hook/"
            + secrets.token_hex(16),
            competition_operator=self.operator["X-BaiJiaAn-Operator"],
        )

        def receiver(request):
            self.packets.append(request.content.decode())
            return httpx.Response(200, json={"code": self.code})

        self.transport = httpx.MockTransport(receiver)
        self.app = create_app(self.cfg, competition_transport=self.transport)
        self.client = self.enterContext(
            TestClient(self.app, base_url="https://testserver")
        )
        self.plain = TestClient(self.app)
        family = self.enterContext(patch("baijiaan.adapters.feishu.httpx.AsyncClient"))
        self.addCleanup(family.assert_not_called)

    def activate(self):
        status = self.client.post(ACT, headers=self.auth).raise_for_status().json()
        self.assertFalse(status["silent"])
        self.assertTrue(status["competition"]["enabled"])
        return status["competition"]["expires_at"]

    def post(self, path, **body):
        return (
            self.client.post(API + path, headers=self.room, json=body)
            .raise_for_status()
            .json()
        )

    def receipt(self, aid=None):
        params = {"alert_id": aid} if aid else {}
        return (
            self.client.get(DEMO + "notifications", params=params, headers=self.room)
            .raise_for_status()
            .json()["notification"]
        )

    def test_operator_and_transport_required(self):
        self.assertEqual(self.client.post(ACT, headers=self.operator).status_code, 401)
        self.assertEqual(self.client.post(ACT, headers=self.room).status_code, 403)
        self.assertEqual(
            self.client.post(ACT, headers=self.auth, json={"url": "other"}).status_code,
            400,
        )
        old = pair()
        self.assertTrue(self.plain.post(DEMO + "session", headers=old).json()["silent"])
        self.assertEqual(
            self.client.post(ACT, headers=old | self.operator).status_code, 409
        )
        self.assertEqual(
            self.plain.post(
                ACT,
                headers=pair()
                | self.operator
                | {"host": "localhost", "x-forwarded-proto": "https"},
            ).status_code,
            403,
        )
        self.assertEqual(self.activate(), self.activate())
        self.assertEqual(
            self.client.post(ACT, headers=pair() | self.operator).status_code, 409
        )
        self.assertEqual(
            self.plain.post(DEMO + "session", headers=self.room).status_code, 403
        )
        self.assertEqual(self.client.post(STOP, headers=self.room).status_code, 403)
        self.assertTrue(self.client.post(STOP, headers=self.auth).json()["silent"])
        self.assertFalse(self.packets)

    def test_disabled_or_shared_robot_rejected(self):
        for change in (
            {"competition_operator": ""},
            {"competition_webhook": ""},
            {"competition_webhook": "https://example.invalid/"},
            {"feishu_webhook_url": self.cfg.competition_webhook + "?test=1"},
        ):
            with self.subTest(option=list(change)):
                app = create_app(
                    replace(self.cfg, **change), competition_transport=self.transport
                )
                with TestClient(app, base_url="https://testserver") as c:
                    self.assertEqual(c.post(ACT, headers=self.auth).status_code, 503)
        self.assertFalse(self.packets)

    def test_public_stays_quiet_and_active_session_is_isolated(self):
        self.activate()
        quiet = pair()
        r = self.client.post(
            API + "events?silent=false",
            headers=quiet,
            json={"source": "esp32", "type": "sos_button"},
        )
        self.assertFalse(r.raise_for_status().json()["feishu_notified"])
        aid = r.json()["active_alert"]["alert_id"]
        receipt = self.client.get(DEMO + "notifications", headers=quiet).json()[
            "notification"
        ]
        self.assertEqual(
            (receipt["status"], receipt["reason"]), ("suppressed", "silent")
        )
        self.assertIsNone(self.receipt(aid))
        self.assertFalse(self.packets)
        self.client.post(STOP, headers=self.auth).raise_for_status()
        self.assertEqual(
            self.client.post(ACT, headers=quiet | self.operator).status_code, 409
        )

    def test_hardware_sos_takeover_and_resolution(self):
        self.activate()
        self.post(
            "events", source="ha.smart_plug", type="power", payload={"power_w": 620}
        )
        self.assertIsNone(self.receipt())
        with self.client.websocket_connect(
            "wss://testserver/ws/events/elder_001", headers=self.room
        ) as ws:
            self.assertFalse(ws.receive_json()["silent"])
            r = self.post("events", source="esp32", type="sos_button")
            self.assertTrue(r["feishu_notified"])
            aid = r["active_alert"]["alert_id"]
            self.assertEqual(ws.receive_json()["kind"], "emergency_alert")
            self.assertEqual(ws.receive_json()["notification"]["status"], "pending")
            self.assertEqual(ws.receive_json()["notification"], self.receipt(aid))
        self.assertTrue(self.receipt()["sent_at"])
        path = f"alerts/{aid}/child-action"
        self.assertTrue(self.post(path, action="take_over", note="private-note")["ok"])
        self.assertEqual(self.receipt(aid)["kind"], "take_over")
        self.post(path, action="confirm_resolution", outcome="professional")
        self.assertEqual(self.receipt(aid)["kind"], "resolution")
        self.assertEqual(len(self.packets), 3)
        self.assertNotIn("private-note", "".join(self.packets))
        self.assertTrue(self.post("demo/reset")["ok"])
        self.assertIsNone(self.receipt())
        self.assertFalse(self.post("demo/session")["silent"])

    def test_suspicious_call_without_payment(self):
        self.activate()
        catalog = self.client.get(API + "scenarios").raise_for_status().json()["scenarios"]
        self.assertIn("scam_call_warning", [item["scenario_id"] for item in catalog])
        result = self.post("scenarios/scam_call_warning/trigger")
        alert = result["active_alert"]
        self.assertEqual((alert["category"], alert["status"], alert["level"]),
                         ("scam_risk", "CALL_RISK_ADVISORY", 3))
        self.assertFalse(alert["resolved"])
        self.assertIn("挂断", result["voice_tts_text"])
        self.assertEqual(len(self.packets), 1)
        card = json.loads(self.packets[0])["card"]
        self.assertIn("可疑来电", card["header"]["title"]["content"])
        shared = json.dumps([card, alert], ensure_ascii=False)
        for fake in ["大额", "商户", "支付", "银行", "8800", "9800", "直播间"]:
            self.assertNotIn(fake, shared)
        self.assertEqual(self.receipt()["kind"], "alert")

    def test_seven_presets(self):
        self.activate()
        expected = {
            "morning_anomaly_no_reply": "alert",
            "morning_anomaly_elder_ok": None,
            "co_emergency_bypass": "emergency",
            "scam_transfer_warning": "alert",
            "prompt_injection_defense": "alert",
            "mmwave_self_check_fault": None,
            "daily_greeting_report": None,
        }
        for scene, kind in expected.items():
            with self.subTest(scene=scene):
                self.post("demo/reset")
                before = len(self.packets)
                r = self.post(f"scenarios/{scene}/trigger")
                self.assertEqual(bool(r.get("feishu_notified")), bool(kind))
                self.assertEqual(len(self.packets) - before, int(bool(kind)))
                self.assertEqual((self.receipt() or {}).get("kind"), kind)
                if scene in ("scam_transfer_warning", "prompt_injection_defense"):
                    card = json.loads(self.packets[-1])["card"]
                    title = card["header"]["title"]["content"]
                    body = card["elements"][0]["text"]["content"]
                    self.assertIn("钱袋子守护", title)
                    if scene == "scam_transfer_warning":
                        self.assertIn("转账风险提醒", title)
                        self.assertIn("可疑来电与大额支付信号", body)
                    else:
                        self.assertIn("可疑指令已拦截", title)
                        self.assertNotIn("大额支付", body)

    def test_no_notification_for_greeting_but_distress_reports_bot_failure(self):
        self.activate()
        a = self.post("demo/interactive/start")["active_alert"]
        self.assertIsNone(self.receipt())
        self.code = 9499
        r = self.post(f"alerts/{a['alert_id']}/elder-reply", reply_text="救命")
        self.assertFalse(r["is_safe"])
        receipt = self.receipt(r["alert"]["alert_id"])
        self.assertEqual((receipt["status"], receipt["reason"]), ("failed", "rejected"))
        self.assertIsNone(receipt["sent_at"])
        self.assertNotIn("救命", self.packets[0])

    def test_automatic_expiration(self):
        with (
            patch("baijiaan.api.competition.Competition.ttl", 0.2),
            self.client.websocket_connect(
                "wss://testserver/ws/events/elder_001", headers=self.room
            ) as ws,
        ):
            self.assertTrue(ws.receive_json()["silent"])
            self.activate()
            self.assertFalse(ws.receive_json()["silent"])
            self.assertTrue(ws.receive_json()["silent"])
        self.assertFalse(
            self.post("events", source="web_sim", type="voice_sos")["feishu_notified"]
        )
        self.assertFalse(self.packets)
