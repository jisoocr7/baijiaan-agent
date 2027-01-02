"""Single paired household. Observe committed RC18 snapshots off the device request path."""

import asyncio
import hashlib
import json
import logging
import os
import secrets
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field

from baijiaan.adapters.contact import push
from baijiaan.adapters.xiaomi import push_xiaomi

LOG = logging.getLogger(__name__)


class Policy(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    room: int = Field(ge=0)
    family_push: bool = False
    xiaomi_push: bool = False
    helper_push: bool = False
    dial: bool = False
    morning: bool = False
    grace: int = Field(default=300, ge=15, le=1800)
    follow: int = Field(default=180, ge=30, le=900)
    visit: int = Field(default=900, ge=60, le=3600)


class Decline(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    call: str = Field(pattern="^[0-9a-f]{24}$")


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    event: str = Field(min_length=1, max_length=80)
    action: Literal[
        "request",
        "accept",
        "arrive",
        "safe",
        "urgent",
        "resolve",
        "connected",
        "missed",
        "claim",
        "launched",
        "failed",
    ]


class Care:
    def __init__(self, directory, policy, sender=push, clock=time.time):
        self.directory, self.cfg, self.sender, self.clock = (
            directory,
            policy,
            sender,
            clock,
        )
        self.path = directory / "care.sqlite3"
        self.peers = {}
        self.ringing = {}
        self.hub = None
        with closing(self.db()) as db:
            db.executescript("""
              CREATE TABLE IF NOT EXISTS cases(
                event TEXT PRIMARY KEY, kind INTEGER, started INTEGER, closed INTEGER DEFAULT 0,
                visit TEXT DEFAULT '', call TEXT DEFAULT '', callback TEXT DEFAULT '',
                due INTEGER, family INTEGER, helper INTEGER);
              CREATE TABLE IF NOT EXISTS jobs(
                event TEXT, kind TEXT, state TEXT, PRIMARY KEY(event,kind));
            """)

    def db(self):
        db = sqlite3.connect(self.path, timeout=3)
        db.row_factory = sqlite3.Row
        return db

    def authenticate(self, auth):
        if not auth.startswith("Bearer ") or len(auth) != 55:
            raise HTTPException(401)
        digest = hashlib.sha256(auth[7:].encode()).hexdigest()
        sessions = json.loads((self.directory / "sessions.json").read_text("utf8"))
        entry = sessions.get(digest)
        if not entry or entry[1] != self.cfg.room or entry[2] <= self.clock():
            raise HTTPException(403)
        return entry[0]

    def snapshot(self):
        path = self.directory / "status.sqlite3"
        if not path.exists():
            return {}
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            row = db.execute(
                "SELECT data FROM rooms WHERE room=?", (self.cfg.room,)
            ).fetchone()
            return json.loads(row[0]) if row else {}

    def job(self, db, event, kind):
        add = "INSERT OR IGNORE INTO jobs VALUES(?,?,?)"
        enabled = self.cfg.helper_push if kind == "visit" else self.cfg.family_push
        new = db.execute(
            add, (event, kind, "queued" if enabled else "disabled")
        ).rowcount
        # Enabling the provider must not replay pre-existing household events.
        if new and self.cfg.xiaomi_push and kind != "visit":
            db.execute(add, (event, "mi:" + kind, "queued"))

    def observe(self, db, event, kind, started):
        cfg = self.cfg
        due = started + cfg.grace
        family = due + cfg.follow if cfg.dial else due
        if kind in (4, 6):
            family = started
        db.execute(
            """INSERT OR IGNORE INTO cases(event,kind,started,due,family,helper)
                      VALUES(?,?,?,?,?,?)""",
            (event, kind, started, due, family, family + cfg.visit),
        )
        if kind == 4:
            db.execute(
                """UPDATE cases SET kind=4,closed=0,family=?,helper=?,call='',callback='',visit=''
                          WHERE event=? AND kind<>4""",
                (started, started + cfg.visit, event),
            )
        if kind == 6:
            self.job(db, event, "fault")
            db.execute("UPDATE cases SET closed=1 WHERE event=?", (event,))

    def morning(self):
        if (
            not self.cfg.morning
            or self.hub is None
            or self.hub.brain.settings.mode != "hybrid"
        ):
            return None
        from baijiaan.api.access import HOME

        alert = self.hub._alerts.get(HOME)
        if (
            not alert
            or alert.simulated
            or alert.interactive
            or alert.category != "morning_anomaly"
        ):
            return None
        return alert.model_copy(deep=True)

    def sync_morning(self, db, alert, now):
        if not alert:
            return
        if alert.simulated or alert.interactive or alert.category != "morning_anomaly":
            return
        event = "morning-" + alert.alert_id
        if alert.resolved or alert.status == "device_fault":
            db.execute("UPDATE cases SET closed=1 WHERE event=? AND kind<>4", (event,))
        elif alert.status in (
            "WAITING_PHONE_CONFIRM",
            "WAITING_CHILD_CONFIRM",
            "ESCALATED_TO_COMMUNITY",
        ):
            self.observe(db, event, 5, now)
            family = (
                min(now + self.cfg.follow, int(alert.deadline or now))
                if alert.level == 2 and self.cfg.dial
                else now
            )
            db.execute(
                """UPDATE cases SET due=min(due,?),family=min(family,?),helper=min(helper,?)
                          WHERE event=?""",
                (
                    now,
                    family,
                    family + self.cfg.visit if alert.level < 4 else now,
                    event,
                ),
            )

    def tick(self, alert=None):
        now = int(self.clock())
        d = self.snapshot()
        with closing(self.db()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            self.sync_morning(db, alert, now)
            # Bench tests and stale snapshots must never initiate external contact.
            if (
                d.get("src") in (1, 3)
                and d["s"] in (4, 5, 6)
                and d["live"]
                and 0 <= now - d["last"] <= 19
                and 0 <= now - d["first"] <= 1800
            ):
                self.observe(db, "board-" + str(d["id"]), d["s"], d["first"])
            # A new complete reply from this board supersedes only the previous unclear
            # report. Never auto-close explicit help, even if the board is reset.
            if (
                d.get("src") == 1
                and d.get("s") == 3
                and d["live"]
                and 0 <= now - d["last"] <= 19
            ):
                db.execute(
                    """UPDATE cases SET closed=1 WHERE kind=5 AND event LIKE 'board-%'
                              AND started<=? AND visit='' AND callback=''""",
                    (d["first"],),
                )
            for row in db.execute("SELECT * FROM cases WHERE closed=0").fetchall():
                event = row["event"]
                if row["kind"] == 4:
                    self.job(db, event, "help")
                elif now >= row["family"]:
                    self.job(db, event, "check")
                if now >= row["helper"] and not row["visit"]:
                    db.execute(
                        "UPDATE cases SET visit='requested' WHERE event=?", (event,)
                    )
                    self.job(db, event, "visit")
            # Reserve before the network call. Do not replay an ambiguous delivery on restart.
            job = db.execute("""SELECT j.* FROM jobs j JOIN cases c USING(event)
                              WHERE j.state='queued' AND (c.closed=0 OR j.kind IN ('fault','mi:fault'))
                              ORDER BY j.kind IN ('mi:help','help','urgent','mi:urgent') DESC,
                                       j.kind LIKE 'mi:%' DESC,j.rowid LIMIT 1""").fetchone()
            if job:
                db.execute(
                    "UPDATE jobs SET state='unknown' WHERE event=? AND kind=?",
                    (job["event"], job["kind"]),
                )
        if job:
            if job["kind"].startswith("mi:"):
                status = (
                    push_xiaomi(job["event"], job["kind"][3:])
                    if self.cfg.xiaomi_push
                    else "disabled"
                )
            else:
                helper = job["kind"] == "visit"
                enabled = self.cfg.helper_push if helper else self.cfg.family_push
                name = "BJA_HELPER_HOOK" if helper else "BJA_FAMILY_HOOK"
                status = (
                    self.sender(os.getenv(name, ""), job["kind"])
                    if enabled
                    else "disabled"
                )
            with closing(self.db()) as db, db:
                db.execute(
                    "UPDATE jobs SET state=? WHERE event=? AND kind=?",
                    (status, job["event"], job["kind"]),
                )

    async def run(self):
        while True:
            try:
                await asyncio.to_thread(self.tick, self.morning())
            except (OSError, ValueError, sqlite3.Error, KeyError, TypeError) as exc:
                LOG.error("Care worker unavailable (%s)", type(exc).__name__)
            await asyncio.sleep(1)

    def dialable(self, db, row, now):
        if row["event"].startswith("board-"):
            current = self.snapshot()
            if (
                current.get("s") != 5
                or "board-" + str(current["id"]) != row["event"]
                or not current["live"]
                or not current["fresh"]
                or now - current["last"] > 19
            ):
                return False
        return (
            self.cfg.dial
            and row["kind"] == 5
            and not row["call"]
            and not row["callback"]
            and not row["visit"]
            and not row["closed"]
            and row["due"] <= now < row["family"]
            and not db.execute(
                "SELECT 1 FROM cases WHERE kind=4 AND closed=0"
            ).fetchone()
        )

    def read_cases(self, rows):
        path = self.directory / "status.sqlite3"
        if not rows or not path.exists():
            return set()
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            if not db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='board_receipts'"
            ).fetchone():
                return set()
            db.execute("BEGIN")
            return {
                row["event"] for row in rows
                if row["event"].startswith("board-") and db.execute(
                    "SELECT 1 FROM board_receipts WHERE room=? AND event_id=? AND kind=?",
                    (self.cfg.room, row["event"][6:], row["kind"]),
                ).fetchone()
            }

    def view(self, role):
        with closing(self.db()) as db:
            rows = db.execute(
                "SELECT * FROM cases WHERE closed=0 ORDER BY kind,started DESC"
            ).fetchall()
            if role == "dialer":
                return {
                    "event": next(
                        (
                            r["event"]
                            for r in rows
                            if self.dialable(db, r, self.clock())
                        ),
                        "",
                    )
                }
            if role == "helper":
                return {
                    "role": role,
                    "cases": [
                        {"event": r["event"], "visit": r["visit"]}
                        for r in rows
                        if r["visit"]
                    ],
                }
            if role not in ("reader", "elder"):
                raise HTTPException(403)
            cases = []
            if role == "reader":
                seen = self.read_cases(rows)
                for r in rows:
                    jobs = dict(
                        db.execute(
                            "SELECT kind,state FROM jobs WHERE event=?", (r["event"],)
                        )
                    )
                    cases.append(dict(r) | {"notifications": jobs, "seen": r["event"] in seen})
            return {"role": role, "cases": cases}

    def act(self, role, item):
        event, a = item.event, item.action
        now = int(self.clock())
        with closing(self.db()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM cases WHERE event=? AND closed=0", (event,)
            ).fetchone()
            if not row:
                raise HTTPException(409)

            def update(field, value):
                db.execute(f"UPDATE cases SET {field}=? WHERE event=?", (value, event))

            if role == "reader":
                if a == "request" and not row["visit"]:
                    update("visit", "requested")
                    self.job(db, event, "visit")
                elif a in ("connected", "missed"):
                    update("callback", a)
                elif a == "resolve" and (
                    row["callback"] == "connected" or row["visit"] == "safe"
                ):
                    update("closed", 1)
                else:
                    raise HTTPException(409)
            elif role == "helper":
                expected = {
                    "accept": "requested",
                    "arrive": "accept",
                    "safe": "arrive",
                    "urgent": "arrive",
                }
                if a not in expected or row["visit"] != expected[a]:
                    raise HTTPException(409)
                update("visit", a)
                if a in ("safe", "urgent"):
                    self.job(db, event, "report" if a == "safe" else "urgent")
                    if a == "urgent":
                        update("callback", "")
            elif role == "dialer":
                if a == "claim" and self.dialable(db, row, now):
                    update("call", "claimed")
                elif a in ("launched", "failed") and row["call"] == "claimed":
                    update("call", a)
                    if a == "failed":
                        update("family", now)
                else:
                    raise HTTPException(409)
            else:
                raise HTTPException(403)
        return {"ok": True}

    def notice_snapshot(self, auth):
        role = self.authenticate(auth)
        if role not in ("reader", "elder"):
            raise HTTPException(403)
        care = self.view(role)
        board = None
        if role == "reader":
            d = self.snapshot()
            now = int(self.clock())
            board = {k: d.get(k, 0) for k in ("id", "got", "fresh", "src")}
            board.update(
                s=d.get("s", -1),
                online=bool(d.get("live") and now - d.get("last", 0) <= 19),
                recent=0 <= now - d.get("first", 0) <= 1800,
            )
            care["cases"] = [
                {k: row[k] for k in ("event", "kind", "visit", "notifications", "seen")}
                for row in care["cases"]
            ]
        return {"care": care, "board": board}

    def add_incoming(self, data):
        other = "reader" if data["role"] == "elder" else "elder"
        data["incoming_id"] = self.ringing.get(other, "")
        data["incoming"] = bool(data["incoming_id"])

    async def updates(self, ws):
        if ws.scope["scheme"] != "wss":
            await ws.close(1008)
            return
        await ws.accept()
        try:
            auth = await asyncio.wait_for(ws.receive_text(), 5)
            previous, sent = None, 0.0
            while True:
                frame = await asyncio.to_thread(self.notice_snapshot, auth)
                self.add_incoming(frame["care"])
                if previous != frame or time.monotonic() - sent >= 10:
                    await asyncio.wait_for(ws.send_json(frame), 3)
                    previous, sent = frame, time.monotonic()
                try:
                    msg = await asyncio.wait_for(ws.receive(), 0.75)
                except TimeoutError:
                    continue
                if msg["type"] != "websocket.disconnect":
                    await ws.close(1008)
                return
        except HTTPException:
            await ws.close(1008)
        except (WebSocketDisconnect, RuntimeError):
            return
        except (TimeoutError, ValueError, OSError, sqlite3.Error, KeyError):
            await ws.close(1011)

    async def voice(self, ws):
        # Only the two consenting peers can exchange live PCM. No buffering on disk.
        if ws.scope["scheme"] != "wss":
            await ws.close(1008)
            return
        await ws.accept()
        role = other = None
        try:
            auth = await asyncio.wait_for(ws.receive_text(), 5)
            role = self.authenticate(auth)
            if role not in ("reader", "elder") or role in self.peers:
                await ws.close(1008)
                return
            other = "elder" if role == "reader" else "reader"
            expected = ws.headers.get("x-family-answer")
            if expected is not None and expected != self.ringing.get(other):
                await ws.close(1008)
                return
            self.peers[role] = ws
            peer = self.peers.get(other)
            if peer:
                self.ringing.clear()
            else:
                self.ringing[role] = secrets.token_hex(12)
            await ws.send_text("live" if peer else "waiting")
            if peer:
                await peer.send_text("live")
            start = window = time.monotonic()
            frames = 0
            while time.monotonic() - start < 300:
                data = await asyncio.wait_for(ws.receive_bytes(), 5)
                now = time.monotonic()
                if self.peers.get(role) is not ws or (
                    role in self.ringing and now - start >= 45
                ):
                    break
                if now - window >= 1:
                    window, frames = now, 0
                    if self.authenticate(auth) != role:
                        break
                frames += 1
                if frames > 64 or len(data) != 2048:
                    break
                peer = self.peers.get(other)
                if peer:
                    await asyncio.wait_for(peer.send_bytes(data), 2)
        except (
            WebSocketDisconnect,
            HTTPException,
            TimeoutError,
            RuntimeError,
            KeyError,
        ):
            pass
        finally:
            if self.peers.get(role) is ws:
                self.peers.pop(role)
                self.ringing.pop(role, None)
                peer = self.peers.pop(other, None)
                if peer:
                    try:
                        await peer.send_text("ended")
                        await peer.close()
                    except RuntimeError:
                        pass
            try:
                await ws.close()
            except (WebSocketDisconnect, RuntimeError):
                pass

    def router(self, hub=None):
        from contextlib import asynccontextmanager, suppress

        @asynccontextmanager
        async def lifespan(app):
            task = asyncio.create_task(self.run())
            try:
                yield
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task

        self.hub = hub
        router = APIRouter(prefix="/care", include_in_schema=False, lifespan=lifespan)

        def auth(req):
            if req.scope["scheme"] != "https":
                raise HTTPException(403)
            return self.authenticate(req.headers.get("authorization", ""))

        @router.get("/")
        def home(request: Request):
            if request.scope["scheme"] != "https":
                raise HTTPException(403)
            return HTMLResponse(
                Path(__file__).with_name("care.html").read_text("utf8"),
                headers={
                    "Cache-Control": "no-store",
                    "Referrer-Policy": "no-referrer",
                    "X-Frame-Options": "DENY",
                    "Permissions-Policy": "microphone=(self)",
                    "Content-Security-Policy": "default-src 'none'; connect-src 'self' wss:; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'",
                },
            )

        @router.get("/state")
        async def state(request: Request):
            from fastapi.responses import JSONResponse

            role = auth(request)
            if role == "bridge" and self.cfg.morning:
                a = self.morning()
                event = (
                    a.alert_id
                    if a and not a.resolved and a.status == "WAITING_ELDER_REPLY"
                    else ""
                )
                return JSONResponse(
                    {"event": event}, headers={"Cache-Control": "no-store"}
                )
            data = await asyncio.to_thread(self.view, role)
            if role in ("elder", "reader"):
                self.add_incoming(data)
            return JSONResponse(data, headers={"Cache-Control": "no-store"})

        @router.post("/answer")
        async def answer(
            request: Request,
            event: str,
            result: Literal["help", "safe", "unclear", "fault"],
        ):
            if auth(request) != "bridge" or not self.cfg.morning:
                raise HTTPException(403)
            a = self.morning()
            if not a or a.alert_id != event or a.resolved:
                raise HTTPException(409)
            if result == "fault":
                await self.hub.sensor_fault(a.user_id, [])
            elif result in ("help", "safe"):
                from baijiaan.schemas.models import ElderReplyRequest

                reply = ElderReplyRequest(
                    channel="xiaozhi_voice",
                    reply_text="我需要帮助" if result == "help" else "我没事",
                )
                res = await self.hub.handle_elder_reply(event, reply, a.user_id)
                if not res.get("ok"):
                    raise HTTPException(409)
                with closing(self.db()) as db, db:
                    if result == "help":
                        self.observe(db, "morning-" + event, 4, int(self.clock()))
                    elif res.get("is_safe"):
                        db.execute(
                            "UPDATE cases SET closed=1 WHERE event=? AND kind<>4",
                            ("morning-" + event,),
                        )
            return {"ok": True}

        @router.post("/act")
        async def act(request: Request, item: Action):
            role = auth(request)
            if (
                item.action == "resolve"
                and role == "reader"
                and item.event.startswith("morning-")
            ):
                a = self.morning()
                if a and not a.resolved and item.event == "morning-" + a.alert_id:
                    from baijiaan.schemas.models import ChildActionRequest

                    with closing(self.db()) as db:
                        row = db.execute(
                            "SELECT * FROM cases WHERE event=? AND closed=0",
                            (item.event,),
                        ).fetchone()
                    if not row or (
                        row["callback"] != "connected" and row["visit"] != "safe"
                    ):
                        raise HTTPException(409)
                    current = self.hub._alerts.get(a.user_id)
                    if (
                        not current
                        or current.alert_id != a.alert_id
                        or current.resolved
                    ):
                        raise HTTPException(409)
                    outcome = await self.hub.morning_child(
                        a.user_id,
                        current,
                        ChildActionRequest(action="callback_confirmed_safe"),
                    )
                    if not outcome.get("ok"):
                        raise HTTPException(409)
            return await asyncio.to_thread(self.act, role, item)

        @router.post("/decline")
        async def decline(request: Request, item: Decline):
            role = auth(request)
            if role not in ("reader", "elder") or self.ringing.get(role):
                raise HTTPException(403)
            other = "elder" if role == "reader" else "reader"
            if self.ringing.get(other) != item.call or other not in self.peers:
                raise HTTPException(409)
            self.ringing.pop(other)
            peer = self.peers.pop(other)
            with suppress(RuntimeError, WebSocketDisconnect, TimeoutError):
                await asyncio.wait_for(peer.send_text("declined"), 2)
                await peer.close()
            return {"ok": True}

        @router.websocket("/updates")
        async def updates(ws: WebSocket):
            await self.updates(ws)

        @router.websocket("/voice")
        async def voice(ws: WebSocket):
            await self.voice(ws)

        return router
