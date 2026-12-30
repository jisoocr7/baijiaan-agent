"""Business effects of openJiuwen decisions, isolated per household."""

import asyncio
import json
import sqlite3
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from statistics import median
from uuid import uuid4

from openjiuwen.core.workflow import Workflow, create_workflow_session

from baijiaan.agents.escalation_workflow import WAIT, Decision, Observation, build_morning_guard_workflow
from baijiaan.agents.evidence import TOOLS, evidence_scope
from baijiaan.agents.skill.escalation_engine import is_distress, safe_reply
from baijiaan.api.mcp_endpoint import RemoteIoTRouter, _IoTEvent
from baijiaan.schemas.models import ActiveAlert, EventResponse, TimelineItem

CST = timezone(timedelta(hours=8))
DISTRESS = "ESCALATED_AFTER_DISTRESS_REPLY"
MESSAGES = {
    WAIT[1]: "已生成本人问候，等待回应",
    WAIT[2]: "本人未回应，进入电话确认阶段（模拟）",
    WAIT[3]: "等待家属回拨确认",
    WAIT[4]: "家属未确认，进入社区协助阶段（模拟）",
    "NEIGHBOR_VISIT_REQUESTED": "家属请求邻居协助（模拟）",
    "RESOLVED_BY_ELDER": "本人确认平安",
    "AUTO_RESOLVED_BY_ACTIVITY": "检测到有效生活活动",
    "CONFIRMED_SAFE_BY_CHILD": "家属已回拨确认安全",
    "DISMISSED_BY_CHILD": "家属结束提醒",
    DISTRESS: "本人明确求助，立即升级",
    "BEFORE_BASELINE": "尚未到个人晨间检查时间",
    "device_fault": "device_fault：设备离线、读数异常或缺少新鲜数据，请检查设备",
}


class MorningGuard:
    def _init_guard(self):
        self._workflow: Workflow | None = None
        self._locks = defaultdict(asyncio.Lock)
        self._samples = defaultdict(dict)
        self._activity = {}
        self._routers = defaultdict(RemoteIoTRouter)
        self._demo_routers = defaultdict(RemoteIoTRouter)
        self._timers = {}
        self._jobs = set()
        self._checked = {}
        self.clock = time.time

    @property
    def workflow(self) -> Workflow:
        # openJiuwen 0.1.21 creates asyncio.Future objects when building the graph.
        # Bind them to the serving loop, never an implicit loop at import time.
        if self._workflow is None:
            asyncio.get_running_loop()
            self._workflow = build_morning_guard_workflow()
        return self._workflow

    def _now(self):
        return datetime.fromtimestamp(self.clock(), CST)

    def _cancel(self, uid):
        handle = self._timers.pop(uid, None)
        if handle:
            handle.cancel()

    def _spawn(self, coro):
        task = asyncio.create_task(coro)
        self._jobs.add(task)
        task.add_done_callback(self._jobs.discard)

    def on_heartbeat(self, event):
        """One check per household/day, driven by fresh physical power events only."""
        uid, now = event.user_id, self._now()
        day = now.date().isoformat()
        if (
            self.brain.settings.mode != "hybrid"
            or event.type != "power"
            or event.payload.get("is_real_hardware") is not True
            or self._checked.get(uid) == day
            or not 4 <= now.hour < 12
        ):
            return
        values, obs = self.evidence(uid, self.memory.get_profile(uid), False)
        if obs.early or obs.fault or not values["check_sensor_health"]["fresh"].get("power"):
            return
        if not self.memory.get_consent(uid).basic_guard:
            return
        self._checked[uid] = day
        if self.memory.begin_daily_check(uid, day):
            from baijiaan.schemas.events import StandardEvent

            self._spawn(
                self.ingest_event(
                    StandardEvent(user_id=uid, type="morning_check", source="hub.scheduler", ts=now)
                )
            )

    def _schedule(self, alert):
        uid = alert.user_id
        self._cancel(uid)
        if alert.deadline is not None and not alert.resolved:
            deadline = alert.deadline

            def fire():
                self._spawn(self.expire(uid, alert.alert_id, deadline))

            self._timers[uid] = asyncio.get_running_loop().call_later(
                max(0, alert.deadline - self.clock()), fire
            )

    def restore(self):
        for alert in self.memory.pending_guards():
            self._ensure_user(alert.user_id)
            self._alerts[alert.user_id] = alert
            self._schedule(alert)

    async def close(self):
        for uid in list(self._timers):
            self._cancel(uid)
        for task in self._jobs:
            task.cancel()
        await asyncio.gather(*self._jobs, return_exceptions=True)
        self._workflow = None

    def sample(self, event, dev, demo=False):
        uid, payload = event.user_id, event.payload
        ts = event.ts.replace(tzinfo=timezone.utc) if event.ts.tzinfo is None else event.ts
        at = ts.astimezone(CST)
        # Same router as /mcp, but never share sensor histories with the public sandbox.
        verdict = (self._demo_routers if demo else self._routers)[uid].route(
            _IoTEvent(uid, dev.device_id, event.source, event.type, payload)
        )
        if payload.get("online") is False or str(payload.get("state", "")).strip().lower() in {"offline","unavailable","unknown"}:
            dev.online = False
            dev.last_value = "离线 / 信号不可用"
        if event.type == "presence" and not verdict["device_health_ok"]:
            if dev.online:
                dev.last_value = "雷达读数停止更新"
                dev.self_check_note = "雷达读数冻结，疑似假在线（device_fault）"
            else:
                dev.self_check_note = "雷达离线（device_fault）"
        if not verdict["device_health_ok"]:
            dev.self_check_ok = False
            if event.type == "door_open" or (dev.online and event.type != "presence"):
                dev.self_check_note = "device_fault：设备离线或读数冻结"
        dev.source_kind = "hardware" if dev.is_real_hardware else "simulated"
        dev.sample_ts = at.timestamp()
        dev.last_event = event.type
        dev.liveness = "offline" if not dev.online else "fault" if not dev.self_check_ok else "fresh"
        if demo:
            return False
        self._samples[uid][event.type] = (at.timestamp(), dev.self_check_ok, dev.last_value)
        if not dev.self_check_ok:
            return False
        active = (
            event.type == "power"
            and (float(payload.get("power_w", 0)) >= 5 or str(payload.get("state", "")).lower() == "on")
        ) or (event.type == "door_open" and payload.get("is_open", True) is True)
        if active and -5 <= self.clock() - at.timestamp() <= 300:
            self._activity[uid] = at.timestamp()
            if payload.get("is_real_hardware") is True:
                self.memory.record_activity(uid, at)
            return True
        return False

    def evidence(self, uid, profile, demo):
        now = self._now()
        day = now.date().isoformat()
        history = [] if demo else self.memory.morning_history(uid, now)
        prior = [r["first_min"] for r in history if r["day"] < day][:7]
        h, m = map(int, profile.baseline_kettle_time.split(":"))
        base = h * 60 + m
        if len(prior) >= 3:
            base += max(-30, min(30, int(median(prior)) - base))
        samples = self._samples[uid]
        last = max([self._activity.get(uid, 0)] + [r["last_ts"] for r in history if r["day"] == day])
        recent = -5 <= self.clock() - last <= 1800
        seen = any(r["day"] == day and r["first_min"] >= base - 90 for r in history)
        fresh = {k: ok and -5 <= self.clock() - stamp <= 300 for k, (stamp, ok, _) in samples.items()}
        fault = not fresh.get("power", False) or not all(ok for _, ok, _ in samples.values())
        minute = now.hour * 60 + now.minute
        alert = self._alerts.get(uid)
        if demo:
            minute, recent, seen, fault = base + 20, False, False, False
            samples, fresh = {"power": (0, True, "待机（演示）")}, {"power": True}
        values = {
            "get_elder_profile": {"dialect": profile.dialect, "living_mode": profile.living_mode},
            "get_device_snapshot": {k: v[2] for k, v in samples.items()},
            "get_activity_history": {"prior_first_minutes": prior, "activity": recent or seen},
            "get_personal_baseline": {"baseline_min": base, "check_min": minute},
            "check_sensor_health": {"fresh": fresh, "fault": fault},
            "get_alert_timeline": {
                "level": alert.level,
                "status": alert.status,
                "times": [i.time for i in alert.timeline[-4:]],
            }
            if alert and not demo
            else {},
        }
        return values, Observation(
            normal=recent or seen,
            fault=fault,
            early=minute < base + 20,
            summary=f"基线 {base // 60:02}:{base % 60:02}，检查 {minute // 60:02}:{minute % 60:02}",
        )

    async def _transition(self, uid, obs, traces):
        start = time.perf_counter()
        result = await self.workflow.invoke(
            inputs={"observation": obs.model_dump()},
            session=create_workflow_session(session_id="guard-" + uuid4().hex),
        )
        decision = Decision.model_validate(result.result["output"]["decision"])
        traces.append(
            self._add_trace(
                uid,
                "openJiuwen Workflow · 分级守护",
                f"{obs.action} → {decision.status}（L{decision.level}）",
                route="openjiuwen_agent",
                model="openjiuwen-workflow",
                workflow_status=decision.status,
                latency_ms=round((time.perf_counter() - start) * 1000),
            )
        )
        return decision

    async def _apply(self, uid, decision, alert, traces, kind="morning_guard", voice=""):
        if alert.timeline:
            alert.version += 1
        alert.level = max(1, decision.level)
        alert.status, alert.resolved = decision.status, decision.resolved
        delay = decision.delay
        if delay and alert.interactive and alert.accelerated:
            delay = {1: 30, 2: 15, 3: 45}[alert.level]
        alert.deadline = self.clock() + delay if delay and (alert.interactive or not alert.simulated) else None
        if decision.status == "NEIGHBOR_VISIT_REQUESTED":
            alert.visit = "requested"
        alert.title = MESSAGES[decision.status]
        if decision.status in ("RESOLVED_BY_ELDER", "CONFIRMED_SAFE_BY_CHILD"):
            alert.outcome = "safe"
        alert.timeline.append(TimelineItem(time=self._now_hm(), text=alert.title))
        self._alerts[uid] = alert
        self._schedule(alert)
        self.persist_alert(uid, alert, traces)
        sent = False
        if decision.notify and self._on_notify_child:
            res = await self._on_notify_child(alert, voice or alert.title)
            sent = bool((res or {}).get("sent"))
        if self._alerts.get(uid) is not alert:
            return sent
        await self._broadcast(
            uid,
            kind,
            {
                "alert": alert.model_dump(),
                "voice_tts_text": voice,
                "traces": [t.model_dump() for t in traces],
                "trace": traces[-1].model_dump(),
                "feishu_notified": sent,
            },
        )
        return sent

    def persist_alert(self, uid, alert, traces):
        try:
            self.memory.save_guard(uid, alert)
        except sqlite3.Error:
            traces.append(self._add_trace(uid, "存储异常", "告警仅保留在内存，重启前需检查存储",
                                          route="device_fault"))

    async def expire(self, uid, alert_id, deadline):
        async with self._locks[uid]:
            a = self._alerts.get(uid)
            if (
                not a
                or a.alert_id != alert_id
                or a.resolved
                or not deadline
                or deadline != a.deadline
            ):
                return
            traces = []
            if self.clock() < deadline:
                self._schedule(a)
                return
            if a.level == 2 and self.brain.settings.mode == "hybrid":
                _, current = self.evidence(uid, self.memory.get_profile(uid), False)
                if current.fault:
                    await self._fault_locked(uid, a, traces)
                    return
            d = await self._transition(uid, Observation(action="timeout", level=a.level), traces)
            if self._alerts.get(uid) is a:
                await self._apply(uid, d, a, traces)

    async def sensor_fault(self, uid, traces):
        async with self._locks[uid]:
            a = self._alerts.get(uid)
            if not a or a.resolved or a.category != "morning_anomaly" or a.level >= 3 or a.simulated:
                return
            await self._fault_locked(uid, a, traces)

    async def _fault_locked(self, uid, a, traces):
        d = await self._transition(uid, Observation(action="activity", fault=True, level=a.level), traces)
        if self._alerts.get(uid) is a:
            await self._apply(uid, d, a, traces)
            self._checked.pop(uid, None)
            self.memory.release_daily_check(uid)

    async def activity(self, uid, traces):
        async with self._locks[uid]:
            a = self._alerts.get(uid)
            if not a or a.resolved or a.category != "morning_anomaly" or a.level == 4 or a.interactive:
                return
            d = await self._transition(
                uid, Observation(action="activity", normal=True, level=a.level), traces
            )
            if self._alerts.get(uid) is a:
                await self._apply(uid, d, a, traces)

    async def room_check(self, event, evidence, accelerated):
        """Real local room observations, isolated notification channels and no simulated power data."""
        uid = event.user_id
        async with self._locks[uid]:
            previous = self._alerts.get(uid)
            if previous and not previous.resolved:
                return None

            def verified():
                devices = self._devices[uid]
                for name in ("front_door_01", "bedroom_radar_01"):
                    dev = devices[name]
                    if not (dev.is_real_hardware and dev.self_check_ok and dev.online and dev.liveness == "fresh"):
                        return None
                if not self.memory.get_consent(uid).basic_guard:
                    return None
                return evidence()

            reason = verified()
            if not reason:
                return None
            traces = [self._add_trace(uid, "门磁和雷达", reason, route="rule_fast_path",
                                      model="rule-engine(0 token)")]
            decision = await self._transition(uid, Observation(summary=reason), traces)
            if (self._alerts.get(uid) is not previous or decision.status != WAIT[1]
                    or not verified()):
                return None
            voice = "王奶奶，您现在还好吗？"
            alert = ActiveAlert(user_id=uid, title=MESSAGES[WAIT[1]], voice_prompt=voice,
                                simulated=True, interactive=True, accelerated=accelerated)
            await self._apply(uid, decision, alert, traces, voice=voice)
            return EventResponse(event_id=event.event_id, route="openjiuwen_agent", summary=reason,
                                 active_alert=alert, traces=traces, voice_tts_text=voice)

    async def morning(self, event, demo=False, *, interactive=False, accelerated=False):
        uid = event.user_id
        traces = []

        def response(summary, voice=None, sent=False):
            return EventResponse(
                event_id=event.event_id,
                route="openjiuwen_agent" if traces else "rule_fast_path",
                summary=summary,
                active_alert=self._alerts.get(uid),
                traces=traces,
                voice_tts_text=voice,
                feishu_notified=sent,
            )

        async with self._locks[uid]:
            previous = self._alerts.get(uid)
            if (previous and previous.interactive and not previous.resolved and not demo
                    and not is_distress(str(event.payload.get("simulated_voice_reply") or ""))):
                return response("已有待处理互动")
            if demo and previous and (interactive or not previous.simulated or previous.interactive) and not previous.resolved:
                return response("已有待处理真实事件")
            reply = str(event.payload.get("simulated_voice_reply") or "").strip()
            if (
                previous
                and not previous.resolved
                and not previous.simulated
                and previous.category != "scam_risk"
                and not is_distress(reply)
            ):
                return response("已有待处理事件")
            profile = self.memory.get_profile(uid)
            consent = self.memory.get_consent(uid)
            if not consent.basic_guard and not is_distress(reply):
                return response("基础守护已关闭")
            values, obs = self.evidence(uid, profile, demo)
            obs.reply = reply
            self.metrics["openjiuwen_agent"] += 1
            if interactive:
                await self._broadcast(uid, "thinking", {})
            d = await self._transition(uid, obs, traces)
            if d.level == 0:
                return response(MESSAGES[d.status])
            voice = "请问您现在还好吗？"
            if d.status == DISTRESS:
                voice = "已收到求助，正在联系家人。"
            elif consent.ai_greeting:
                with evidence_scope(values) as calls:
                    evidence = {name: await tool.invoke({}) for name, tool in TOOLS.items()}
                    analysis = await self.brain.assess_morning_silence(
                        profile,
                        obs.summary + json.dumps(evidence, ensure_ascii=False),
                        self.memory.memory_context_text(uid),
                    )
                    traces.append(
                        self._add_trace(
                            uid,
                            "ReActAgent · 平安研判",
                            f"预取 {len(evidence)} 项；模型工具调用 {calls[len(evidence) :]}；{analysis.text}",
                            model=analysis.model,
                            tool_calls=calls[len(evidence) :],
                            latency_ms=analysis.latency_ms,
                        )
                    )
                greeting = await self.brain.craft_dialect_greeting(profile, analysis.text)
                voice = greeting.text
                traces.append(
                    self._add_trace(
                        uid,
                        "ReActAgent · 方言问候",
                        voice,
                        model=greeting.model,
                        latency_ms=greeting.latency_ms,
                    )
                )
            if self._alerts.get(uid) is not previous:
                return response("已由更新事件接管")
            if not demo and not reply:
                _, current = self.evidence(uid, profile, False)
                if current.normal or current.fault:
                    d = await self._transition(uid, current, traces)
                    return response(MESSAGES[d.status])
            alert = ActiveAlert(user_id=uid, title=MESSAGES[d.status], voice_prompt=voice, simulated=demo,
                                interactive=interactive, accelerated=accelerated)
            sent = await self._apply(uid, d, alert, traces, voice=voice)
            if d.status == "RESOLVED_BY_ELDER" and not demo and self.memory.get_consent(uid).ai_greeting:
                for category, note in self.brain.remember_reply(reply):
                    self.memory.add_memory(uid, category, note)
            if demo and not reply and not interactive:
                for _ in range(2):
                    d = await self._transition(
                        uid, Observation(action="timeout", level=alert.level), traces
                    )
                    if self._alerts.get(uid) is not alert:
                        break
                    sent = await self._apply(uid, d, alert, traces) or sent
            return response(alert.title, voice, sent)

    async def handle_elder_reply(self, alert_id, req, user_id="elder_001"):
        uid = user_id
        text = req.reply_text.strip()
        a = self._alerts.get(uid)
        if is_distress(text):
            from baijiaan.schemas.events import StandardEvent

            urgent = await self.ingest_event(
                StandardEvent(user_id=uid, source=req.channel, type="voice_sos")
            )
            return {
                "ok": True,
                "is_safe": False,
                "reply_to_elder": urgent.voice_tts_text,
                "saved_memories": [],
                "alert": urgent.active_alert.model_dump(),
            }
        if not a or a.resolved or a.category != "morning_anomaly" or alert_id not in ("latest", a.alert_id):
            return {"ok": False, "message": "没有匹配的晨间提醒"}
        if a.interactive:
            await self._broadcast(uid, "thinking", {})
        use_agent = self.memory.get_consent(uid).ai_greeting
        if use_agent:
            parsed, res = await self.brain.classify_elder_reply(self.memory.get_profile(uid), text)
            may_confirm = parsed.get("is_safe") is True and not res.guardrail_flagged
        else:
            may_confirm = safe_reply(text)
        async with self._locks[uid]:
            if self._alerts.get(uid) is not a or a.resolved:
                return {"ok": False, "message": "提醒已变更"}
            traces = [
                self._add_trace(
                    uid, "回复理解", "本人反馈已解析", model=res.model if use_agent else None,
                    route="openjiuwen_agent" if use_agent else "rule_fast_path",
                    latency_ms=res.latency_ms if use_agent else 0,
                )
            ]
            obs = Observation(
                action="reply",
                level=a.level,
                reply=text,
                protected=a.status == DISTRESS,
                veto_safe=not may_confirm,
            )
            d = await self._transition(uid, obs, traces)
            if self._alerts.get(uid) is not a:
                return {"ok": False, "message": "提醒已变更"}
            saved = []
            voice = "还没确认您是否平安，请再说一声。"
            if d.resolved:
                voice = "谢谢，已确认您平安。"
                # Check consent again after awaiting the model. Never persist free-form output.
                if use_agent and self.memory.get_consent(uid).ai_greeting:
                    for category, note in self.brain.remember_reply(text):
                        saved.append(self.memory.add_memory(uid, category, note).content)
                await self._apply(uid, d, a, traces, "elder_reply", voice)
            else:
                # Ambiguous replies never restart the existing countdown.
                await self._broadcast(
                    uid,
                    "elder_reply",
                    {"alert": a.model_dump(), "voice_tts_text": voice, "trace": traces[-1].model_dump(),
                     "traces": [t.model_dump() for t in traces]},
                )
            return {
                "ok": True,
                "is_safe": d.resolved,
                "reply_to_elder": voice,
                "saved_memories": saved,
                "alert": a.model_dump(),
            }

    async def morning_child(self, uid, a, req):
        async with self._locks[uid]:
            if self._alerts.get(uid) is not a or a.resolved:
                return {"ok": False, "message": "提醒已变更"}
            if req.action == "request_neighbor_visit" and a.visit != "none":
                return {"ok": False, "message": "已请求协助"}
            traces = []
            d = await self._transition(
                uid, Observation(action=req.action, level=a.level, protected=a.status == DISTRESS), traces
            )
            if self._alerts.get(uid) is not a or (a.status == DISTRESS and not d.resolved):
                return {"ok": False, "message": "需回拨确认安全"}
            await self._apply(uid, d, a, traces, "child_action")
            return {"ok": True, "alert": a.model_dump()}
