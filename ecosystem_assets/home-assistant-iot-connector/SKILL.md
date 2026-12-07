---
name: home-assistant-iot-connector
description: >-
  Production-grade IoT event connector bridging Home Assistant and ESP32/MQTT edge sensors into
  openJiuwen Agents. Implements three essential physical-world safeguards: (1) Tier-0 deterministic
  LLM bypass for life-safety alarms (CO/gas/smoke/water/SOS), (2) Tier-1 zero-token rule fast-path
  filtering for routine sensor traffic with live token-savings metrics, and (3) frozen-sensor
  self-check detecting "online != working" hardware stalls without triggering false user alarms.
version: 1.0.0
license: Apache-2.0
compatibility: Python >= 3.11, httpx >= 0.27, openjiuwen >= 0.1.21
tags:
  - connector
  - iot
  - home-assistant
  - esp32
  - edge-ai
  - openjiuwen
---

# Home Assistant IoT Connector (`home-assistant-iot-connector`)

## Overview

Connecting physical-world IoT sensors (smart plugs, door contacts, mmWave presence radars,
gas/smoke detectors, ESP32 nodes) directly to an LLM Agent creates three well-known failure modes:

1. **Token Explosion**: Streaming routine 5-second power/presence heartbeats into an LLM wastes 70–95% of tokens on normal states.
2. **Dangerous Latency on Emergencies**: Routing carbon monoxide, gas, fire, or SOS triggers through an LLM introduces multi-second latency and non-deterministic hallucination risk.
3. **Silent Sensor Stalls ("Online ≠ Working")**: A radar or environmental sensor can remain Wi-Fi connected while reporting a frozen reading forever, silently breaking anomaly detection.

`home-assistant-iot-connector` solves all three in a lightweight, domain-agnostic connector layer
that sits directly in front of any `openJiuwen` Agent or `Workflow`.

---

## Standard Operating Procedure (SOP) for Agents

1. **Ingest Normalized IoT Events**: Convert Home Assistant entity states (`HomeAssistantBridge`) or direct ESP32 HTTP payloads into `StandardIoTEvent` JSON.
2. **Route Through Three Deterministic Tiers (`IoTEventRouter.route(...)`)**:
   - **Tier 0 (`urgent_bypass_llm`)**: Life-safety types (`co_alarm`, `gas_alarm`, `smoke_alarm`, `water_leak`, `sos_button`) immediately return an emergency dispatch instruction in `< 5 ms` with **0 LLM tokens**.
   - **Tier 1 (`rule_fast_path` / `device_fault`)**: Routine signals (`power`, `door_open`, `presence`, `environment`) are validated against `FrozenSensorSelfCheck` and normal bounds with **0 LLM tokens**. If a sensor freezes for `N` consecutive readings, emit a separate `device_fault` maintenance alert instead of alarming on the resident/facility.
   - **Tier 2 (`delegate_to_openjiuwen_agent`)**: Only genuinely ambiguous, multi-signal, or out-of-policy anomalies are forwarded to your `openJiuwen` `ReActAgent` or `Workflow` for reasoning and empathetic/contextual action.
3. **Report Real Token Savings**: Query `router.get_metrics()` to expose `llm_saved_pct`, `urgent_bypass_llm`, `device_faults`, and `delegated_to_agent` in dashboards or evaluation reports.

---

## Boundaries & Constraints

- **Never Copy Upstream Home Assistant Core**: This connector communicates solely via Home Assistant's documented REST API (`/api/states/{entity_id}`) or standard HTTP JSON webhooks.
- **No Raw Credentials in Repos**: Always pass `HA_ACCESS_TOKEN` via environment variables or runtime flags.
- **Safety Testing**: Use physical test buttons or simulated event payloads for CO/gas verification—never release real hazardous gas indoors.

---

## Quick Verification

```bash
python scripts/demo_cli.py
python tests/test_iot_connector.py
```

For full event schemas and Home Assistant / ESP32 mapping examples, see `references/event_schema.md`.
