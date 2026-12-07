# StandardIoTEvent Schema & Home Assistant / ESP32 Mapping

## 1. Normalized `StandardIoTEvent` JSON

```json
{
  "subject_id": "site_001",
  "device_id": "plug_kettle_01",
  "source": "ha.smart_plug",
  "event_type": "power",
  "payload": {
    "power_w": 1520.5,
    "state": "on"
  },
  "ts": "2026-12-07T06:50:00+00:00",
  "confidence": 0.98,
  "is_real_hardware": true
}
```

## 2. Three-Tier Routing Table

| Tier | Route Name | LLM Used? | Example Event Types | Purpose |
|---|---|---:|---|---|
| **Tier 0** | `urgent_bypass_llm` | **No (0 token)** | `co_alarm`, `gas_alarm`, `smoke_alarm`, `water_leak`, `sos_button` | Deterministic sub-millisecond life-safety response |
| **Tier 1A** | `device_fault` | **No (0 token)** | Frozen `energy` / `temperature_c` for `N` windows | Detect "online ≠ working" sensor stalls without false resident alerts |
| **Tier 1B** | `rule_fast_path` | **No (0 token)** | Routine `power`, `door_open`, `presence`, `temperature`, `humidity` | Update baselines & cut 60–90% unnecessary LLM spend |
| **Tier 2** | `delegate_to_openjiuwen_agent` | **Yes** | `baseline_silence_anomaly`, `scam_risk`, multi-signal patterns | Hand off nuanced reasoning & empathetic phrasing to openJiuwen `ReActAgent` / `Workflow` |

## 3. Home Assistant Entity Mapping Example

```python
entity_map = {
    "sensor.xiaomi_plug_power": ("ha.smart_plug", "power"),
    "binary_sensor.front_door_contact": ("ha.door_sensor", "door_open"),
    "sensor.ld2410c_moving_energy": ("ha.mmwave", "presence"),
}
```
