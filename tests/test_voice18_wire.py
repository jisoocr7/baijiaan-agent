"""Exercise the actual S3 bridge against a temporary TLS server and two roles."""
import asyncio
import json
import queue
import socket
import ssl
import struct
import time

import pytest
import uvicorn
import websockets

from scripts import field_family as lab
from scripts import voice18_bridge as bridge


class Stream:
    def __init__(self, block):
        self.rx = queue.Queue()
        self.tx = []
        self.block = block

    def write(self, data):
        self.tx.append(data)
        return len(data)

    def readline(self):
        return b"BJA18 LIVE\n"

    def read(self, n):
        if n == 4:
            time.sleep(.064)
            return b"BJAU"
        return bridge.encode(self.block)[4:]


async def roundtrip(root):
    lab.init(root)
    app = lab.make_app(root)
    roles = json.loads((root/"current.private").read_text())
    ctx = ssl.create_default_context(cafile=str(root/"local.pem"))
    config = uvicorn.Config(app, log_level="error", access_log=False, proxy_headers=False,
                            ssl_certfile=str(root/"local.pem"),ssl_keyfile=str(root/"local.key"))
    server = uvicorn.Server(config)
    with socket.socket() as s:
        s.bind(("127.0.0.1",0))
        s.listen(5)
        s.setblocking(False)
        address = f"127.0.0.1:{s.getsockname()[1]}/link18/"
        task = asyncio.create_task(server.serve(sockets=[s]))
        try:
            while not server.started:
                if task.done():
                    await task
                    raise RuntimeError("no server")
                await asyncio.sleep(.02)
            mic = struct.pack("<h", 1337)*1024
            speaker = struct.pack("<h",-124)*1024
            board = Stream(mic)
            async with websockets.connect("wss://"+address+"care/voice",ssl=ctx,proxy=None) as caller:
                await caller.send("Bearer "+roles["reader"])
                assert await caller.recv()=="waiting"
                async with websockets.connect("wss://"+address+"care/updates",ssl=ctx,proxy=None) as feed:
                    await feed.send("Bearer "+roles["elder"])
                    view=json.loads(await feed.recv())["care"]
                assert view["incoming"] and view["incoming_id"]
                assert not board.tx
                answer = asyncio.create_task(bridge.voice(board,"https://"+address,
                                             ctx,roles["elder"],view["incoming_id"]))
                assert await caller.recv()=="live"
                for _ in range(16):
                    await caller.send(speaker)
                    assert await caller.recv()==mic
            assert await answer
            assert board.tx[0]==b"BJA18 START\n"
            assert board.tx[-1]==b"STOP"
            assert board.tx[1:-1]==[bridge.encode(speaker)]*16
        finally:
            server.should_exit = True
            await task


def test_secure_roundtrip(tmp_path):
    pytest.importorskip("cryptography")
    asyncio.run(asyncio.wait_for(roundtrip(tmp_path/"lab"),20))
