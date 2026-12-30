"""Opt-in same-origin publishing of a reviewed frontend build."""
from __future__ import annotations

import os
import stat
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse

from baijiaan.config import PROJECT_ROOT

_ENTRY = "/demo/"
_TYPES = {
    ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript",
    ".css": "text/css", ".png": "image/png", ".svg": "image/svg+xml",
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".ico": "image/x-icon",
    ".webp": "image/webp", ".avif": "image/avif", ".gif": "image/gif",
    ".woff": "font/woff", ".woff2": "font/woff2", ".ttf": "font/ttf",
    ".mp3": "audio/mpeg", ".wav": "audio/wav", ".ogg": "audio/ogg",
}
_HEADERS = {
    "Cache-Control": "no-cache",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), geolocation=(), microphone=(self)",
    "Content-Security-Policy": "object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
}

_PREVIEW = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>百家安 · 联调入口</title>
<style>
body{margin:0;background:#f5f7fc;color:#17294a;font:17px/1.7 system-ui,sans-serif}
main{max-width:33rem;margin:14vh auto;padding:0 1.5rem}
header{font-weight:700;color:#4b46ab} h1{font-size:1.7rem;line-height:1.4}
nav{display:flex;flex-wrap:wrap;gap:1.5rem}a{color:#3846ac;text-underline-offset:.25em}
</style>
<main><header>百家安 · 联调入口</header><h1>在线前端尚未发布</h1>
<p>发布后，从这里进入家庭守护演示。现在可以检查后端连接和前端发布状态。</p>
<nav><a href="/health">后端健康检查</a><a href="/api/v1/frontend/status">前端发布状态</a>
<a href="/docs">接口文档</a></nav></main></html>"""


def _release() -> Path | None:
    value = os.getenv("BAIJIAAN_FRONTEND_DIR", "").strip()
    if not value:
        return None
    folder = PROJECT_ROOT / value
    # Never expose the workspace or frontend/ itself. Require a dedicated build.
    parent = PROJECT_ROOT / "frontend"
    if not folder.is_relative_to(parent) or folder == parent:
        return None
    if any(p.startswith(".") for p in folder.relative_to(parent).parts):
        return None
    return folder


def _asset(root: Path | None, name: str) -> Path | None:
    if root is None or "\\" in name or ":" in name or "%" in name:
        return None
    parts = name.split("/")
    if any(not p or p.startswith(".") or p.endswith((" ", ".")) for p in parts):
        return None
    target = root.joinpath(*parts)
    if target.suffix.lower() not in _TYPES:
        return None
    try:
        # Reject links including those in parent directories, even within this release.
        current = PROJECT_ROOT
        for part in target.relative_to(PROJECT_ROOT).parts:
            current = current / part
            meta = current.lstat()
            if stat.S_ISLNK(meta.st_mode) or (
                getattr(meta, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            ):
                return None
        if stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1 and meta.st_size:
            return target
    except (OSError, ValueError):
        pass
    return None


def mount_frontend(app: FastAPI) -> None:
    """No files are published unless an explicit release has a valid index."""
    root = _release()

    @app.get("/api/v1/frontend/status")
    def frontend_status():
        ready = _asset(root, "index.html") is not None
        return {"ready": ready, "entry": _ENTRY, "state": "ready" if ready else "pending"}

    @app.api_route("/demo", methods=["GET", "HEAD"], include_in_schema=False)
    def demo_redirect():
        return RedirectResponse(_ENTRY)

    @app.api_route("/demo/{asset:path}", methods=["GET", "HEAD"], include_in_schema=False)
    def frontend_file(asset: str):
        index = _asset(root, "index.html")
        if not asset and not index:
            return HTMLResponse(_PREVIEW, headers=_HEADERS)
        target = _asset(root, asset) if asset and index else index
        if target is None:
            raise HTTPException(404, "Frontend file not found")
        headers = _HEADERS
        if root == PROJECT_ROOT / "frontend" / "stage":
            headers = {**_HEADERS, "X-Frame-Options": "SAMEORIGIN",
                       "Content-Security-Policy": _HEADERS["Content-Security-Policy"].replace(
                           "frame-ancestors 'none'", "frame-ancestors 'self'")}
        return FileResponse(target, media_type=_TYPES[target.suffix.lower()], headers=headers)
