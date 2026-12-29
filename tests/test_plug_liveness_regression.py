"""Regression tests for Smart Plug Liveness (offline != 0W standby) & low-wattage (>=5W) activity detection.

Prevents regressions of two real hardware-integration findings:
1. Unplugged / unavailable Xiaomi Smart Plug must be marked offline + self_check_ok=False (device_fault),
   NOT falsely displayed as "0.0W（待机）" or falsely escalating an elder emergency.
2. Low-wattage appliances (e.g., 12W desk lamp or 18W phone charger, >= 5W) must count as active
   activity and auto-resolve a pending morning anomaly alert with 0 LLM tokens.

Usage:
    uv run python tests/test_plug_liveness_regression.py
"""
from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from baijiaan.agents.guardian_agents import BaiJiaAnAgentBrain
from baijiaan.hub.event_hub import BaiJiaAnEventHub
from baijiaan.memory.store import BaiJiaAnMemoryStore
from baijiaan.schemas.events import StandardEvent
from baijiaan.schemas.models import ActiveAlert


def _make_hub(tmp_dir: Path) -> BaiJiaAnEventHub:
    store = BaiJiaAnMemoryStore(tmp_dir / "test_reg.sqlite3")
    brain = BaiJiaAnAgentBrain()
    return BaiJiaAnEventHub(memory_store=store, agent_brain=brain)


async def test_offline_plug_flagged_as_device_fault_and_recovers() -> None:
    with tempfile.TemporaryDirectory() as td:
        hub = _make_hub(Path(td))

        # 1. Unplugged / unavailable socket reports online=False, state="offline"
        res_off = await hub.ingest_event(
            StandardEvent(
                user_id="elder_001",
                source="ha.smart_plug",
                type="power",
                payload={"power_w": 0.0, "state": "offline", "online": False, "is_real_hardware": True},
            )
        )
        assert res_off.route == "rule_fast_path", f"Expected rule_fast_path, got {res_off.route}"
        snap = hub.get_snapshot("elder_001")
        plug = next(d for d in snap.devices if d.device_id == "kettle_plug_01")
        assert plug.online is False, "Offline plug must have online=False"
        assert plug.self_check_ok is False, "Offline plug must fail self_check (device_fault)"
        assert "离线" in plug.last_value, f"Unexpected last_value: {plug.last_value}"
        assert "device_fault" in plug.self_check_note
        assert snap.active_alert is None, "Offline plug must NOT trigger false elder alert"

        # 2. Plug reconnects at 0W standby -> fault clears cleanly
        res_back = await hub.ingest_event(
            StandardEvent(
                user_id="elder_001",
                source="ha.smart_plug",
                type="power",
                payload={"power_w": 0.0, "state": "off", "online": True, "is_real_hardware": True},
            )
        )
        assert res_back.route == "rule_fast_path"
        snap2 = hub.get_snapshot("elder_001")
        plug2 = next(d for d in snap2.devices if d.device_id == "kettle_plug_01")
        assert plug2.online is True
        assert plug2.self_check_ok is True
        assert "待机" in plug2.last_value


async def test_low_wattage_desk_lamp_auto_resolves_morning_alert() -> None:
    with tempfile.TemporaryDirectory() as td:
        hub = _make_hub(Path(td))
        # Seed a pending morning anomaly alert
        hub._alerts["elder_001"] = ActiveAlert(
            user_id="elder_001",
            category="morning_anomaly",
            level=3,
            title="妈妈今早还未检测到晨间活动",
            status="WAITING_CHILD_CONFIRM",
            voice_prompt="王奶奶，今早还没烧水呀？",
            resolved=False,
        )

        # 15W desk lamp turns on -> must recognize low-power activity and auto-clear morning alert
        res = await hub.ingest_event(
            StandardEvent(
                user_id="elder_001",
                source="ha.smart_plug",
                type="power",
                payload={"power_w": 15.0, "state": "on", "online": True, "is_real_hardware": True},
            )
        )
        assert res.route == "rule_fast_path"
        snap = hub.get_snapshot("elder_001")
        plug = next(d for d in snap.devices if d.device_id == "kettle_plug_01")
        assert "低功率通电中" in plug.last_value, f"Expected 低功率通电中, got {plug.last_value}"
        assert snap.active_alert is not None and snap.active_alert.resolved is True
        assert snap.active_alert.status == "AUTO_RESOLVED_BY_ACTIVITY"
        assert hub.metrics["openjiuwen_agent"] == 0, "Auto-clear on real power must cost 0 LLM calls"


async def test_high_power_does_not_identify_the_appliance() -> None:
    with tempfile.TemporaryDirectory() as td:
        hub = _make_hub(Path(td))
        await hub.ingest_event(
            StandardEvent(
                user_id="elder_001",
                source="ha.smart_plug",
                type="power",
                payload={"power_w": 1480.0, "state": "on", "online": True, "is_real_hardware": True},
            )
        )
        snap = hub.get_snapshot("elder_001")
        plug = next(d for d in snap.devices if d.device_id == "kettle_plug_01")
        assert plug.name == "智能插座"
        assert plug.last_value == "1480.0W（通电中）"
        assert "烧水" not in snap.agent_traces[0].detail


async def main() -> None:
    await test_offline_plug_flagged_as_device_fault_and_recovers()
    await test_low_wattage_desk_lamp_auto_resolves_morning_alert()
    await test_high_power_does_not_identify_the_appliance()
    print("ALL 3 SMART PLUG LIVENESS & 5W THRESHOLD REGRESSION TESTS PASSED!")


if __name__ == "__main__":
    asyncio.run(main())
