"""Offline emulator only: observe 5, 15, 30, 60 minutes with no ADB reverse."""
import argparse
import json
import re
import secrets
import ssl
import subprocess
import time
from pathlib import Path

import httpx


def count(lines, key):
    # "not-listed-11" must never count as a visible entry in the system tray.
    pattern = re.compile(r"\bBJAUsb\s*:\s+" + re.escape(key) + r"(?:\s|$)")
    return sum(bool(pattern.search(line)) for line in lines)


def run(root, adb):
    if (root / "endpoint").read_text() != "10.0.2.2":
        raise SystemExit("emulator only")
    roles = json.loads((root / "current.private").read_text())
    def shell(*args):
        return subprocess.check_output([adb, "-s", "emulator-5580", "shell", *args],
                                       timeout=15, encoding="utf8", errors="replace")
    def trace():
        return shell("logcat", "-d", "-s", "BJAUsb:I").splitlines()
    def auth(role):
        return {"Authorization": "Bearer " + roles[role]}
    def asleep():
        return "mWakefulness=Asleep" in shell("dumpsys", "power")
    reverse = subprocess.check_output([adb, "-s", "emulator-5580", "reverse", "--list"],
                                      timeout=15, encoding="utf8")
    if shell("getprop", "ro.kernel.qemu").strip() != "1" or reverse.strip():
        raise SystemExit("requires the isolated emulator without reverse forwarding")
    if not asleep() or "package:cn.baijiaan.dialer.lab.field" not in shell("pm", "list", "packages").splitlines():
        raise SystemExit("emulator must be paired and asleep")
    start = time.monotonic()
    with httpx.Client(base_url="https://127.0.0.1:18446/link18/",
                      verify=ssl.create_default_context(cafile=str(root / "local.pem")),
                      trust_env=False, timeout=5) as c:
        print("START", time.strftime("%H:%M:%S"), flush=True)
        failures = []
        for minute in (5, 15, 30, 60):
            time.sleep(max(0, start+minute*60-time.monotonic()))
            before = trace()
            off = asleep()
            event = dict(id=secrets.randbits(30), s=4, src=1, live=1, fresh=1, got=0)
            t = time.monotonic()
            c.post("send", headers=auth("device"), json=event).raise_for_status()
            time.sleep(6)
            lines = trace()
            delta = {tag: count(lines,tag)-count(before,tag) for tag in
                     ("posted-11 asleep","listed-11","sos-playing","sos-vibration-request")}
            ok = off and all(v == 1 for v in delta.values())
            print(minute, time.strftime("%H:%M:%S"), "sleep",off, delta,
                  "observed seconds",round(time.monotonic()-t,1),"PASS" if ok else "FAIL",flush=True)
            if not ok:
                failures.append(minute)
            (root / f"emulator-{minute}.log").write_text("\n".join(lines),encoding="utf8")
            c.post("seen",headers=auth("reader"),json={"id":event["id"],"s":4}).raise_for_status()
            if not asleep():
                shell("input", "keyevent", "223")
        if failures:
            raise SystemExit(f"failed checkpoints {failures}")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("adb", type=Path)
    args=p.parse_args()
    run(args.root, args.adb)
