---
name: confirm-then-escalate-skill
description: >-
  Domain-agnostic, human-respecting "confirm with the subject first, then deterministically escalate
  by tiers" workflow skill built on openJiuwen Workflow + Checkpointer. Use whenever an AI Agent
  detects a non-critical anomaly (elderly home check-in, lone-worker safety, chronic-care reminder,
  or on-call ops alert) and must avoid false-alarm fatigue by gently checking in with the primary
  subject before notifying emergency contacts or escalating to backup teams.
version: 1.0.0
license: Apache-2.0
compatibility: Python >= 3.11, openjiuwen >= 0.1.21
tags:
  - workflow
  - escalation
  - human-in-the-loop
  - safety
  - openjiuwen
---

# Confirm-Then-Escalate Skill (`confirm-then-escalate-skill`)

## Overview

Traditional alert systems immediately blast notifications to family members, supervisors, or on-call
groups on every minor anomaly—causing severe **alert fatigue** and undermining user dignity.

`confirm-then-escalate-skill` packages a reusable, deterministic **openJiuwen `Workflow`** pattern:

1. **Assess Anomaly Context**: Evaluate structured trigger context and optional normal-activity signals.
2. **Confirm First (Tier 1)**: Gently check in with the primary subject first.
   - If the subject replies safely (e.g., *"I'm fine, just woke up late"*), **close the alert immediately** without disturbing downstream contacts, and emit a `baseline_feedback` record to reduce future false positives.
   - If the subject's reply contains **distress keywords** (e.g., *"help"*, *"fell"*, *"chest pain"*), **immediately jump to the highest emergency tier** without waiting for intermediate timeouts.
3. **Deterministic Tiered Escalation (Tier 2 → Tier N)**: If no response arrives within each tier's timeout window, escalate step-by-step through user-configured channels/recipients (e.g., `voice_terminal → phone_call → primary_contact → backup_responder`) with full audit trail and checkpoint-friendly state outputs.

---

## Standard Operating Procedure (SOP) for Agents

When an openJiuwen Agent invokes this skill:

1. **Prepare Structured Input**: Build an `EscalationRequest` JSON containing:
   - `subject_name`: Name or identifier of the person/operator being checked on.
   - `anomaly_summary`: Concise explanation of why the check-in was triggered.
   - `has_normal_activity`: Boolean shortcut—if `true`, skip intrusive check-in and resolve immediately.
   - `tiers`: Ordered list of escalation tiers (`tier_level`, `channel`, `recipient`, `timeout_minutes`).
   - `subject_reply`: Optional reply captured from Tier 1 check-in.
   - `tier_responses`: Optional map of `{tier_level: bool}` indicating whether a downstream tier acknowledged.
2. **Execute the openJiuwen Workflow**: Run `scripts/escalation_engine.py` (`run_confirm_then_escalate(...)`).
3. **Inspect Returned Decision**:
   - `status == "NO_ANOMALY"` or `"RESOLVED_BY_SUBJECT"` → Do **not** alert downstream contacts; persist `baseline_feedback` to Agent long-term memory.
   - `status == "DISTRESS_IMMEDIATE_ESCALATION"` → Immediately trigger top-tier emergency dispatch and broadcast urgent instructions.
   - `status == "RESOLVED_AT_TIER"` or `"ESCALATED_TO_FINAL_TIER"` → Deliver the rendered timeline and notification actions to the reached tier(s).

---

## Boundaries & Constraints

- **Not for Immediate Life-Safety Hazards**: Gas leaks, carbon monoxide alarms, smoke/fire alarms, or explicit SOS buttons MUST bypass confirmation loops and execute sub-second emergency alerts directly (see companion asset `home-assistant-iot-connector`).
- **Privacy & Consent First**: Downstream notifications should share only concise event summaries and timelines—never raw audio/video recordings without explicit opt-in.
- **No Unverified Medical or Legal Advice**: Confirmation prompts should remain calm, neutral, and empathetic.

---

## Quick Verification

```bash
python scripts/demo_cli.py
python tests/test_escalation_skill.py
```

For full JSON input/output specifications and integration code snippets, see `references/schema.md`.
