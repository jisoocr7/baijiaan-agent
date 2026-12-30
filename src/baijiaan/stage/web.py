"""Per-browser stage. No serial devices or invites from the real household."""
import asyncio
import secrets
import time
from urllib.parse import urlsplit

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .controller15 import Controller, Conflict
from .house15 import House15


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(max_length=36)
    who: str = Field(pattern="^(elder|child|home|neighbor)$")
    person: str = Field(default="", pattern="^(li|zhang|wang|chen)?$")
    rev: int
    run: str = Field(max_length=32)
    reply: str = Field(default="", max_length=160)


def mount_stage(app):
    rooms = {}
    lock = asyncio.Lock()
    cookie = "bja_stage"

    def check(req):
        origin = req.headers.get("origin")
        if req.headers.get("sec-fetch-site") == "cross-site" or (
            origin and (urlsplit(origin).netloc != req.url.netloc or urlsplit(origin).scheme != req.url.scheme)
        ):
            raise HTTPException(403)
        if req.method == "POST" and not origin:
            raise HTTPException(403)

    @app.middleware("http")
    async def stage_session(req: Request, call_next):
        response = await call_next(req)
        if (req.url.path.startswith("/demo/") and response.status_code == 200
                and response.headers.get("content-type", "").startswith("text/html")):
            response.headers["Cache-Control"] = "private, no-store"
            if req.cookies.get(cookie) not in rooms:
                async with lock:
                    now = time.monotonic()
                    for key, (stamp, ctl) in list(rooms.items()):
                        if now - stamp > 7200:
                            del rooms[key]
                            if ctl:
                                await ctl.close()
                    if len(rooms) >= 128:
                        return JSONResponse({"message": "体验人数已满"}, 429)
                    key = secrets.token_hex(24)
                    rooms[key] = (now, None)
                    response.set_cookie(cookie, key, httponly=True, samesite="strict",
                                        secure=req.url.scheme == "https")
        return response

    async def current(req):
        check(req)
        key = req.cookies.get(cookie)
        async with lock:
            if key not in rooms:
                raise HTTPException(409, "请重新打开体验页")
            stamp, ctl = rooms[key]
            if time.monotonic() - stamp > 7200:
                del rooms[key]
                if ctl:
                    await ctl.close()
                raise HTTPException(409, "请重新打开体验页")
            if ctl is None:
                ctl = Controller(House15(app))
                try:
                    await ctl.start()
                except BaseException:
                    await ctl.close()
                    raise
            rooms[key] = (time.monotonic(), ctl)
            return ctl

    def view(ctl):
        return JSONResponse(ctl.view(), headers={"Cache-Control": "no-store"})

    @app.get("/link/state", include_in_schema=False)
    async def state(request: Request, run: str = "", seq: int = -1):
        ctl = await current(request)
        if run == ctl.run and seq == ctl.seq:
            try:
                await asyncio.wait_for(ctl.changed.wait(), 16)
            except asyncio.TimeoutError:
                pass
        return view(ctl)

    @app.post("/link/step", include_in_schema=False)
    async def step(request: Request, body: Step):
        ctl = await current(request)
        if body.run != ctl.run:
            return JSONResponse({"message": "请刷新当前家庭状态"}, 409)
        try:
            await ctl.action(body.id, body.who, body.person, body.reply, body.rev)
        except Conflict as exc:
            return JSONResponse({"message": str(exc)}, 409)
        except Exception:
            return JSONResponse({"message": "后端未确认，请检查家庭状态"}, 409)
        return view(ctl)

    async def close():
        for _, ctl in rooms.values():
            if ctl:
                await ctl.close()
        rooms.clear()
    return close
