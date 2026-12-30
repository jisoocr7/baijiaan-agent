"""Create a fresh isolated contact directory and expiring, role-specific private invites."""

import argparse
import hashlib
import json
import os
import re
import secrets
import time
from pathlib import Path


def prepare(base: Path, origin: str, room: int, minutes: int):
    if not re.fullmatch(r"https://[a-zA-Z0-9.-]+(:[0-9]{1,5})?", origin):
        raise ValueError("请使用 HTTPS 源地址，不带路径")
    if room < 0 or not 1 <= minutes <= 720:
        raise ValueError("家庭编号或有效期不正确")
    base.mkdir(mode=0o700, parents=True, exist_ok=False)
    directory = base / ".rc18"
    directory.mkdir(mode=0o700)
    expires = int(time.time()) + 60 * minutes
    sessions = {}
    for role in ("reader", "elder", "helper", "dialer", "bridge", "device"):
        key = secrets.token_hex(24)
        sessions[hashlib.sha256(key.encode()).hexdigest()] = [role, room, expires]
        value = key if role in ("device", "bridge") else origin + "/link18/care/#" + key
        fd = os.open(
            directory / (role + ".private"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600
        )
        with os.fdopen(fd, "w", encoding="ascii") as f:
            f.write(value)
    (directory / "sessions.json").write_text(json.dumps(sessions), encoding="utf8")
    (directory / "care.json").write_text(json.dumps({"room": room}), encoding="utf8")
    return directory


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    p.add_argument("origin")
    p.add_argument("--room", type=int, default=1)
    p.add_argument("--minutes", type=int, default=60)
    args = p.parse_args()
    prepare(args.directory, args.origin, args.room, args.minutes)
    print("已创建独立家庭，拨号、串口和外部消息默认关闭。请妥善保管私有邀请。")
