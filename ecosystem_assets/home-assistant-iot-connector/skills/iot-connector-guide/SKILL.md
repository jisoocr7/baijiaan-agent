---
name: iot-connector-guide
description: Guide for invoking the Home Assistant IoT Connector (remote-mcp) tools safely across Tier-0 emergency bypass, Tier-1 routine fast-path/Liveness checks, and Tier-2 openJiuwen Agent escalation.
---

# Home Assistant IoT Connector Usage Guide

Use this remote MCP connector whenever an openJiuwen Agent receives physical-world Home Assistant or ESP32 sensor events.

## Tool Selection Rules

1. **`route_iot_event`**: Call first for every incoming IoT event (`subject_id`, `device_id`, `source`, `event_type`, `payload`).
   - If `route == "urgent_bypass_llm"`: Treat as an immediate life-safety alarm (`co_alarm`, `gas_alarm`, `smoke_alarm`, `water_leak`, `sos_button`, `voice_sos`) and dispatch emergency instructions immediately without extra deliberation.
   - If `route == "device_fault"`: Route to hardware maintenance (device offline/unavailable or frozen reading). **Never** alarm human contacts as a missing-person emergency.
   - If `route == "rule_fast_path"`: Routine activity recorded at 0 LLM tokens; no alert needed.
   - If `route == "delegate_to_openjiuwen_agent"`: Perform contextual reasoning and gentle human-in-the-loop confirmation before escalating.
2. **`check_sensor_health`**: Call to check whether a continuous numeric sensor (`energy`, `temperature_c`, `humidity_pct`) is stuck/frozen across 3 consecutive windows (`online != working`) or offline (`online=false`).
3. **`get_iot_routing_metrics`**: Call to inspect cumulative Tier-0/1/2 routing counts and real-time `llm_saved_pct`.
