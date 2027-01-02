"""Single-session USB audio bridge for a dedicated voice18 bench board only."""
import argparse
import asyncio
import json
import secrets
import ssl
import struct
import time
import zlib
from pathlib import Path

import httpx
import websockets

SIZE = 2048
SILENCE = bytes(SIZE)


def encode(pcm):
    if len(pcm) != SIZE:
        raise ValueError("音频帧长度错误")
    return b"BJAU" + pcm + struct.pack("<I", zlib.crc32(pcm))


def read_audio(port):
    head = port.read(4)
    if head == b"BJA1" and port.read(6) == b"8 END\n":
        return None
    if head != b"BJAU":
        raise IOError("未收到音频帧")
    body = port.read(SIZE + 4)
    if len(body) != SIZE + 4 or encode(body[:SIZE])[4:] != body:
        raise IOError("音频帧不完整")
    return body[:SIZE]


def write(port, packet):
    if port.write(packet) != len(packet):
        raise IOError("串口未完成发送")


def ready(port):
    write(port, b"\nBJA18 INFO\n")
    if port.readline() != b"BJA18 READY\n":
        raise IOError("没有识别到 voice18 专用测试板")


async def duplex(port, ws):
    async def upload():
        while True:
            frame = await asyncio.to_thread(read_audio, port)
            if frame is None:
                return
            await asyncio.wait_for(ws.send(frame), 1)

    async def download():
        while True:
            block = await asyncio.wait_for(ws.recv(), 1.5)
            if block == "ended":
                return
            if not isinstance(block, bytes):
                raise ValueError("通话中断")
            write(port, encode(block))

    write(port, b"BJA18 START\n")
    tasks = []
    try:
        if await asyncio.to_thread(port.readline) != b"BJA18 LIVE\n":
            raise IOError("设备未能启动音频")
        tasks = [asyncio.create_task(f()) for f in (upload, download)]
        done, _ = await asyncio.wait(tasks, timeout=300, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        write(port, b"STOP")


async def voice(port, base, ctx, elder, answer=None):
    headers = {"x-family-answer": answer} if answer else {}
    async with websockets.connect(base.replace("https:", "wss:") + "care/voice",
                                  additional_headers=headers, ssl=ctx, proxy=None,
                                  open_timeout=5, close_timeout=2, max_size=4096,
                                  compression=None) as ws:
        await ws.send("Bearer " + elder)
        state = await asyncio.wait_for(ws.recv(), 4)
        limit = time.monotonic() + 45
        while state == "waiting" and not answer and time.monotonic() < limit:
            await ws.send(SILENCE)
            try:
                state = await asyncio.wait_for(ws.recv(), 1)
            except asyncio.TimeoutError:
                continue
        if state != "live":
            return False
        await duplex(port, ws)
        return True


def notify(port, client, device, timeout=90, interval=2):
    packet = dict(id=secrets.randbits(31), s=4, src=1, live=1, fresh=1, got=0)
    deadline = time.monotonic() + timeout
    delivered = False
    try:
        while time.monotonic() < deadline:
            result = client.post("send", headers={"Authorization":"Bearer "+device},
                                 json=packet).raise_for_status()
            if packet["got"] == 1:
                delivered = result.text.strip() == "1"
                break
            if result.text.strip() == "1":
                packet["got"] = 1
            else:
                time.sleep(interval)
    finally:
        write(port, b"BJA18 SEEN\n" if delivered else b"BJA18 FAIL\n")
    return delivered


def run(folder, name, serial_number, mode):
    from serial import Serial
    from serial.tools.list_ports import comports

    if not serial_number or not any(p.device == name and p.serial_number == serial_number and
                                    (p.vid,p.pid)==(0x303A,0x1001) for p in comports()):
        raise ValueError("未匹配指定的专用测试板")
    roles = json.loads((folder / "current.private").read_text())
    local = (folder / "endpoint").read_text() == "10.0.2.2"
    base = "https://127.0.0.1:%d/link18/" % (18446 if local else 18447)
    ctx = ssl.create_default_context(cafile=str(folder / "local.pem"))
    with httpx.Client(base_url=base, verify=ctx, trust_env=False, timeout=4) as client:
        with Serial(None,115200,timeout=0.75,write_timeout=0.35) as port:
            port.port = name
            port.dtr = port.rts = False
            port.open()
            port.reset_input_buffer()
            ready(port)
            if mode == "sos":
                print("等待板端按键，最多 60 秒")
                deadline = time.monotonic()+60
                while time.monotonic() < deadline:
                    if port.readline() == b"BJA18 SOS\n":
                        print("家属已读" if notify(port, client, roles["device"]) else "未收到回执")
                        break
                return
            answer = None
            if mode == "answer":
                state = client.get("care/state", headers={
                    "Authorization":"Bearer "+roles["elder"]}).raise_for_status().json()
                if not state.get("incoming") or not state.get("incoming_id"):
                    raise ValueError("当前没有来电")
                answer = state["incoming_id"]
            action = "接听" if answer else "呼叫"
            if input("双方接通后将开启板端麦克风。输入「"+action+"」确认：").strip()!=action:
                return
            ready(port)
            ok = asyncio.run(voice(port, base, ctx, roles["elder"], answer))
            print("通话已结束" if ok else "未接通")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("port")
    parser.add_argument("serial")
    parser.add_argument("mode",choices=["sos","call","answer"])
    args=parser.parse_args()
    try:
        run(args.folder,args.port,args.serial,args.mode)
    except (OSError, ValueError, httpx.HTTPError, websockets.WebSocketException) as exc:
        raise SystemExit("联测中止，未确认的求助请人工核实。"+type(exc).__name__) from None
