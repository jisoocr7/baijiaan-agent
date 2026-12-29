"""Single-home access policy and isolated, silent public demonstration sessions."""

import hashlib
import re
import secrets

from fastapi import HTTPException
from starlette.responses import JSONResponse

HOME = "elder_001"
DEMO_HEADER = "X-BaiJiaAn-Demo"
TOKEN_HEADER = "X-BaiJiaAn-Token"
LOCAL_ORIGIN = r"https?://(?:localhost|127\.0\.0\.1)(?::[0-9]{1,5})?"


class BoundedRequests:
    """Bound actual bytes, including streamed request bodies, before JSON decoding."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in ("POST", "PUT", "PATCH"):
            return await self.app(scope, receive, send)
        # Only the dedicated multipart route may exceed the JSON limit.
        limit = 65536
        if scope["path"] == "/api/v1/media/audio" and scope["method"] == "POST":
            limit += 10 * 1024 * 1024
        data = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(data) + len(chunk) > limit:
                return await JSONResponse({"detail": "Request too large"}, 413)(scope, receive, send)
            data.extend(chunk)
            if not message.get("more_body"):
                break
        pending = True

        async def replay():
            nonlocal pending
            if pending:
                pending = False
                return {"type": "http.request", "body": bytes(data), "more_body": False}
            return await receive()

        return await self.app(scope, replay, send)


def permitted_origin(origin, host):
    if not origin or re.fullmatch(LOCAL_ORIGIN, origin):
        return True
    return origin in ("https://" + host, "http://" + host)


def household(request, requested, cfg, *, demo_only=False, demo_key=None):
    token = request.headers.get(TOKEN_HEADER)
    key = request.headers.get(DEMO_HEADER) if demo_key is None else demo_key
    if token is not None:
        if (
            key is not None
            or not cfg.api_token
            or not secrets.compare_digest(token.encode(), cfg.api_token.encode())
        ):
            raise HTTPException(401, "Invalid credentials")
        if requested != HOME or demo_only:
            raise HTTPException(403, "Restricted household or action")
        return HOME
    if not key or not re.fullmatch(r"[0-9a-f]{32}", key):
        raise HTTPException(401, "Session required")
    uid = "verify_" + hashlib.sha256(key.encode()).hexdigest()[:32]
    if requested not in (HOME, uid):
        raise HTTPException(403, "Restricted household")
    return uid
