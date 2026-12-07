# Input / Output Schema & Integration Reference

## 1. Input Schema (`EscalationRequest`)

| Field | Type | Required | Description |
|---|---|---|---|
| `subject_name` | `string` | Yes | Name or ID of the primary person being checked on |
| `anomaly_summary` | `string` | Yes | Human-readable reason the check-in was triggered |
| `tiers` | `list[EscalationTier]` | Yes | Ordered escalation steps (`tier_level`, `channel`, `recipient`, `timeout_minutes`, optional `prompt_template`) |
| `has_normal_activity` | `bool` | No (`false`) | If `true`, short-circuits silently as `NO_ANOMALY` |
| `subject_reply` | `string` | No (`""`) | Text reply collected from the subject at Tier 1 |
| `tier_acks` | `dict[str, bool]` | No (`{}`) | Map of downstream tier acknowledgements, e.g. `{"2": false, "3": true}` |
| `safe_keywords` | `list[str]` | No | Override keywords confirming safe status |
| `distress_keywords` | `list[str]` | No | Override keywords triggering immediate top-tier jump |

## 2. Output Schema

```json
{
  "status": "NO_ANOMALY | RESOLVED_BY_SUBJECT | DISTRESS_IMMEDIATE_ESCALATION | RESOLVED_AT_TIER | ESCALATED_TO_FINAL_TIER",
  "final_tier": 3,
  "notified_tiers": [1, 2, 3],
  "audit_trail": [
    "[Tier 1 · voice_terminal → Grandma Li] ...",
    "[Timeout 5m] No reply from primary subject."
  ],
  "baseline_feedback": "Handled by Family Contact at Tier 3.",
  "primary_prompt": "..."
}
```

## 3. Integrating Inside Any openJiuwen Project

```python
from scripts.escalation_engine import EscalationRequest, EscalationTier, run_confirm_then_escalate

result = await run_confirm_then_escalate(
    EscalationRequest(
        subject_name="Operator A",
        anomaly_summary="Missed scheduled check-in",
        tiers=[
            EscalationTier(1, "voice_prompt", "Operator A", 3),
            EscalationTier(2, "sms_call", "Shift Lead", 5),
            EscalationTier(3, "dispatch", "Safety Officer", 0),
        ],
    ),
    session_id="shift-check-42",
)
```
