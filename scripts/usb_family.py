"""Local-only Android test household. No production settings, external hooks or hardware."""

import argparse
import datetime as dt
import hashlib
import ipaddress
import json
import os
import secrets
import tempfile
import time
from pathlib import Path


def cert(folder, extra_ips=()):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID

    folder.mkdir(exist_ok=True, parents=True)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = dt.datetime.now(dt.UTC)
    signed = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(days=1))
        .not_valid_after(now + dt.timedelta(days=14))
        .add_extension(
            x509.SubjectAlternativeName(
                [x509.IPAddress(ipaddress.ip_address(ip)) for ip in ("127.0.0.1", *extra_ips)]
            ),
            False,
        )
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), True)
        .sign(key, hashes.SHA256())
    )
    with (folder / "local.key").open("xb") as f:
        f.write(
            key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
    with (folder / "local.pem").open("xb") as f:
        f.write(signed.public_bytes(serialization.Encoding.PEM))


def run(folder):
    import uvicorn
    from fastapi import FastAPI, HTTPException, Request
    from fastapi.responses import PlainTextResponse

    from baijiaan.api.remote_family import family_router

    base = Path(tempfile.mkdtemp(dir=folder))
    expiry = int(time.time()) + 7200
    invites = {
        r: secrets.token_hex(24) for r in ("reader", "elder", "device", "helper")
    }
    sessions = {
        hashlib.sha256(v.encode()).hexdigest(): [r, 99, expiry]
        for r, v in invites.items()
    }
    (base / "sessions.json").write_text(json.dumps(sessions))
    (base / "care.json").write_text('{"room":99}')
    code = f"{secrets.randbelow(1000000):06d}"
    private = folder / "current.private"
    private.write_text(json.dumps(dict(**invites, code=code)))
    tries = 6
    app = FastAPI(openapi_url=None)
    app.include_router(family_router(base))

    @app.post("/link18/pair")
    async def pair(req: Request):
        nonlocal tries
        if req.headers.get("origin") or tries <= 0 or time.time() >= expiry:
            raise HTTPException(403)
        tries -= 1
        if not secrets.compare_digest(await req.body(), code.encode()):
            raise HTTPException(403)
        tries = 0
        return PlainTextResponse(
            invites["reader"], headers={"Cache-Control": "no-store"}
        )

    try:
        uvicorn.run(
            app,
            host="127.0.0.1",
            port=18443,
            ssl_keyfile=str(folder / "local.key"),
            ssl_certfile=str(folder / "local.pem"),
            access_log=False,
            log_level="warning",
        )
    finally:
        private.unlink(missing_ok=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["cert", "serve"])
    p.add_argument("directory", type=Path)
    a = p.parse_args()
    root = a.directory.resolve()
    if root.is_relative_to(Path(__file__).resolve().parents[1]):
        raise SystemExit("请选择仓库外的独立目录")
    os.umask(0o077)
    (cert if a.mode == "cert" else run)(root)
