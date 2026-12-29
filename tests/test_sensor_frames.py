"""In-process API tests using the ESP32-C3 wire format and synthetic rooms."""
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from baijiaan.api.app import create_app
from baijiaan.api.mcp_endpoint import RemoteIoTRouter, _IoTEvent
from baijiaan.config import Settings


def frame(seq, moving=0, still=0, occupied=False):
    return {
        "device_id": "bedroom_radar_01",
        "is_real_hardware": True,
        "occupied": occupied,
        "energy": max(moving, still),
        "moving_energy": moving,
        "static_energy": still,
        "frame_seq": seq,
    }


class SensorFrames(unittest.TestCase):
    def setUp(self):
        path = self.enterContext(tempfile.TemporaryDirectory())
        cfg = Settings(
            db_path=Path(path) / "test.db", mode="sim", llm_api_key="", api_token="",
            feishu_webhook_url="", competition_webhook="", competition_operator="", ha_access_token="",
            per_min_rate_limit=200,
        )
        self.c = self.enterContext(TestClient(create_app(cfg)))
        self.h = {"X-BaiJiaAn-Demo": secrets.token_hex(16)}
        outbound = self.enterContext(patch("baijiaan.adapters.feishu.httpx.AsyncClient"))
        self.addCleanup(outbound.assert_not_called)

    def post(self, p, kind="presence", headers=None):
        source = "ha.smart_plug" if kind == "power" else "ha.mmwave_radar"
        return self.c.post("/api/v1/events", headers=headers or self.h,
                           json={"type": kind, "source": source, "payload": p})

    def device(self, kind="mmwave_radar", headers=None):
        snap = self.c.get("/api/v1/dashboard/elder_001", headers=headers or self.h).raise_for_status().json()
        self.assertIsNone(snap["active_alert"])
        return next(d for d in snap["devices"] if d["type"] == kind)

    def test_quiet_room_and_stationary_person_with_fresh_frames(self):
        readings = [frame(i) for i in range(1, 5)]
        readings += [frame(i, m, 100, True) for i, m in enumerate([100, 74, 0, 0, 0, 0], 5)]
        readings += [frame(i) for i in range(11, 15)]
        for p in readings:
            result = self.post(p).raise_for_status().json()
            self.assertEqual(result["route"], "rule_fast_path")
            self.assertFalse(result["feishu_notified"])
            d = self.device()
            self.assertEqual((d["source_kind"], d["self_check_ok"], d["liveness"]), ("hardware", True, "fresh"))
            self.assertIn("有人" if p["occupied"] else "无人", d["last_value"])

    def test_frozen_counter_and_recovery_do_not_report_personal_emergency(self):
        for n in range(3):
            result = self.post(frame(357, n, 100, True)).raise_for_status().json()
            self.assertEqual("device_fault" in result["summary"], n == 2)
            self.assertFalse(result["feishu_notified"])
        d = self.device()
        self.assertEqual((d["liveness"], d["online"], d["self_check_ok"]), ("fault", True, False))
        self.assertNotIn("有人", d["last_value"])
        self.post(frame(358)).raise_for_status()
        self.assertEqual(self.device()["liveness"], "fresh")

    def test_disconnect_is_immediate_and_restart_clears_the_window(self):
        for _ in range(2):
            self.post(frame(1)).raise_for_status()
        offline = {"state": "unavailable", "online": False, "is_real_hardware": True}
        result = self.post(offline).raise_for_status().json()
        self.assertIn("device_fault", result["summary"])
        d = self.device()
        self.assertEqual((d["online"], d["liveness"], d["self_check_ok"]), (False, "offline", False))
        self.assertNotIn("无人", d["last_value"])
        for seq in [1, 2**32 - 1, 0, 1]:
            self.post(frame(seq)).raise_for_status()
            self.assertEqual(self.device()["liveness"], "fresh")

    def test_bad_frame_rejected_without_overwriting_last_sample(self):
        self.post(frame(1)).raise_for_status()
        before = self.device()
        for field, value in (
            ("frame_seq", True), ("frame_seq", -1), ("frame_seq", 2**32),
            ("frame_seq", 1.0), ("occupied", 1), ("moving_energy", 101),
            ("static_energy", False), ("energy", 22),
        ):
            self.assertEqual(self.post({**frame(2), field: value}).status_code, 422)
        incomplete = frame(2)
        del incomplete["static_energy"]
        self.assertEqual(self.post(incomplete).status_code, 422)
        self.assertEqual(self.device(), before)

    def test_legacy_motion_changes_and_scalar_freeze(self):
        for m in (100, 74, 0):
            old = frame(0, m, 100, True)
            old.pop("frame_seq")
            self.post(old).raise_for_status()
            self.assertEqual(self.device()["liveness"], "fresh")
        for _ in range(3):
            self.post({"energy": 42, "is_real_hardware": True}).raise_for_status()
        self.assertEqual(self.device()["liveness"], "fault")

    def test_scenario_07_does_not_replace_hardware_or_change_its_window(self):
        for _ in range(2):
            self.post(frame(12)).raise_for_status()
        before = self.device()
        path = "/api/v1/scenarios/mmwave_self_check_fault/trigger"
        result = self.c.post(path, headers=self.h).raise_for_status().json()
        self.assertIn("device_fault", result["summary"])
        self.assertEqual(self.device(), before)
        self.post(frame(12)).raise_for_status()
        self.assertEqual(self.device()["liveness"], "fault")
        self.c.post("/api/v1/demo/reset", headers=self.h).raise_for_status()
        self.c.post(path, headers=self.h).raise_for_status()
        sample = self.device()
        self.assertEqual((sample["source_kind"], sample["liveness"]), ("simulated", "fault"))
        self.post(frame(12)).raise_for_status()
        self.assertEqual(self.device()["liveness"], "fresh")

    def test_same_device_id_isolated_across_households(self):
        other = {"X-BaiJiaAn-Demo": secrets.token_hex(16)}
        for headers in [self.h, self.h, other]:
            self.post(frame(9), headers=headers).raise_for_status()
        self.assertEqual(self.device(headers=other)["liveness"], "fresh")
        self.post(frame(9)).raise_for_status()
        self.assertEqual(self.device()["liveness"], "fault")
        self.assertEqual(self.device(headers=other)["liveness"], "fresh")

    def test_shared_router_separates_subjects_and_data_origin(self):
        router = RemoteIoTRouter()
        for subject, real, healthy in [
            ("first", True, True), ("first", True, True), ("second", True, True),
            ("first", False, True), ("first", True, False),
        ]:
            evt = _IoTEvent(subject, "sensor", "fixture", "presence", {"energy": 42}, is_real_hardware=real)
            self.assertEqual(router.route(evt)["device_health_ok"], healthy)

    def test_plug_power_and_status_without_guessing_appliance(self):
        for watts in (1451, 42, 0):
            result = self.post({"power_w": watts, "is_real_hardware": True}, "power").raise_for_status().json()
            d = self.device("smart_plug")
            self.assertEqual((d["name"], d["power_w"], d["liveness"]), ("智能插座", watts, "fresh"))
            self.assertNotIn("烧水", result["summary"])
            self.assertNotIn("电水壶", result["summary"])
        self.post({"online": False, "is_real_hardware": True}, "power").raise_for_status()
        d = self.device("smart_plug")
        self.assertEqual((d["power_w"], d["liveness"]), (None, "offline"))
