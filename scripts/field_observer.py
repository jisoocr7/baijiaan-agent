"""One local SOS from a stock RC18 speaker AP. No writes to the device."""
import argparse
import ipaddress
import json
import ssl
import time
from pathlib import Path

import httpx


def status(board):
    response = board.get("http://192.168.4.1/state").raise_for_status()
    d = response.json()
    limits = {"id": 2**32-1, "age": 2**32-1, "s": 7, "src": 3, "got": 1, "fresh": 1}
    if not isinstance(d, dict) or any(
        type(d.get(k)) is not int or not 0 <= d[k] <= upper for k, upper in limits.items()
    ):
        raise ValueError("主机状态格式不符")
    return d


def new_help(d, original):
    # A hardware button alarm remains valid even if radar is offline.
    return (d["id"] != original and d["s"] == 4 and d["src"] in (1, 3)
            and not d["got"] and d["age"] <= 5)


def observe(board, local, device, interval=0.5):
    initial = status(board)
    if initial["s"] == 4:
        raise ValueError("主机已有求助，停止测试")
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        time.sleep(interval)
        d = status(board)
        if new_help(d, initial["id"]):
            packet = {k: d[k] for k in ("id", "s", "src", "got", "fresh")}
            local.post("https://127.0.0.1:18447/link18/send", json=dict(packet, live=1),
                       headers={"Authorization": "Bearer " + device}).raise_for_status()
            return "submitted"
    return "timeout"


def run(folder, address):
    network = ipaddress.IPv4Network("192.168.4.0/24")
    source = ipaddress.IPv4Address(address)
    if source not in network or not 2 <= int(source) % 256 <= 254:
        raise ValueError("需指定已连接小安热点的本地网卡地址")
    if (folder / "endpoint").read_text().strip() != "192.168.137.1":
        raise ValueError("只支持独立的电脑热点联测目录")
    roles = json.loads((folder / "current.private").read_text())
    ctx = ssl.create_default_context(cafile=str(folder / "local.pem"))
    transport = httpx.HTTPTransport(local_address=str(source), trust_env=False)
    with httpx.Client(transport=transport, timeout=2, trust_env=False) as board, \
            httpx.Client(verify=ctx, timeout=4, trust_env=False) as local:
        if roles["code"]:
            raise ValueError("请先完成手机配对")
        state = local.get("https://127.0.0.1:18447/link18/state",
                          headers={"Authorization":"Bearer "+roles["reader"]}).raise_for_status().json()
        if state.get("s") == 4 and not state.get("got"):
            raise ValueError("联测端有未读求助")
        print("等待一次新求助，最多 60 秒")
        result = observe(board, local, roles["device"])
        print("隔离服务已受理，手机显示和家属已读需单独核对" if result == "submitted" else "未收到新求助")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("address")
    args = parser.parse_args()
    if input("已隔离外部上报并获准联测后，输入「只读联测」启动：").strip() == "只读联测":
        try:
            run(args.folder, args.address)
        except (ValueError, OSError, httpx.HTTPError, KeyError) as exc:
            raise SystemExit("未验证送达，请人工核实。"+type(exc).__name__) from None
