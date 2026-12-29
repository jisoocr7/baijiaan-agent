"""A single, short-lived operator grant for an isolated competition room."""

from __future__ import annotations

import asyncio
import hmac
import re
import time
from collections import Counter
from urllib.parse import unquote, urlsplit

from fastapi import HTTPException

from baijiaan.adapters.competition import CompetitionNotifier


def protected(request):
    if request.scope.get("scheme") in ("https", "wss"):
        return True
    loopback = {"127.0.0.1", "::1"}
    return (
        request.client is not None
        and request.client.host in loopback
        and request.url.hostname in loopback | {"localhost"}
    )


class Competition:
    ttl = 900

    def __init__(self, cfg, broadcast, silent, *, transport=None):
        self._broadcast = broadcast
        self._silent = silent
        url = cfg.competition_webhook.strip()
        operator = cfg.competition_operator
        family_path = unquote(
            cfg.feishu_webhook_url.strip().split("?", 1)[0].split("#", 1)[0]
        )
        self.configured = bool(
            re.fullmatch(
                r"https://open\.feishu\.cn/open-apis/bot/v2/hook/[a-zA-Z0-9_-]{16,128}",
                url,
            )
            and not family_path.rstrip("/")
            .casefold()
            .endswith(urlsplit(url).path.casefold())
            and re.fullmatch(r"[!-~]{32,256}", operator)
            and operator not in (cfg.api_token, cfg.llm_api_key, cfg.ha_access_token)
        )
        self._operator = operator.encode() if self.configured else b""
        self._live = CompetitionNotifier(
            url if self.configured else "",
            on_update=self.receipt,
            transport=transport,
            can_send=self.enabled,
        )
        self._quiet = CompetitionNotifier("")
        self._uid = None
        self._deadline = self._expires = 0
        self._timer = None
        self._plaintext = set()
        self.busy = Counter()

    def enabled(self, uid):
        return self._uid == uid and time.monotonic() < self._deadline

    def check_channel(self, request, uid):
        if not protected(request):
            if self.enabled(uid):
                raise HTTPException(403, "Protected competition channel required")
            self._plaintext.add(uid)

    def status(self, uid):
        enabled = self.enabled(uid)
        return {
            "silent": not enabled,
            "competition": {
                "configured": self.configured,
                "enabled": enabled,
                "expires_at": self._expires if enabled else None,
                # The operator needs the public channel alias before opting in.
                # The actual chat name, URL and authorization stay server-side.
                "group_label": "比赛测试群" if self.configured else None,
            },
        }

    def latest(self, uid, aid=None):
        live = self._live.latest(uid, aid)
        quiet = self._quiet.latest(uid, aid)
        if quiet and (not live or quiet["updated_at"] > live["updated_at"]):
            return dict(quiet, reason="silent")
        return live

    def clear(self, uid, *, forget=False):
        self._live.clear(uid)
        self._quiet.clear(uid)
        if forget:
            self._plaintext.discard(uid)

    async def receipt(self, uid, receipt):
        await self._broadcast(uid, {"kind": "notification", "notification": receipt})

    async def notify(self, alert, voice_prompt=""):
        if self.enabled(alert.user_id):
            return await self._live.notify(alert)
        await self._silent.notify(alert, "")
        return await self._quiet.notify(alert)

    async def frame(self, uid, message):
        sender = self._live if self.enabled(uid) else self._quiet
        await self._broadcast(uid, message)
        await sender.handle_frame(uid, message["kind"], message)

    def close(self):
        if self._timer:
            self._timer.cancel()
        self._uid = self._timer = None

    async def _expire(self, uid):
        await asyncio.sleep(self.ttl)
        if self._uid == uid:
            self._timer = self._uid = None
            await self._broadcast(uid, {"kind": "competition", **self.status(uid)})

    async def switch(self, request, uid, activate, *, pending):
        if not protected(request):
            raise HTTPException(403, "Use HTTPS or loopback")
        if not self.configured:
            raise HTTPException(503, "Competition channel unavailable")
        supplied = request.headers.get("X-BaiJiaAn-Operator", "").encode()
        if not hmac.compare_digest(self._operator, supplied):
            raise HTTPException(403, "Operator authorization required")
        if request.query_params or await request.body():
            raise HTTPException(400, "No parameters accepted")
        if self._uid and self.enabled(self._uid) and uid != self._uid:
            raise HTTPException(409, "Another room is active")
        if activate:
            if self.enabled(uid):
                return self.status(uid)  # Retries never renew the lease.
            if uid in self._plaintext or pending or self.busy[uid]:
                raise HTTPException(
                    409, "Use a fresh protected room without a pending case"
                )
            self.close()
            self.clear(uid)
            self._uid = uid
            self._deadline = time.monotonic() + self.ttl
            self._expires = time.time() + self.ttl
            self._timer = asyncio.create_task(self._expire(uid))
        elif uid == self._uid:
            self.close()
        status = self.status(uid)
        await self._broadcast(uid, {"kind": "competition", **status})
        return status
