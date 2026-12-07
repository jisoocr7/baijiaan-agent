"""Automated tests for home-assistant-iot-connector."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from iot_connector import IoTEventRouter, StandardIoTEvent


def run_all() -> None:
    router = IoTEventRouter(freeze_window=3)

    # 1. Routine power -> 0-token rule fast path
    v1 = router.route(StandardIoTEvent("s1", "plug_1", "ha.smart_plug", "power", {"power_w": 1450.0}))
    assert v1.route == "rule_fast_path" and not v1.should_call_llm, v1

    # 2. Life-safety CO alarm -> bypass LLM (< 10ms)
    v2 = router.route(StandardIoTEvent("s1", "btn_1", "esp32.gpio", "co_alarm", {"room": "Bedroom"}))
    assert v2.route == "urgent_bypass_llm" and not v2.should_call_llm and v2.severity == "critical" and v2.latency_ms < 10.0, v2

    # 3. Frozen radar energy -> 1st & 2nd healthy, 3rd flags device_fault
    v3a = router.route(StandardIoTEvent("s1", "radar_1", "ha.mmwave", "presence", {"energy": 55}))
    v3b = router.route(StandardIoTEvent("s1", "radar_1", "ha.mmwave", "presence", {"energy": 55}))
    v3c = router.route(StandardIoTEvent("s1", "radar_1", "ha.mmwave", "presence", {"energy": 55}))
    assert v3a.device_health_ok and v3b.device_health_ok
    assert v3c.route == "device_fault" and not v3c.device_health_ok and not v3c.should_call_llm, v3c

    # 4. Ambiguous anomaly -> delegate to openJiuwen Agent
    v4 = router.route(StandardIoTEvent("s1", "sched_1", "hub", "multi_signal_silence", {"overdue_min": 20}))
    assert v4.route == "delegate_to_openjiuwen_agent" and v4.should_call_llm, v4

    # 5. Token savings metric accuracy: 5 of 6 events saved LLM = 83.3%
    met = router.get_metrics()
    assert met["total_events"] == 6 and met["delegate_to_openjiuwen_agent"] == 1 and met["llm_saved_pct"] == 83.3, met
    print("ALL 5 home-assistant-iot-connector TESTS PASSED! Metrics:", met)


if __name__ == "__main__":
    run_all()
