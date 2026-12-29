"""Bounded voice attachments for the two participants in a family conversation."""

import asyncio
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

from fastapi import File, Form, HTTPException, Request, Response, UploadFile

from .member_data import FAMILY, ensure, new

LIMIT = 10 * 1024 * 1024


def inspect_audio(blob):
    # Derive time from decoded audio frames, not client or container duration.
    if blob.startswith(b"\x1a\x45\xdf\xa3") and b"webm" in blob[:128]:
        mime, codec, demux = "audio/webm", "opus", "matroska"
    elif blob[4:8] == b"ftyp":
        mime, codec, demux = "audio/mp4", "aac", "mov"
    else:
        raise HTTPException(415, "仅接受 WebM/Opus 或 MP4/AAC")
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "clip"
        f.write_bytes(blob)
        try:
            probe = subprocess.run(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-protocol_whitelist",
                    "file",
                    "-f",
                    demux,
                    "-read_intervals",
                    "%+62",
                    "-show_entries",
                    "stream=codec_name,codec_type,sample_rate:frame=nb_samples",
                    "-of",
                    "json",
                    str(f),
                ],
                capture_output=True,
                stdin=subprocess.DEVNULL,
                timeout=8,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            ensure(probe.returncode == 0 and not probe.stderr, 415, "语音文件无效")
            info = json.loads(probe.stdout)
            (stream,) = info["streams"]
            ensure(
                stream["codec_type"] == "audio" and stream["codec_name"] == codec, 415, "编码格式不支持"
            )
            ms = round(
                1000 * sum(int(x["nb_samples"]) for x in info["frames"]) / int(stream["sample_rate"])
            )
            ensure(0 < ms <= 60000, 413, "语音须在 60 秒以内")
            return mime, ms
        except FileNotFoundError:
            raise HTTPException(503, "语音校验服务尚未安装") from None
        except (KeyError, ValueError, ZeroDivisionError, subprocess.TimeoutExpired):
            raise HTTPException(415, "语音文件无效") from None


def install_audio(api, service):
    slots = asyncio.Semaphore(2)

    @api.post("/media/audio", status_code=201)
    async def upload(
        request: Request,
        response: Response,
        file: UploadFile = File(...),
        conversation_id: str = Form(...),
        client_upload_id: str = Form(..., min_length=1, max_length=80),
        duration_ms: int = Form(..., ge=1, le=60000),
    ):
        m = service.access(request, cid=FAMILY)
        ensure(conversation_id == FAMILY, 403, "仅支持亲情留言")
        service.rate(request)
        ensure(not slots.locked(), 429, "正在校验其他语音，请稍后重试")
        async with slots:
            data = await file.read(LIMIT + 1)
            ensure(len(data) <= LIMIT, 413, "语音上限 10 MB")
            sig = hashlib.sha256(data).hexdigest()
            store = service.data
            db = store.db

            def previous():
                row = db.execute(
                    "SELECT signature,meta FROM clips WHERE uid=? AND who=? AND upload=?",
                    (m.uid, m.who, client_upload_id),
                ).fetchone()
                if row:
                    ensure(row[0] == sig)
                    response.status_code = 200
                    return json.loads(row[1])

            old = previous()
            if old:
                return old
            mime, ms = await asyncio.to_thread(inspect_audio, data)
            service.access(request, cid=FAMILY)
            old = previous()
            if old:
                return old
            info = dict(media_id=new("aud"), mime=mime, duration_ms=ms, bytes=len(data), status="ready")
            with db:
                used, total = db.execute(
                    "SELECT sum(CASE WHEN uid=? THEN length(audio) ELSE 0 END),"
                    "sum(length(audio)) FROM clips",
                    (m.uid,),
                ).fetchone()
                ensure(
                    (used or 0) + len(data) <= 5 * LIMIT and (total or 0) + len(data) <= 50 * LIMIT,
                    429,
                    "演示语音额度不足",
                )
                db.execute(
                    "INSERT INTO clips(uid,media,who,upload,signature,meta,audio) VALUES(?,?,?,?,?,?,?)",
                    (m.uid, info["media_id"], m.who, client_upload_id, sig, json.dumps(info), data),
                )
            return info

    @api.get("/media/{media_id}/content")
    async def content(request: Request, media_id: str):
        m = service.access(request, cid=FAMILY)
        store = service.data
        row = store.db.execute(
            "SELECT meta,audio FROM clips WHERE uid=? AND media=? AND seq>?",
            (m.uid, media_id, store.cleared(m.uid, m.who)),
        ).fetchone()
        ensure(row, 404, "语音不可用")
        meta, blob = json.loads(row[0]), row[1]
        size = len(blob)
        headers = {"Accept-Ranges": "bytes", "X-Content-Type-Options": "nosniff"}
        code = 200
        if "range" in request.headers:
            match = re.fullmatch(r"bytes=(\d{0,10})-(\d{0,10})", request.headers["range"])
            ensure(match and any(match.groups()), 416, "无效范围")
            x, y = match.groups()
            lo = int(x) if x else max(0, size - int(y))
            hi = min(int(y), size - 1) if x and y else size - 1
            ensure(lo <= hi, 416, "无效范围")
            headers["Content-Range"] = f"bytes {lo}-{hi}/{size}"
            code = 206
            blob = blob[lo : hi + 1]
        return Response(blob, media_type=meta["mime"], status_code=code, headers=headers)
