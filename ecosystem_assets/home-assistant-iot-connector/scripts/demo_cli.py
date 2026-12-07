"""Runnable CLI demonstration of home-assistant-iot-connector 3-tier routing & self-check."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from iot_connector import IoTEventRouter, StandardIoTEvent


def main() -> None:
    router = IoTEventRouter(freeze_window=3)

    sample_stream = [
        StandardIoTEvent("home_01", "plug_kettle", "ha.smart_plug", "power", {"power_w": 1520.0}, is_real_hardware=True),
        StandardIoTEvent("home_01", "door_front", "ha.door_sensor", "door_open", {"is_open": True}, is_real_hardware=True),
        StandardIoTEvent("home_01", "radar_room", "ha.mmwave", "presence", {"occupied": True, "energy": 64}, is_real_hardware=True),
        # Frozen sensor test: 3 identical readings -> device_fault ("online != working")
        StandardIoTEvent("home_01", "radar_room", "ha.mmwave", "presence", {"occupied": True, "energy": 42}, is_real_hardware=True),
        StandardIoTEvent("home_01", "radar_room", "ha.mmwave", "presence", {"occupied": True, "energy": 42}, is_real_hardware=True),
        StandardIoTEvent("home_01", "radar_room", "ha.mmwave", "presence", {"occupied": True, "energy": 42}, is_real_hardware=True),
        # Tier-0 life-safety bypass
        StandardIoTEvent("home_01", "btn_emergency", "esp32.gpio", "co_alarm", {"room": "Kitchen"}, is_real_hardware=True),
        # Tier-2 multi-signal anomaly -> delegate to openJiuwen Agent
        StandardIoTEvent("home_01", "hub_scheduler", "scheduler", "baseline_silence_anomaly", {"minutes_overdue": 20}),
    ]

    for idx, evt in enumerate(sample_stream, start=1):
        verdict = router.route(evt)
        print(
            f"[{idx}] {evt.event_type:24s} -> route={verdict.route:28s} | llm={str(verdict.should_call_llm):5s} | "
            f"{verdict.latency_ms:.3f}ms | {verdict.summary}"
        )

    print("\n=== Routing & Token-Savings Metrics ===")
    print(json.dumps(router.get_metrics(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
