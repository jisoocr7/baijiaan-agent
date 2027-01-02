"""Local-only S3 sketch, voice bridge, TLS family server and Android transport."""
import argparse
import asyncio
import json
import os
import socket
import ssl
import struct
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import httpx
import uvicorn

if __package__:
    from . import field_family as lab, voice18_bridge as bridge
else:
    import field_family as lab
    import voice18_bridge as bridge


class SerialFixture:
    """Move bytes through the host build of voice18.ino with fake I²S and USB."""
    def __init__(self, proc):
        self.proc = proc
        self.buffer = bytearray()
        self.lock = threading.Lock()
        self.stopped = False

    def step(self, req):
        self.proc.stdin.write(req)
        self.proc.stdin.flush()
        size, = struct.unpack("<H", self.proc.stdout.read(2))
        self.buffer.extend(self.proc.stdout.read(size))

    def write(self, data):
        with self.lock:
            self.step(b"W" + struct.pack("<H", len(data)) + data)
            if data == b"STOP":
                self.stopped = True
        return len(data)

    def read(self, n):
        if not self.buffer:
            time.sleep(.064)
        with self.lock:
            if self.stopped:
                return b""
            if not self.buffer:
                self.step(b"R")
            result = self.buffer[:n]
            del self.buffer[:n]
            return bytes(result)

    def readline(self):
        return self.read(self.buffer.index(10)+1)


async def exercise(root, port, board, jvm):
    keys = json.loads((root/"current.private").read_text())
    ctx = ssl.create_default_context(cafile=str(root/"local.pem"))
    base = f"https://127.0.0.1:{port}/link18/"
    auth = {"Authorization":"Bearer "+keys["reader"]}
    async with httpx.AsyncClient(base_url=base, verify=ctx, trust_env=False, headers=auth) as reader:
        async def wait_for(predicate):
            for _ in range(80):
                state = (await reader.get("care/state")).raise_for_status().json()
                if predicate(state):
                    return state
                await asyncio.sleep(.1)
            raise TimeoutError("local test state")

        bridge.ready(board)
        board.step(b"K")
        assert board.readline() == b"BJA18 SOS\n"

        def notify():
            with httpx.Client(base_url=base, verify=ctx, trust_env=False) as client:
                return bridge.notify(board, client, keys["device"], timeout=12, interval=.1)

        sent = asyncio.create_task(asyncio.to_thread(notify))
        view = await wait_for(lambda d: d["cases"])
        state = (await reader.get("state")).raise_for_status().json()
        assert view["cases"][0]["event"] == "board-"+str(state["id"])
        assert state["s"] == 4 and not state["got"]
        (await reader.post("seen", json={"id":state["id"], "s":4})).raise_for_status()
        assert await sent
        assert (await reader.get("state")).json()["board"] == 1
        print("PASS simulated S3 button, one SOS, reader receipt, board acknowledgement", flush=True)
        bridge.ready(board)
        caller = asyncio.create_task(bridge.voice(board, base, ctx, keys["elder"]))
        view = await wait_for(lambda d: d["incoming"])
        # Only the throwaway role needed by the reader is passed to the JVM.
        data = (keys["reader"]+"\n\n\n"+view["incoming_id"]+"\n").encode()
        result = await asyncio.to_thread(subprocess.run, [*jvm, str(port), str(root/"local.pem"),
                                          "--board"], input=data, timeout=28, check=True)
        connected = await caller
        assert not result.returncode and connected
        await wait_for(lambda d: not d["incoming"])
        board.proc.stdin.write(b"Q")
        board.proc.stdin.flush()
        assert board.proc.wait(timeout=3) == 0
        print("PASS board playback, Android receive, hang-up and microphone release", flush=True)


async def run(root, program, jvm):
    lab.init(root)
    server = uvicorn.Server(uvicorn.Config(
        lab.make_app(root), proxy_headers=False, access_log=False, log_level="error",
        ssl_certfile=str(root/"local.pem"), ssl_keyfile=str(root/"local.key")))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        sock.listen(8)
        sock.setblocking(False)
        task = asyncio.create_task(server.serve(sockets=[sock]))
        with subprocess.Popen([program, "--stream-test"], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE) as proc:
            try:
                while not server.started:
                    if task.done():
                        raise RuntimeError("server did not start")
                    await asyncio.sleep(.03)
                await asyncio.wait_for(exercise(root, sock.getsockname()[1],
                                               SerialFixture(proc), jvm), 45)
            finally:
                if proc.poll() is None:
                    proc.kill()
                server.should_exit = True
                await task


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions must be enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board_test", type=Path)
    parser.add_argument("libs", type=Path)
    args = parser.parse_args()
    java = Path(os.environ["JAVA_HOME"])/"bin"
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        deps = os.pathsep.join(str(args.libs / n) for n in ("okhttp-3.14.9.jar","okio-1.17.2.jar"))
        subprocess.run([str(java/"javac"), "-encoding","UTF-8","-d",str(work),"-cp",deps,
                        "android/dialer/VoicePeer.java","android/tests/VoicePeerTest.java"], check=True)
        cmd = [str(java/"java"),"-cp",str(work)+os.pathsep+deps,"cn.baijiaan.dialer.VoicePeerTest"]
        asyncio.run(run(work/"family",args.board_test.resolve(),cmd))
