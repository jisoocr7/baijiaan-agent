"""Test real stage actions in isolated browser sessions, with no devices."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from baijiaan.api.app import create_app
from baijiaan.config import Settings


class StageRelease(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        with patch.dict("os.environ", BAIJIAAN_FRONTEND_DIR="frontend/stage"):
            self.client = TestClient(create_app(Settings(
                mode="sim", db_path=Path(tmp.name)/"stage.db", per_min_rate_limit=500,
                feishu_webhook_url="", competition_webhook="",
            )))
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        self.assertEqual(self.client.get("/demo/").status_code, 200)
        self.state = self.client.get("/link/state").json()

    def step(self, action, who="elder", person="", reply="", code=200):
        response = self.client.post("/link/step", headers={"Origin": "http://testserver"},
            json=dict(id=action, who=who, rev=self.state["rev"], run=self.state["run"],
                      person=person, reply=reply))
        self.assertEqual(response.status_code, code, (action, response.text[:140]))
        if code == 200:
            self.state = response.json()

    def test_stage_views_and_isolation(self):
        for page in ("stage.html", "tv.html", "judge.html", "rc8.html"):
            response = self.client.get("/demo/" + page)
            self.assertEqual(response.status_code, 200)
            self.assertIn("frame-ancestors 'self'", response.headers["Content-Security-Policy"])
        self.assertFalse(self.state["hardware"])
        self.step("help")
        self.assertEqual(self.state["level"], 4)
        first = self.client.cookies.get("bja_stage")
        self.client.cookies.clear()
        self.assertEqual(self.client.get("/link/state").status_code, 409)
        self.client.get("/demo/")
        second = self.client.get("/link/state").json()
        self.assertNotEqual(second["run"], self.state["run"])
        self.assertFalse(second["case"])
        self.step("scene-daily", code=409)
        self.client.cookies.clear()
        self.client.cookies.set("bja_stage", first)
        self.assertEqual(self.client.get("/link/state").json()["case"], self.state["case"])
        self.assertEqual(self.client.get("/link/state", headers={"Origin":"https://outside.invalid"}).status_code,403)

    def test_reassurance(self):
        self.step("new","home")
        self.assertTrue(self.state["case"])
        self.step("reply",reply="我没事")
        self.assertTrue(self.state["resolved"])

    def test_help_and_visit(self):
        self.step("help")
        self.step("take","child")
        self.step("invite","child","li",code=409)
        self.step("scene-daily","home")
        self.step("scene-morning","home")
        self.step("take","child")
        self.step("miss","child")
        self.step("invite","child","li")
        self.step("accept","neighbor","li")
        self.step("arrive","neighbor","li")
        self.step("well","neighbor","li")
        self.assertFalse(self.state["resolved"])
        self.step("call","child")
        self.step("safe","child")
        self.assertTrue(self.state["resolved"])

    def test_stage_assets(self):
        import re
        root = Path(__file__).resolve().parents[1] / "frontend" / "stage"
        for page in root.glob("*.html"):
            for url in re.findall(r'(?:src|href)="([^"#?]+)', page.read_text("utf8")):
                self.assertEqual(self.client.get("/demo/" + url).status_code, 200, url)
        self.assertNotIn("'/assets/", (root / "pack13.js").read_text("utf8"))
        for clip in (root / "assets").glob("*.ogg"):
            self.assertEqual(self.client.get("/demo/assets/"+clip.name).status_code, 200)

    def test_alarms(self):
        for source in ("co","gas","smoke"):
            self.step("scene-"+source,"home")
            self.assertEqual(self.state["level"],4)
            self.step("scene-daily","home")
