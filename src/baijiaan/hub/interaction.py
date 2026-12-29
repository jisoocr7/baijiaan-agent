"""View state and case transitions shared by the three clients."""
from collections import defaultdict, deque
from uuid import uuid4

from baijiaan.schemas.models import Interaction, TimelineItem

VISITS = {
    "neighbor_accepted": ({"requested", "backup"}, "accepted", "协助人已接受，待到场"),
    "neighbor_arrived": ({"accepted"}, "arrived", "协助人已到场，待核实"),
    "neighbor_unavailable": ({"requested", "accepted", "backup"}, "unavailable", "协助人暂不可用"),
    "request_backup": ({"unavailable"}, "backup", "已请求备用联系人"),
}
URGENT = {"emergency", "sos"}
SAFE = {"RESOLVED_BY_ELDER", "CONFIRMED_SAFE_BY_CHILD"}


class InteractionMixin:
    def _init_interactions(self):
        self._speech = {}
        self._audit = defaultdict(lambda: deque(maxlen=80))
        self._starting = set()

    def interaction(self, uid):
        a = self._alerts.get(uid)
        if not a:
            return Interaction()
        state = "concerned"
        if a.resolved:
            state = "safe" if a.status in SAFE or a.outcome == "safe" else "idle"
        elif a.category in URGENT or a.status == "ESCALATED_AFTER_DISTRESS_REPLY":
            state = "emergency"
        elif a.category == "morning_anomaly" and a.level == 1:
            state = "listening"
        view = Interaction(interaction_state=state, alert_id=a.alert_id, alert_level=a.level,
                           awaiting_reply=not a.resolved and a.category == "morning_anomaly"
                           and state != "emergency")
        speech = self._speech.get(uid)
        if speech and speech[0] == a.alert_id:
            view.utterance_id, view.voice_tts_text = speech[1:]
        return view

    def annotate(self, uid, kind, data):
        a = self._alerts.get(uid)
        alert = data.get("alert")
        if a and alert and alert["alert_id"] == a.alert_id:
            voice = data.get("voice_tts_text")
            if voice:
                self._speech[uid] = (a.alert_id, uuid4().hex, voice)
            else:
                self._speech.pop(uid, None)
            steps = data.get("traces") or [data.get("trace")]
            for step in steps:
                if not step:
                    continue
                # Keep execution metadata only. Never export raw prompts or replies.
                entry = {k: step.get(k) for k in (
                    "ts", "stage", "route", "model", "latency_ms", "workflow_status", "tool_calls"
                )}
                route = entry["route"]
                entry.update(alert_id=a.alert_id, status=a.status, kind=kind,
                             source="workflow" if entry["workflow_status"] else
                             "internal_tool" if entry["tool_calls"] else
                             "guardrail" if route == "guardrail_blocked" else
                             "rule" if route in ("urgent_bypass_llm", "rule_fast_path") else "agent")
                if route == "urgent_bypass_llm":
                    entry["llm_tokens"] = 0
                if entry["model"] == "guardrail":
                    entry["source"] = "guardrail"
                if entry["workflow_status"]:
                    entry["status"] = entry["workflow_status"]
                if entry not in self._audit[uid]:
                    self._audit[uid].append(entry)
        view = self.interaction(uid)
        if kind == "thinking" and view.interaction_state != "emergency":
            view.interaction_state = "thinking"
            view.voice_tts_text, view.utterance_id = "", None
        if data.get("voice_tts_text") and view.interaction_state == "listening":
            view.interaction_state = "greeting"
        data["interaction"] = view.model_dump()

    def case_summary(self, uid):
        rows = self.memory.case_history(uid)
        return {"records": rows, "pending": sum(not r["resolved"] for r in rows),
                "completed": sum(r["resolved"] for r in rows if r["outcome"] != "superseded"),
                "superseded": sum(r["outcome"] == "superseded" for r in rows)}

    async def coordinate(self, uid, a, req):
        action = req.action
        if action == "report_emergency":
            from baijiaan.schemas.events import StandardEvent
            result = await self.ingest_event(StandardEvent(user_id=uid, source="family", type="sos_button"))
            return {"ok": True, "alert": result.active_alert.model_dump()}
        async with self._locks[uid]:
            if self._alerts.get(uid) is not a or a.resolved:
                return {"ok": False, "message": "提醒已变更"}
            if req.expected_version is not None and a.version!=req.expected_version:
                return {"ok":False,"message":"处置版本已更新"}
            if action in VISITS:
                allowed, visit, label = VISITS[action]
                if a.visit not in allowed:
                    return {"ok": False, "message": "协助进度不匹配"}
                a.visit = visit
            elif action == "take_over":
                a.owner, label = "family", "家属已接手"
            elif action == "callback_connected":
                label = "已接通，等待家属核实"
            elif action == "callback_no_answer":
                label = "回拨未接听，继续跟进"
            elif action == "confirm_resolution":
                if not req.outcome or (a.category in URGENT | {"scam_risk"} and req.outcome == "safe"):
                    return {"ok": False, "message": "请明确实际处置结果"}
                a.outcome = req.outcome
                a.resolved, a.deadline = True, None
                a.status, label = {
                    "safe": ("CONFIRMED_SAFE_BY_CHILD", "家属已核实平安"),
                    "professional": ("PROFESSIONAL_HANDOFF", "已由专业人员接手"),
                    "handled": ("CASE_HANDLED", "已核实处置完成"),
                }[req.outcome]
                self._cancel(uid)
            else:
                raise ValueError("Unsupported coordination action")
            a.version += 1
            a.handling = action
            if a.resolved:
                a.title = label
            a.timeline.append(TimelineItem(time=self._now_hm(), text=label))
            a.timeline = a.timeline[-80:]
            t = self._add_trace(uid, "家属协作", label, route="rule_fast_path")
            self.persist_alert(uid, a, [t])
            await self._broadcast(uid, "child_action", {"alert": a.model_dump(), "trace": t.model_dump()})
            return {"ok": True, "alert": a.model_dump()}
