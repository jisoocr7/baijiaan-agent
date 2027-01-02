"""Opt-in RC18 status channel. Audio is confined to the separate care extension."""
import hashlib
import json
import sqlite3
import time
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, ConfigDict, Field


class Seen(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: int = Field(ge=0, le=4294967295)


class Receipt(Seen):
    s: Literal[4, 5] | None = None


class Update(Seen):
    s: int = Field(ge=0, le=7)
    src: int = Field(ge=0, le=3)
    got: int = Field(ge=0, le=1)
    fresh: int = Field(ge=0, le=1)
    live: int = Field(ge=0, le=1)


def family_router(directory: Path, hub=None) -> APIRouter:
    router = APIRouter(prefix="/link18", include_in_schema=False)
    headers = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
               "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
               "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"}

    def authorize(req: Request, role: Literal["device", "reader"]):
        if req.scope.get("scheme") != "https":
            raise HTTPException(403, "HTTPS required")
        auth = req.headers.get("authorization", "")
        if not auth.startswith("Bearer ") or len(auth) != 55:
            raise HTTPException(401)
        digest = hashlib.sha256(auth[7:].encode()).hexdigest()
        entry = json.loads((directory/"sessions.json").read_text("utf8")).get(digest)
        if not entry or entry[0] != role or entry[2] <= time.time():
            raise HTTPException(403)
        return entry[1]

    def store(room, item=None, seen=None):
        now = int(time.time())
        db = sqlite3.connect(directory/"status.sqlite3", timeout=3)
        try:
            db.execute("BEGIN IMMEDIATE" if item or seen is not None else "BEGIN")
            db.execute("CREATE TABLE IF NOT EXISTS rooms(room INTEGER PRIMARY KEY, data TEXT)")
            row = db.execute("SELECT data FROM rooms WHERE room=?", (room,)).fetchone()
            d = json.loads(row[0]) if row else {}
            new_event = item is not None and item.id != d.get("id")
            was_read = bool(d.get("got"))
            if item:
                if new_event:
                    if item.id in d.get("retired", []):
                        raise HTTPException(409, "previous event")
                    if d.get("s") == 4 and not d["got"] and item.s != 4:
                        raise HTTPException(409, "pending help")
                    retired = ([d["id"]] + d.get("retired", []))[:32] if d else []
                    d = dict(id=item.id, s=0, got=0, board=0, first=now, retired=retired)
                if d["s"] == 4 and item.s != 4:
                    raise HTTPException(409)
                if d["s"] in (3, 5, 6) and item.s not in (d["s"], 4):
                    raise HTTPException(409)
                if d["s"] in (3, 5, 6) and item.s == 4:
                    # An old read receipt is not a confirmation of the new SOS.
                    d.update(got=0, board=0, first=now, escalated=True)
                echo = item.got if not d.get("escalated") or d["got"] else 0
                d.update(s=item.s, src=item.src, fresh=item.fresh, live=item.live, last=now,
                         board=max(d["board"], echo), got=max(d["got"], echo))
            if seen is not None:
                if (seen.id != d.get("id") or d.get("s") not in (4, 5)
                        or (seen.s is not None and seen.s != d["s"])
                        or (d.get("escalated") and seen.s is None)):
                    raise HTTPException(409, "refresh")
                d["got"] = 1
            if item or seen is not None:
                # Keep acknowledgements independent of the most recent board frame.
                # A restarted reader must not re-announce an earlier open case.
                if new_event or (d["got"] and not was_read):
                    db.execute("""CREATE TABLE IF NOT EXISTS board_receipts(
                        room INTEGER, event_id INTEGER, kind INTEGER,
                        PRIMARY KEY(room, event_id))""")
                    if d["got"] and d["s"] in (4, 5):
                        db.execute("INSERT OR REPLACE INTO board_receipts VALUES(?,?,?)",
                                   (room, d["id"], d["s"]))
                    else:
                        db.execute("DELETE FROM board_receipts WHERE room=? AND event_id=?", (room, d["id"]))
                db.execute("INSERT OR REPLACE INTO rooms VALUES(?,?)", (room, json.dumps(d)))
            db.commit()
        finally:
            db.close()
        if not d:
            return {"online": False, "s": -1}
        d.pop("retired", None)
        d.pop("escalated", None)
        d["online"] = bool(d.pop("live") and now-d["last"] <= 19)
        d["age"] = max(0, now-d.pop("first"))
        return d

    @router.get("/")
    def family(request: Request):
        if request.scope.get("scheme") != "https":
            raise HTTPException(403)
        page = directory / "family.html"
        if not page.is_file():
            page = Path(__file__).with_name("remote_family.html")
        return HTMLResponse(page.read_text("utf8"), headers=headers)

    @router.post("/send")
    def receive(request: Request, item: Update):
        d = store(authorize(request, "device"), item=item)
        return PlainTextResponse(str(d["got"])+"\n", headers=headers)

    @router.get("/state")
    def read(request: Request):
        return JSONResponse(store(authorize(request, "reader")), headers=headers)

    @router.post("/seen")
    def confirm(request: Request, item: Receipt):
        return JSONResponse(store(authorize(request, "reader"), seen=item), headers=headers)

    config = directory / "care.json"
    if config.is_file():
        from .care import Care, Policy
        try:
            care = Care(directory, Policy.model_validate_json(config.read_bytes()))
            router.include_router(care.router(hub))
        except (ValueError, OSError, sqlite3.Error):
            import logging
            logging.getLogger(__name__).error("Family contact extension disabled. Check local configuration.")
    return router
