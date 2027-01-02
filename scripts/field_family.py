"""Temporary TLS test household. Run directly, outside any production process."""
import argparse
import hashlib
import ipaddress
import json
import os
import secrets
import socket
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse
from baijiaan.api.remote_family import family_router

if __package__:
    from .usb_family import cert
else:
    from usb_family import cert


def lan_ip(value):
    addr = ipaddress.IPv4Address(value)
    if not any(addr in ipaddress.ip_network(x) for x in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")):
        raise ValueError("仅支持指定的内网地址")
    return str(addr)


def init(root, lan=None):
    ips = ["10.0.2.2"] if not lan else [lan_ip(lan)]
    if lan and ips[0] == "10.0.2.2":
        raise ValueError("该地址保留给模拟器")
    root.mkdir(mode=0o700, exist_ok=False)
    cert(root, ips)
    (root / "endpoint").write_text(ips[0], encoding="ascii")


def make_app(root, lifetime=7200):
    # New sessions per run. A stopped test cannot be resumed by replaying old invitations.
    from tempfile import mkdtemp
    data = Path(mkdtemp(dir=root))
    keys = {k: secrets.token_hex(24) for k in ("reader", "elder", "device", "helper")}
    expiry = int(time.time()) + lifetime
    sessions = {hashlib.sha256(v.encode()).hexdigest(): [role, 99, expiry]
                for role, v in keys.items()}
    (data / "sessions.json").write_text(json.dumps(sessions))
    (data / "care.json").write_text('{"room":99}')
    digits = f"{secrets.randbelow(1000000):06d}"
    private = root / "current.private"
    with private.open("x", encoding="ascii") as out:
        json.dump(dict(**keys, code=digits), out)
    tries = 6
    deadline = time.monotonic() + 900
    app = FastAPI(openapi_url=None)
    app.include_router(family_router(data))

    @app.post("/link18/pair")
    async def pair(request: Request):
        nonlocal tries
        if (request.url.scheme != "https" or "origin" in request.headers or
                request.headers.get("content-length") != "6"):
            raise HTTPException(403)
        body = await request.body()
        # No yield between checking and consuming the one-use code.
        if tries <= 0 or time.monotonic() >= deadline or time.time() >= expiry:
            raise HTTPException(403)
        tries -= 1
        if not secrets.compare_digest(body, digits.encode()):
            raise HTTPException(403)
        tries = 0
        replacement = private.with_suffix(".paired")
        replacement.write_text(json.dumps(dict(**keys, code="")), encoding="ascii")
        replacement.replace(private)
        return PlainTextResponse(keys["reader"], headers={"Cache-Control": "no-store"})

    return app


def serve(root, lan=None):
    import asyncio
    import uvicorn
    hosts = ["127.0.0.1"]
    if lan:
        if lan_ip(lan) != (root / "endpoint").read_text(encoding="ascii"):
            raise ValueError("地址与测试证书不匹配")
        hosts.append(lan)
    sockets = []
    try:
        for host in hosts:
            sock = socket.socket()
            sockets.append(sock)
            sock.bind((host, 18447 if lan else 18446))
            sock.listen(32)
            sock.setblocking(False)
        app = make_app(root)
        try:
            config = uvicorn.Config(app, proxy_headers=False, access_log=False,
                log_level="warning", ssl_certfile=str(root / "local.pem"),
                ssl_keyfile=str(root / "local.key"), timeout_keep_alive=12)
            server = uvicorn.Server(config)

            async def run():
                deadline = time.monotonic() + 7200
                job = asyncio.create_task(server.serve(sockets=sockets))
                while not job.done():
                    if (root / "stop").exists() or time.monotonic() >= deadline:
                        server.should_exit = True
                        break
                    await asyncio.sleep(1)
                await job
            asyncio.run(run())
        finally:
            (root / "current.private").unlink(missing_ok=True)
    finally:
        for sock in sockets:
            sock.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["init", "serve"])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--lan")
    params = parser.parse_args()
    folder = params.directory.resolve()
    if folder.is_relative_to(Path(__file__).resolve().parents[1]):
        parser.error("使用仓库外的全新目录")
    os.umask(0o077)
    (init if params.mode == "init" else serve)(folder, params.lan)
