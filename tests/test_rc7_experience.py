"""Check the wording, consent boundary and demo setup without network calls."""
import tempfile
import unittest
from pathlib import Path
from secrets import token_hex
from unittest.mock import patch

from fastapi.testclient import TestClient

from baijiaan.agents.guardian_agents import AgentCallResult, BaiJiaAnAgentBrain
from baijiaan.api.app import create_app
from baijiaan.config import Settings


class Experience(unittest.TestCase):
    def setUp(self):
        path = self.enterContext(tempfile.TemporaryDirectory())
        settings = Settings(db_path=Path(path) / "experience.sqlite3", mode="sim", llm_api_key="",
                            feishu_webhook_url="", api_token="", competition_operator=token_hex(24),
                            competition_webhook="https://open.feishu.cn/open-apis/bot/v2/hook/" + token_hex(16))
        self.client = self.enterContext(TestClient(create_app(settings), base_url="https://testserver"))
        self.headers = {"X-BaiJiaAn-Demo": token_hex(16)}
        http = self.enterContext(patch("baijiaan.adapters.feishu.httpx.AsyncClient"))
        self.addCleanup(http.assert_not_called)

    def request(self, endpoint, method="POST", **body):
        response = self.client.request(method, "/api/v1/" + endpoint, headers=self.headers, json=body or None)
        return response.raise_for_status().json()

    def start(self):
        a = self.request("demo/interactive/start")["active_alert"]
        self.assertLessEqual(len(a["voice_prompt"]), 24)
        self.assertNotIn("烧水", a["voice_prompt"])
        self.path = "alerts/" + a["alert_id"] + "/elder-reply"

    def test_operator_can_identify_destination_before_grant(self):
        room = self.request("demo/session")
        self.assertTrue(room["silent"])
        self.assertFalse(room["competition"]["enabled"])
        self.assertEqual(room["competition"]["group_label"], "比赛测试群")
        self.assertEqual(self.client.post("/api/v1/demo/competition/activate", headers=self.headers).status_code, 403)

    def test_safe_button_does_not_make_up_habits(self):
        self.start()
        fake = AgentCallResult(text="", model="mock", latency_ms=1, used_real_llm=False)
        with patch.object(BaiJiaAnAgentBrain, "classify_elder_reply", return_value=(
            {"is_safe": True, "baseline_note": "起晚了", "health_note": "有点咳嗽"}, fake
        )):
            result = self.request(self.path, reply_text="我没事")
        self.assertTrue(result["is_safe"])
        self.assertEqual(result["saved_memories"], [])

    def test_explicit_routine_feedback_is_local_and_deletable(self):
        self.start()
        self.assertFalse(self.request(self.path, reply_text="我在呢")["is_safe"])
        r = self.request(self.path, reply_text="我今天起晚了，好着呢")
        self.assertEqual(r["saved_memories"], ["本人说今天起得晚。"])
        items = self.request("memory/elder_001", "GET")
        item, = [i for i in items if i["category"] == "feedback"]
        self.request("memory/elder_001/" + item["mem_id"], "DELETE")
        self.assertNotIn(item, self.request("memory/elder_001", "GET"))
        self.assertEqual(self.request("demo/session")["snapshot"]["elder"]["baseline_kettle_time"], "06:50")

    def test_disabled_conversation_does_not_use_model_or_store_notes(self):
        self.request("consent/elder_001", "PATCH", ai_greeting=False)
        with patch.object(BaiJiaAnAgentBrain, "_invoke_agent", side_effect=AssertionError):
            self.start()
            result = self.request(self.path, reply_text="我今天起晚了，好着呢")
        self.assertTrue(result["is_safe"])
        self.assertEqual(result["saved_memories"], [])
