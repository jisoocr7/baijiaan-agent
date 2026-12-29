"""RC9 role sessions for paired demo households. No capability implies family access."""

import asyncio
import hashlib
import json
import secrets
from contextlib import contextmanager
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request, Response, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ConfigDict, Field

from baijiaan.agents.skill.escalation_engine import is_distress
from baijiaan.schemas.events import StandardEvent
from baijiaan.schemas.models import TimelineItem
from .competition import protected
from .member_data import CONTACTS, FAMILY, MemberData, allowed, ensure, new, view
from .member_audio import install_audio


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)


class Invite(Strict):
    role: Literal["child", "elder", "helper"]
    contact_id: Literal["li", "zhang", "wang", "chen"] | None = None


class Exchange(Strict):
    code: str = Field(min_length=1, max_length=100)


class Message(Strict):
    client_message_id: str = Field(min_length=1, max_length=80)
    type: Literal["text", "audio"] = "text"
    text: str | None = Field(None, min_length=1, max_length=500)
    media_id: str | None = Field(None, min_length=1, max_length=80)
    assist_id: str | None = Field(None, min_length=1, max_length=80)


class Clear(Strict):
    through_seq: int = Field(ge=0, le=2147483647)


class Operation(Strict):
    client_action_id: str = Field(min_length=1, max_length=80)
    expected_version: int = Field(ge=1)


class Assign(Operation):
    contact_id: Literal["li", "zhang", "wang", "chen"]
    reason: str | None = Field(None, max_length=100)


class Action(Operation):
    action: Literal[
        "neighbor_accepted",
        "neighbor_unavailable",
        "neighbor_arrived",
        "submit_feedback",
        "cancel_assist",
        "report_emergency",
    ]
    result: Literal["person_ok", "no_response", "need_contact"] | None = None
    note: str = Field("", max_length=300)


class Turn(Strict):
    client_turn_id: str = Field(min_length=1, max_length=80)
    input_type: Literal["text", "speech_text"] = "text"
    text: str = Field(min_length=1, max_length=500)
    thread_id: str | None = Field(None, max_length=80)


@dataclass(frozen=True)
class Member:
    uid: str
    role: str
    who: str
    expires: float

    def info(self):
        return dict(
            family_id=self.uid,
            member_id=self.who,
            role=self.role,
            contact_id=self.who if self.role == "helper" else None,
            expires_at=int(self.expires),
        )

    def can(self, cid):
        return (cid == FAMILY and self.role in ("child", "elder")) or (
            cid in CONTACTS and (self.role == "child" or self.who == cid)
        )


def signature(path, body):
    return hashlib.sha256((path + body.model_dump_json()).encode()).hexdigest()


class Members:
    def __init__(self, demo, cfg, rate):
        self.demo, self.rate = demo, rate
        self.path = cfg.db_path.with_suffix(".rc9.sqlite3") if cfg.db_path else ":memory:"
        self._store = None
        self.codes, self.tokens, self.listeners = {}, {}, {}
        self.rooms, self.turns, self.inflight = set(), {}, set()
        self.last_cleanup = 0

    @property
    def data(self):
        if self._store is None:
            self._store = MemberData(self.path)
        return self._store

    def close(self):
        if self._store:
            self._store.db.close()
            self._store = None

    def drop(self, uid, who=None, reset=False):
        for table in (self.codes, self.tokens):
            for key, m in list(table.items()):
                if m.uid == uid and (who is None or who == m.who):
                    table.pop(key)
                    self.disconnect(key)
        for key in list(self.turns):
            if key[0] == uid and (who is None or who == key[1]):
                self.turns.pop(key)
        if reset:
            if uid in self.rooms or self._store:
                self.data.reset(uid)
            self.rooms.discard(uid)

    def disconnect(self, key):
        for q in self.listeners.pop(key, ()):
            while not q.empty():
                q.get_nowait()
            q.put_nowait(None)

    def clean(self):
        now = time.time()
        if now - self.last_cleanup < 30:
            return
        self.last_cleanup = now
        for table in (self.codes, self.tokens):
            for k, v in list(table.items()):
                if v.expires <= now:
                    table.pop(k)
                    self.disconnect(k)
        if self._store:
            with self.data.db:
                self.data.cleanup()

    def verify(self, key):
        m = self.tokens.get(key)
        ensure(m and m.expires > time.time(), 401, "请重新配对")
        return m

    def access(self, req, roles=(), cid=None):
        ensure(protected(req), 403, "请使用 HTTPS 或本机联调")
        ensure(
            not req.headers.get("X-BaiJiaAn-Demo") and not req.headers.get("X-BaiJiaAn-Token"),
            403,
            "成员身份不可混用",
        )
        self.clean()
        key = req.headers.get("Authorization", "")
        ensure(key.startswith("Bearer "), 401, "缺少成员身份")
        m = self.verify(key[7:])
        ensure((not roles or m.role in roles) and (cid is None or m.can(cid)), 403, "无权访问")
        return m

    def publish(self, uid, events):
        for key, queues in list(self.listeners.items()):
            m = self.tokens.get(key)
            if not m or m.expires <= time.time():
                self.disconnect(key)
                continue
            if m.uid != uid:
                continue
            for evt in events:
                cid = evt.get("conversation_id")
                if cid and not m.can(cid):
                    continue
                if not cid and m.role == "helper":
                    continue
                frame = evt
                if evt["kind"].startswith("assist_"):
                    frame = view(evt, m.role)
                for q in list(queues):
                    if q.full():
                        self.disconnect(key)
                        break
                    q.put_nowait(frame)

    def snapshot(self, uid):
        a = self.demo._alerts.get(uid)
        return dict(
            interaction=self.demo.interaction(uid).model_dump(),
            active_alert=a.model_dump(
                include={
                    "alert_id",
                    "status",
                    "category",
                    "level",
                    "resolved",
                    "deadline",
                    "version",
                    "visit",
                    "outcome",
                    "title",
                }
            )
            if a
            else None,
        )

    def on_frame(self, uid, frame):
        if uid not in self.rooms or not frame.get("alert"):
            return
        a = self.demo._alerts.get(uid)
        if not a or a.alert_id != frame["alert"]["alert_id"]:
            return
        events = []
        with self.data.db:
            self.data.capture(uid, a, events)
        events.append(dict(kind="alert_updated", event_id=new("evt"), **self.snapshot(uid)))
        self.publish(uid, events)

    def history(self, uid, summary):
        if uid in self.rooms:
            for row in summary["records"]:
                data = self.data.db.execute(
                    "SELECT body FROM cases WHERE uid=? AND alert=?", (uid, row["alert_id"])
                ).fetchone()
                if data:
                    row.update(
                        version=json.loads(data[0])["version"],
                        assist_count=self.data.db.execute(
                            "SELECT count(*) FROM assists WHERE uid=? AND alert=?",
                            (uid, row["alert_id"]),
                        ).fetchone()[0],
                    )
        return summary

    @contextmanager
    def reserve(self, m, op, key):
        marker = (m.uid, m.who, op, key) if m else None
        if marker:
            ensure(marker not in self.inflight, 409, "该操作正在处理中")
            self.inflight.add(marker)
        try:
            yield
        finally:
            self.inflight.discard(marker)

    def prior(self, m, op, key, sig, response=None):
        old = self.data.previous(m.uid, m.who, op, key, sig)
        if old and response is not None:
            response.status_code = 200
        return old

    def register(self, app, authorize):
        api = APIRouter(prefix="/api/v1")

        @api.post("/session/invites", status_code=201)
        async def invite(request: Request, body: Invite):
            ensure(
                protected(request) and not request.headers.get("Authorization"),
                403,
                "请使用受控配对入口",
            )
            self.clean()
            uid = authorize(request, "elder_001", demo_only=True)
            self.rate(request)
            ensure((body.role == "helper") == bool(body.contact_id), 422, "身份与联系人不匹配")
            who = body.contact_id or body.role
            for code, m in list(self.codes.items()):
                if m.uid == uid and m.who == who:
                    self.codes.pop(code)
            ensure(len(self.rooms) < 512 or uid in self.rooms, 429, "家庭已满")
            ensure(len(self.codes) < 4096, 429, "邀请已满")
            self.data.enroll(uid)
            self.rooms.add(uid)
            a = self.demo._alerts.get(uid)
            if a:
                self.on_frame(uid, {"alert": a.model_dump()})
            code = secrets.token_urlsafe(18)
            self.codes[code] = Member(uid, body.role, who, time.time() + 300)
            return dict(code=code, expires_in=300, member_id=who)

        @api.post("/session/exchange")
        async def exchange(request: Request, body: Exchange):
            ensure(protected(request), 403, "请使用 HTTPS 或本机联调")
            self.rate(request)
            self.clean()
            v = self.codes.pop(body.code, None)
            ensure(v and v.expires > time.time(), 401, "配对码无效或已使用")
            ensure(len(self.tokens) < 4096, 429, "会话已满")
            key = secrets.token_urlsafe(32)
            m = self.tokens[key] = Member(v.uid, v.role, v.who, time.time() + 7200)
            return dict(access_token=key, token_type="Bearer", **m.info())

        @api.get("/session/me")
        async def me(request: Request):
            return self.access(request).info()

        @api.post("/session/logout", status_code=204)
        async def logout(request: Request):
            self.access(request)
            key = request.headers["Authorization"][7:]
            self.tokens.pop(key)
            self.disconnect(key)
            return Response(status_code=204)

        @api.delete("/session/members/{member_id}", status_code=204)
        async def revoke(request: Request, member_id: str):
            ensure(
                protected(request) and not request.headers.get("Authorization"), 403, "仅限家庭控制台"
            )
            uid = authorize(request, "elder_001", demo_only=True)
            self.drop(uid, member_id)
            return Response(status_code=204)

        @api.get("/session/interaction")
        async def interaction(request: Request):
            return self.snapshot(self.access(request, ("elder", "child")).uid)

        @api.get("/contacts")
        async def contacts(request: Request):
            self.access(request, ("child",))
            return {
                "items": [
                    dict(
                        contact_id=k,
                        display_name=v[0],
                        relation=v[1],
                        priority=i + 1,
                        binding_status="bound",
                        conversation_id=k,
                    )
                    for i, (k, v) in enumerate(CONTACTS.items())
                ]
            }

        @api.get("/conversations")
        async def conversations(request: Request):
            m = self.access(request)
            items = []
            for cid in [FAMILY, *CONTACTS]:
                if m.can(cid):
                    family = cid == FAMILY
                    other = (
                        ("妈妈" if m.role == "child" else "女儿")
                        if family
                        else (CONTACTS[cid][0] if m.role == "child" else "王奶奶家属")
                    )
                    a = self.data.active(m.uid, cid=cid)
                    items.append(
                        dict(
                            conversation_id=cid,
                            type="family" if family else "assist",
                            contact_id=None if family else cid,
                            display_name=other,
                            last_seq=self.data.last(m.uid, cid),
                            active_assist_id=a and a["assist_id"],
                            current=view(a, m.role),
                        )
                    )
            return {"items": items}

        @api.get("/conversations/{cid}/messages")
        async def messages(
            request: Request,
            cid: str,
            after_seq: int | None = Query(None, ge=0, le=2147483647),
            before_seq: int | None = Query(None, ge=1, le=2147483647),
            limit: int = Query(50, ge=1, le=100),
            assist_id: str | None = None,
        ):
            m = self.access(request, cid=cid)
            if assist_id:
                ensure(self.data.get(m.uid, assist_id)["conversation_id"] == cid, 403, "协助不匹配")
            return self.data.messages(m.uid, cid, m.who, after_seq, before_seq, assist_id, limit)

        @api.post("/conversations/{cid}/clear")
        async def clear(request: Request, cid: str, body: Clear):
            m = self.access(request, cid=cid)
            ensure(cid == FAMILY, 403, "仅可清空自己的亲情记录")
            ensure(body.through_seq <= self.data.last(m.uid, cid), 422, "无效序号")
            with self.data.db:
                self.data.db.execute(
                    "INSERT INTO clears VALUES(?,?,?) ON CONFLICT(uid,who) DO UPDATE "
                    "SET seq=max(seq,excluded.seq)",
                    (m.uid, m.who, body.through_seq),
                )
            return {"cleared_through_seq": self.data.cleared(m.uid, m.who)}

        @api.post("/conversations/{cid}/messages", status_code=201)
        async def send(request: Request, response: Response, cid: str, body: Message):
            m = self.access(request, cid=cid)
            sig = signature(cid, body)
            key = body.client_message_id
            old = self.prior(m, "message", key, sig, response)
            if old:
                ensure(cid != FAMILY or old["seq"] > self.data.cleared(m.uid, m.who))
                return old
            self.rate(request)
            a = self.data.active(m.uid, cid=cid)
            ensure(body.assist_id == (a and a["assist_id"]), 409, "协助已变更，请保留草稿")
            events = []
            with self.data.db:
                if body.type == "text":
                    ensure(body.text and not body.media_id, 422, "请填写文字")
                    payload = {"text": body.text}
                else:
                    ensure(cid == FAMILY and body.media_id and not body.text, 422, "仅支持亲情语音")
                    row = self.data.db.execute(
                        "SELECT meta FROM clips WHERE uid=? AND who=? AND media=? AND seq IS NULL",
                        (m.uid, m.who, body.media_id),
                    ).fetchone()
                    ensure(row, 403, "语音不可用")
                    payload = json.loads(row[0])
                result = self.data.append(
                    m.uid,
                    cid,
                    events,
                    m.who,
                    m.role,
                    a,
                    type=body.type,
                    client_message_id=key,
                    **payload,
                )
                if body.media_id:
                    self.data.db.execute(
                        "UPDATE clips SET seq=? WHERE media=?", (result["seq"], body.media_id)
                    )
                self.data.remember(m.uid, m.who, "message", key, sig, result)
            self.publish(m.uid, events)
            return result

        install_audio(api, self)
        self.install_assists(api)
        self.install_turns(api)
        app.include_router(api)

        @app.websocket("/ws/conversations")
        async def watch(ws: WebSocket):
            origin = ws.headers.get("origin")
            host = ws.headers.get("host", "")
            if (
                not protected(ws)
                or ws.query_params
                or (origin and origin not in ("https://" + host, "http://" + host))
            ):
                return await ws.close(code=1008)
            await ws.accept()
            q = asyncio.Queue(maxsize=100)
            key = reader = pending = None
            try:
                key = await asyncio.wait_for(ws.receive_text(), 5)
                m = self.verify(key)
                group = self.listeners.setdefault(key, set())
                ensure(len(group) < 8, 429, "连接数已满")
                group.add(q)
                await ws.send_json({"kind": "ready", **m.info()})
                reader = asyncio.create_task(ws.receive())
                while True:
                    pending = asyncio.create_task(q.get())
                    done, _ = await asyncio.wait(
                        (reader, pending),
                        timeout=max(0, m.expires - time.time()),
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                    if reader in done or pending not in done:
                        break
                    frame = pending.result()
                    if frame is None or self.tokens.get(key) != m:
                        break
                    await asyncio.wait_for(ws.send_json(frame), 4)
            except (HTTPException, TimeoutError, WebSocketDisconnect, OSError, RuntimeError):
                pass
            finally:
                for task in (reader, pending):
                    if task:
                        task.cancel()
                if key in self.listeners:
                    self.listeners[key].discard(q)
                try:
                    await ws.close(code=1008)
                except (RuntimeError, OSError, WebSocketDisconnect):
                    pass

    def install_assists(self, api):
        @api.get("/alerts/{alert_id}/detail")
        async def detail(request: Request, alert_id: str):
            m = self.access(request, ("child",))
            return self.data.detail(m.uid, alert_id)

        @api.get("/conversations/{cid}/assists")
        async def archive(
            request: Request,
            cid: str,
            cursor: int = Query(0, ge=0, le=2147483647),
            limit: int = Query(30, ge=1, le=100),
        ):
            m = self.access(request, cid=cid)
            rows = self.data.db.execute(
                "SELECT rowid,body FROM assists WHERE uid=? AND cid=? AND "
                "(?=0 OR rowid<?) ORDER BY rowid DESC LIMIT ?",
                (m.uid, cid, cursor, cursor, limit + 1),
            ).fetchall()
            return dict(
                items=[view(json.loads(r[1]), m.role) for r in rows[:limit]],
                next_cursor=rows[limit - 1][0] if len(rows) > limit else None,
            )

        @api.get("/assists/{aid}")
        async def assist(request: Request, aid: str):
            m = self.access(request, ("child", "helper"))
            a = self.data.get(m.uid, aid)
            cid = a["conversation_id"]
            ensure(m.can(cid), 403, "无权查看")
            return dict(**view(a, m.role), messages=self.data.messages(m.uid, cid, m.who, aid=aid))

        @api.post("/alerts/{alert_id}/assists", status_code=201)
        async def start(request: Request, response: Response, alert_id: str, body: Assign):
            return await self.change(request, response, body, alert_id=alert_id)

        @api.post("/assists/{aid}/handoff")
        async def handoff(request: Request, response: Response, aid: str, body: Assign):
            return await self.change(request, response, body, aid=aid)

        @api.post("/assists/{aid}/actions")
        async def action(request: Request, response: Response, aid: str, body: Action):
            return await self.change(request, response, body, aid=aid)

    async def change(self, req, response, body, *, alert_id=None, aid=None):
        m = self.access(req, ("child",) if isinstance(body, Assign) else ("child", "helper"))
        uid = m.uid
        sig = signature(req.url.path, body)
        key = body.client_action_id
        urgent = isinstance(body, Action) and body.action == "report_emergency"
        if not urgent:
            self.rate(req)

        async def apply():
            self.access(req)
            old = self.prior(m, "assist", key, sig, response)
            if old:
                return old
            a = self.data.get(uid, aid) if aid else None
            if a:
                ensure(m.can(a["conversation_id"]), 403, "无权操作")
                ensure(a["status"] != "closed")
            current = self.demo._alerts.get(uid)
            ensure(
                current
                and current.alert_id == (a["alert_id"] if a else alert_id)
                and not current.resolved
            )
            ensure(
                current.category == "morning_anomaly"
                and current.status != "ESCALATED_AFTER_DISTRESS_REPLY"
            )
            version = a["version"] if a else current.version
            if not urgent and body.expected_version != version:
                req.state.conflict = view(a, m.role) if a else self.snapshot(uid)["active_alert"]
                raise HTTPException(409, "协助进度已更新")
            if isinstance(body, Action):
                if body.action != "report_emergency":
                    ensure(
                        (body.action == "cancel_assist") == (m.role == "child"), 403, "该角色无权操作"
                    )
                ensure(body.action in allowed(a, m.role), 409, "当前不能执行此操作")
                ensure(
                    (body.action == "submit_feedback") == bool(body.result)
                    and (body.action == "submit_feedback" or not body.note),
                    422,
                    "请核对反馈内容",
                )
            if urgent:
                # Never queue a distress signal behind the family or assistant lock.
                event = StandardEvent(user_id=uid, source="family", type="sos_button")
                res = await self.demo.ingest_event(event)
                result = view(self.data.get(uid, aid), m.role)
                if m.role == "child":
                    result["emergency_alert_id"] = res.active_alert.alert_id
                with self.data.db:
                    self.data.remember(uid, m.who, "assist", key, sig, result)
                return result
            updated = current.model_copy(deep=True)
            updated.version += 1
            events = []
            with self.data.db:
                if isinstance(body, Assign):
                    if a:
                        ensure(a["contact_id"] != body.contact_id)
                        self.data.finish(uid, a, "reassigned", events)
                    else:
                        ensure(current.visit in ("none", "unavailable"))
                    next_a = self.data.start(uid, current.alert_id, body.contact_id, events)
                    label = "家属请" + CONTACTS[body.contact_id][0] + "到门口协助核实"
                    updated.owner, updated.visit, updated.handling = (
                        "family",
                        "requested",
                        "request_neighbor_visit",
                    )
                    updated.level, updated.deadline, updated.status = 4, None, "NEIGHBOR_VISIT_REQUESTED"
                    result = view(next_a, m.role)
                    if a:
                        result = dict(
                            alert_id=current.alert_id, previous=view(a, m.role), current=result
                        )
                else:
                    op = body.action
                    updated.handling = op
                    if op in ("cancel_assist", "neighbor_unavailable"):
                        cancel = op == "cancel_assist"
                        self.data.finish(uid, a, "cancelled" if cancel else "declined", events)
                        updated.visit = "none" if cancel else "unavailable"
                        label = (
                            "家属取消本次协助，继续跟进" if cancel else "协助人暂时无法前往，继续跟进"
                        )
                    else:
                        if op == "submit_feedback":
                            a.update(feedback=body.result, result=body.result, note=body.note)
                            label = {
                                "person_ok": "已见到本人，等待家属核实",
                                "no_response": "敲门未回应，继续跟进",
                                "need_contact": "请家属继续联系本人",
                            }[body.result]
                            state = "feedback_received"
                        else:
                            state, label = {
                                "neighbor_accepted": ("accepted", "已答应上门"),
                                "neighbor_arrived": ("arrived", "已到门口，待核实"),
                            }[op]
                            updated.visit = state
                        a.update(status=state, version=a["version"] + 1)
                        self.data.progress(
                            uid, a, op, label + ("。" + body.note if body.note else ""), events
                        )
                    result = view(a, m.role)
                updated.title = label
                updated.timeline = (
                    updated.timeline + [TimelineItem(time=self.demo._now_hm(), text=label)]
                )[-80:]
                result.update(alert_version=updated.version)
                self.data.capture(uid, updated, events)
                self.data.remember(uid, m.who, "assist", key, sig, result)
            self.demo._alerts[uid] = updated
            self.demo._cancel(uid)
            self.demo.persist_alert(uid, updated, [])
            self.publish(uid, events)
            await self.demo._broadcast(uid, "child_action", {"alert": updated.model_dump()})
            return result

        if urgent:
            with self.reserve(m, "assist", key):
                return await apply()
        async with self.demo._locks[uid]:
            return await apply()

    def install_turns(self, api):
        @api.post("/assistant/turns")
        async def talk(request: Request, body: Turn):
            m = self.access(request, ("elder",))
            uid = m.uid
            key = body.client_turn_id
            sig = signature("turn", body)
            old = self.prior(m, "turn", key, sig)
            if old:
                return old
            text = body.text
            urgent = is_distress(text)
            if not urgent:
                self.rate(request)
                state = self.demo.interaction(uid)
                ensure(
                    not state.awaiting_reply and state.interaction_state != "emergency",
                    409,
                    "请优先处理当前提醒",
                )
            thread = body.thread_id or new("thread")
            context = (uid, m.who, thread)
            ensure(urgent or not body.thread_id or context in self.turns, 404, "对话已结束")
            marker = (uid, m.who, key)
            ensure(marker not in self.inflight)
            self.inflight.add(marker)
            try:
                now = datetime.now(timezone(timedelta(hours=8)))
                intent, source = "chat", "rule"
                if urgent:
                    active = self.demo._alerts.get(uid)
                    if not active or active.resolved or active.category not in {"sos", "emergency"}:
                        event = await self.demo.ingest_event(
                            StandardEvent(user_id=uid, source="web_sim", type="voice_sos")
                        )
                        active = event.active_alert
                    reply = active.voice_prompt
                    intent = "help"
                    source = "urgent_bypass_llm"
                elif any(t in text for t in ("几点", "时间")):
                    reply = now.strftime("现在是北京时间%H点%M分。")
                elif any(t in text for t in ("几号", "日期", "星期几", "几月")):
                    reply = now.strftime("今天是%m月%d日，星期") + "一二三四五六日"[now.weekday()] + "。"
                elif any(t in text for t in ("重听", "再说", "提醒")):
                    reply = self.demo.interaction(uid).voice_tts_text or "目前没有要重播的提醒。"
                elif any(t in text for t in ("帮我联系", "有点难受", "有点不舒服")):
                    reply, intent = "需要我帮您通知家人吗？", "help"
                elif not self.demo.memory.get_consent(uid).ai_greeting:
                    reply = "智能对话已关闭。您可以问时间，或给家人留言。"
                else:
                    self.rate(request, uses_llm=True, counted=True)
                    previous = self.turns.get(context, [])
                    words = "\n".join(previous + [text])
                    result = await self.demo.brain._invoke_agent(
                        "baijiaan_companion",
                        "小安",
                        "日常陪伴",
                        "用两句简短中文陪老人聊天，不执行操作，不承诺联系、诊疗或报警。以下是对话内容：\n"
                        + words,
                        "我在听呢。您可以问我日期和时间，也可以给家人留言。",
                        fast=True,
                        untrusted_input=words,
                    )
                    reply = result.text[:300]
                    source = (
                        "guardrail"
                        if result.guardrail_flagged
                        else "agent"
                        if result.used_real_llm
                        else "fallback"
                    )
                self.access(request)
                if not urgent:
                    state = self.demo.interaction(uid)
                    ensure(not state.awaiting_reply and state.interaction_state != "emergency")
                if len(self.turns) >= 2048:
                    self.turns.pop(next(iter(self.turns)))
                self.turns[context] = (
                    (self.turns.get(context, []) + [text, reply])[-6:] if source == "agent" else []
                )
                result = dict(
                    thread_id=thread,
                    turn_id=key,
                    intent=intent,
                    reply_text=reply,
                    source=source,
                    utterance_id=new("utt"),
                    requires_confirmation=intent == "help" and not urgent,
                )
                if urgent:
                    result["alert_id"] = active.alert_id
                with self.data.db:
                    self.data.remember(uid, m.who, "turn", key, sig, result)
                return result
            finally:
                self.inflight.discard(marker)
