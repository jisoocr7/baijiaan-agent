"""One authenticated morning drill, on a selected USB-connected RC18. Never flashes or resets."""

import argparse
import os
import re
import time

import httpx


def ask(link, timeout=32):
    limit = time.monotonic() + timeout
    sent = False
    started = False
    link.write(b"BJA17 INFO\n")
    while time.monotonic() < limit:
        line = link.readline().decode("ascii", "replace").split(r"\n")[-1].strip()
        if not sent and line.startswith("BJA17 STATUS "):
            if " result=4 " in line:
                return "help"
            if not (
                re.search(r"voice=[1-9]\d* ", line)
                and " mode=0 " in line
                and " result=0 " in line
            ):
                return "fault"
            link.write(b"BJA17 TEST\n")
            sent = True
        if sent and line == "BJA17 ASK":
            started = True
        if started:
            found = re.match(r"BJA17 END result=([3456]) ", line)
            if found:
                return {"3": "safe", "4": "help", "5": "unclear", "6": "fault"}[
                    found[1]
                ]
    return "fault"


def run(port, serial_id, base):
    from serial import Serial
    from serial.tools.list_ports import comports

    if not re.fullmatch(r"https://[\w.-]+(?::\d+)?/link18/care/", base):
        raise ValueError("需要家庭服务的 HTTPS 地址")
    if not any(
        p.device == port
        and (p.vid, p.pid) == (0x303A, 0x1001)
        and p.serial_number
        and p.serial_number == serial_id
        for p in comports()
    ):
        raise ValueError("未匹配指定主机")
    with httpx.Client(
        base_url=base,
        headers={"Authorization": "Bearer " + os.environ["BJA_BRIDGE"]},
        timeout=8,
        trust_env=False,
    ) as client:
        while True:
            event = client.get("state").raise_for_status().json()["event"]
            if event:
                break
            time.sleep(5)
        with Serial(None, 115200, timeout=0.32, write_timeout=2) as link:
            link.port = port
            link.dtr = link.rts = False
            link.open()
            result = ask(link)
        client.post(
            "answer", params={"event": event, "result": result}
        ).raise_for_status()
        print("问安结果已提交")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("port")
    parser.add_argument("serial_id")
    parser.add_argument("base")
    params = parser.parse_args()
    run(params.port, params.serial_id, params.base)
