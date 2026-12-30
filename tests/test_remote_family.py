import hashlib
import json
import secrets
import time

from fastapi import FastAPI
from fastapi.testclient import TestClient

from baijiaan.api.remote_family import family_router


def test_remote(tmp_path):
    roles = {role: secrets.token_hex(24) for role in ("device", "reader", "outside", "expired")}
    settings = {
        hashlib.sha256(value.encode()).hexdigest(): [
            "device" if role == "device" else "reader",
            int(role == "outside"),
            time.time() + (-1 if role == "expired" else 120),
        ] for role, value in roles.items()
    }
    (tmp_path / "sessions.json").write_text(json.dumps(settings))
    app = FastAPI()
    app.include_router(family_router(tmp_path))

    def auth(role):
        return {"Authorization": "Bearer " + roles[role]}

    device, reader = auth("device"), auth("reader")
    event = dict(id=57, s=4, src=1, got=0, fresh=1, live=1)
    with TestClient(app, base_url="http://testserver/link18/") as c:
        assert c.get("state", headers=reader).status_code == 403
    with TestClient(app, base_url="https://testserver/link18/") as c:
        assert c.get("./").status_code == 200

        def send():
            return c.post("send", json=event, headers=device)

        def ack(event_id):
            return c.post("seen", json={"id": event_id}, headers=reader)

        assert c.get("state", headers=auth("expired")).status_code == 403
        assert c.get("state", headers=device).status_code == 403
        assert c.post("send", json=event, headers=reader).status_code == 403
        assert c.post("send", json={**event, "audio": "no"}, headers=device).status_code == 422
        assert send().text.strip() == "0"
        assert c.get("state", headers=auth("outside")).json()["s"] == -1
        assert ack(56).status_code == 409
        event.update(id=58, s=3)
        assert send().status_code == 409
        assert ack(57).json()["board"] == 0
        event.update(id=57, s=4)
        assert send().text.strip() == "1"
        event.update(got=1)
        assert send().status_code == 200
        assert c.get("state", headers=reader).json()["board"] == 1
        event.update(id=58, s=3, got=0, live=0)
        assert send().text.strip() == "0"
        assert ack(57).status_code == 409
        assert not c.get("state", headers=reader).json()["online"]
        event.update(id=57, s=4)
        assert send().status_code == 409
