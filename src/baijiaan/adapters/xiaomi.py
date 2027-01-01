"""Optional single-device Xiaomi notification. Never include invitation or event details."""

import hashlib
import os
import re

import httpx


def push_xiaomi(event: str, kind: str, transport=None) -> str:
    """Dispatch once. A success means provider acceptance, never delivery."""
    if kind not in {"help", "check", "urgent", "report", "fault"}:
        return "invalid"
    secret = os.getenv("BJA_MI_SECRET", "")
    device = os.getenv("BJA_MI_REG_ID", "")
    channel = os.getenv("BJA_MI_CHANNEL", "")
    if not (secret and device and channel):
        return "unconfigured"
    if not (
        re.fullmatch(r"[a-zA-Z0-9_+/:.=-]{8,512}", device)
        and re.fullmatch(r"[!-~]{8,256}", secret)
        and re.fullmatch(r"[a-zA-Z0-9_.-]{1,128}", channel)
    ):
        return "invalid"
    key = hashlib.sha256((event + "|" + kind).encode()).hexdigest()[:18]
    form = {
        "restricted_package_name": "cn.baijiaan.dialer.lab",
        "registration_id": device,
        "payload": "family-reminder",
        "title": "小安提醒",
        "description": (
            "家里有紧急求助，请立即联系本人。"
            if kind in {"help", "urgent"}
            else "有新的家庭提醒，请及时查看。"
        ),
        "time_to_live": "60000",
        "notify_id": str(int(key[:7], 16)),
        "extra.jobkey": "bj" + key,
        "extra.notify_effect": "1",
        "extra.channel_id": channel,
        "extra.notify_foreground": "1",
    }
    try:
        with httpx.Client(
            transport=transport, timeout=5, trust_env=False, follow_redirects=False
        ) as client:
            r = client.post(
                "https://api.xmpush.xiaomi.com/v3/message/regid",
                headers={"Authorization": "key=" + secret},
                data=form,
            )
        if r.status_code != 200:
            return "rejected"
        data = r.json()
        if not isinstance(data, dict):
            return "unknown"
        if (
            data.get("result") != "ok"
            or type(data.get("code")) is not int
            or data["code"] != 0
        ):
            return "rejected"
        return "accepted"
    except (httpx.HTTPError, ValueError, OSError):
        return "unknown"
