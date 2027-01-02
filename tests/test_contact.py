import hashlib
import json
import secrets
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from baijiaan.adapters.contact import push
from baijiaan.api.care import Action, Care, Policy
from baijiaan.api.remote_family import family_router
from baijiaan.schemas.models import ActiveAlert


@pytest.fixture
def env(tmp_path):
    keys = {
        role: secrets.token_hex(24)
        for role in ["device", "reader", "elder", "helper", "dialer", "bridge"]
    }

    def auth(role):
        return {"Authorization": "Bearer " + keys[role]}

    sessions = {
        hashlib.sha256(key.encode()).hexdigest(): [role, 11, time.time() + 3600]
        for role, key in keys.items()
    }
    (tmp_path / "sessions.json").write_text(json.dumps(sessions))
    app = FastAPI()
    app.include_router(family_router(tmp_path))
    clock = [int(time.time())]
    sent = []
    cfg = Policy(
        room=11,
        dial=True,
        family_push=True,
        helper_push=True,
        grace=15,
        follow=30,
        visit=60,
        morning=True,
    )
    care = Care(
        tmp_path, cfg, lambda _, kind: sent.append(kind) or "accepted", lambda: clock[0]
    )
    c = TestClient(app, base_url="https://testserver/link18/")

    def send(s=4, src=1, id=123, got=0):
        with patch("baijiaan.api.remote_family.time.time", return_value=clock[0]):
            return c.post(
                "send",
                headers=auth("device"),
                json={"id": id, "s": s, "src": src, "got": got, "live": 1, "fresh": 1},
            )

    def act(role, action, event="board-123"):
        return care.act(role, Action(event=event, action=action))

    return SimpleNamespace(**locals())


def test_read_receipt_survives_next_event_and_reader_restart(env):
    e = env
    auth = e.auth("reader")
    assert e.send(s=5).is_success
    e.care.tick()
    assert e.c.post("seen", json={"id": 123, "s": 5}, headers=auth).is_success
    assert e.send(s=4).text == "0\n"
    e.care.tick()
    assert not e.care.view("reader")["cases"][0].get("seen")
    assert e.c.post("seen", json={"id": 123, "s": 4}, headers=auth).is_success
    assert e.send(s=4, id=124).is_success
    e.care.tick()
    restarted = Care(e.tmp_path, e.cfg)
    for data in (restarted.view("reader"), restarted.notice_snapshot(auth["Authorization"])["care"]):
        rows = {r["event"]: r for r in data["cases"]}
        assert rows["board-123"].get("seen") is True
        assert not rows["board-124"].get("seen")
    assert restarted.view("elder")["cases"] == []


def test_real_contract(env):
    e = env
    assert e.send().text == "0\n"
    e.care.tick()
    assert e.sent == ["help"]
    assert (
        e.c.post("seen", json={"id": 123}, headers=e.auth("reader")).status_code == 200
    )
    assert e.send(got=1).text == "1\n"
    for _ in range(3):
        e.care.tick()
    assert e.sent == ["help"] and e.care.view("reader")["cases"]
    assert not e.care.view("helper")["cases"]
    with pytest.raises(HTTPException):
        e.act("reader", "resolve")
    e.act("reader", "request")
    e.care.tick()
    assert e.sent == ["help", "visit"]
    assert set(e.care.view("helper")["cases"][0]) == {"event", "visit"}
    for who, what in [
        ("helper", "resolve"),
        ("reader", "arrive"),
        ("elder", "accept"),
        ("helper", "safe"),
    ]:
        with pytest.raises(HTTPException):
            e.act(who, what)
    for a in ("accept", "arrive", "safe"):
        e.act("helper", a)
    e.care.tick()
    assert e.sent[-1] == "report"
    e.act("reader", "resolve")
    e.care.tick()
    assert not e.care.view("reader")["cases"]


def test_dial_window_concurrency_restart_and_escalation(env):
    e = env
    e.send(5)
    e.care.tick()
    assert not e.care.view("dialer")["event"]
    e.clock[0] += 16
    assert e.care.view("dialer") == {"event": "board-123"}

    def claim(_):
        try:
            return e.act("dialer", "claim")["ok"]
        except HTTPException as err:
            assert err.status_code == 409

    with ThreadPoolExecutor(6) as pool:
        assert list(pool.map(claim, range(12))).count(True) == 1
    assert not Care(e.tmp_path, e.cfg, clock=e.care.clock).view("dialer")["event"]
    e.act("dialer", "launched")
    e.care.tick()
    assert not e.sent
    e.clock[0] += 30
    e.care.tick()
    assert e.sent == ["check"]
    e.clock[0] += 60
    e.care.tick()
    assert e.sent == ["check", "visit"]


def test_high_priority_cancels_dial(env):
    e = env
    e.send(5)
    e.care.tick()
    e.clock[0] += 15
    e.send(4)
    e.care.tick()
    assert not e.care.view("dialer")["event"]
    assert e.sent == ["help"]


def test_quiet_and_fault(env):
    e = env
    for n, (s, src) in enumerate([(4, 2), (3, 1), (6, 1)]):
        if n == 1:
            e.c.post("seen", json={"id": 0}, headers=e.auth("reader"))
        assert e.send(s, src, n).status_code == 200
        e.care.tick()
    assert e.sent == ["fault"]
    assert not e.care.view("dialer")["event"]


def test_morning(env):
    e = env
    a = ActiveAlert(
        title="morning",
        status="WAITING_PHONE_CONFIRM",
        level=2,
        deadline=e.clock[0] + 90,
    )
    e.care.tick(a)
    assert e.care.view("dialer")["event"] == "morning-" + a.alert_id
    a.resolved = True
    e.care.tick(a)
    assert not e.care.view("reader")["cases"]


def test_push_no_contact_data():
    for status, expected in [(0, "accepted"), (1, "rejected"), (None, "rejected")]:

        def send(req, status=status):
            body = json.loads(req.content)
            assert "联调测试" in body["content"]["text"]
            return httpx.Response(200, json={"code": status})

        url = "https://open.feishu.cn/open-apis/bot/v2/hook/" + secrets.token_hex(18)
        assert push(url, "test", httpx.MockTransport(send)) == expected
    assert push("https://example.org", "help") == "invalid"


def test_https_isolation_and_voice(env):
    e = env
    (e.tmp_path / "care.json").write_text(Policy(room=11).model_dump_json())
    app = FastAPI()
    app.include_router(family_router(e.tmp_path))
    with TestClient(app, base_url="https://testserver/link18/care/") as c:
        assert c.get("./").status_code == 200
        assert c.get("state", headers=e.auth("device")).status_code == 403
        assert c.get("state", headers=e.auth("reader")).status_code == 200
        url = "wss://testserver/link18/care/voice"
        with c.websocket_connect(url) as x:
            x.send_text(e.auth("elder")["Authorization"])
            assert x.receive_text() == "waiting"
            ringing = c.get("state", headers=e.auth("reader")).json()
            assert ringing["incoming"] and ringing["incoming_id"]
            assert ringing == c.get("state", headers=e.auth("reader")).json()
            with c.websocket_connect(url) as y:
                y.send_text(e.auth("reader")["Authorization"])
                assert x.receive_text() == y.receive_text() == "live"
                assert not c.get("state", headers=e.auth("elder")).json()["incoming"]
                assert not c.get("state", headers=e.auth("reader")).json()["incoming"]
                for a, b in [(x, y), (y, x)]:
                    data = secrets.token_bytes(2048)
                    a.send_bytes(data)
                    assert b.receive_bytes() == data
            assert x.receive_text() == "ended"
        with c.websocket_connect(url) as z:
            z.send_text(e.auth("elder")["Authorization"])
            assert z.receive_text() == "waiting"
            new = c.get("state", headers=e.auth("reader")).json()
            assert new["incoming"] and new["incoming_id"] != ringing["incoming_id"]


def test_call_actions_apply_only_to_present_incoming_session(env):
    e = env
    (e.tmp_path / "care.json").write_text(Policy(room=11).model_dump_json())
    app = FastAPI()
    app.include_router(family_router(e.tmp_path))
    url = "wss://testserver/link18/care/voice"
    with TestClient(app, base_url="https://testserver/link18/care/") as c:
        with c.websocket_connect(url) as x:
            x.send_text(e.auth("elder")["Authorization"])
            assert x.receive_text() == "waiting"
            ident = c.get("state", headers=e.auth("reader")).json()["incoming_id"]
            for role in ("elder", "helper"):
                assert (
                    c.post(
                        "decline", json={"call": ident}, headers=e.auth(role)
                    ).status_code
                    == 403
                )
            assert (
                c.post(
                    "decline", json={"call": ident}, headers=e.auth("reader")
                ).status_code
                == 200
            )
            assert x.receive_text() == "declined"
        with c.websocket_connect(url) as z:
            z.send_text(e.auth("elder")["Authorization"])
            assert z.receive_text() == "waiting"
            assert (
                c.post(
                    "decline", json={"call": ident}, headers=e.auth("reader")
                ).status_code
                == 409
            )
            with c.websocket_connect(url, headers={"X-Family-Answer": ident}) as old:
                old.send_text(e.auth("reader")["Authorization"])
                assert old.receive()["type"] == "websocket.close"
            now = c.get("state", headers=e.auth("reader")).json()["incoming_id"]
            with c.websocket_connect(url, headers={"X-Family-Answer": now}) as y:
                y.send_text(e.auth("reader")["Authorization"])
                assert y.receive_text() == z.receive_text() == "live"
                assert (
                    c.post(
                        "decline", json={"call": now}, headers=e.auth("reader")
                    ).status_code
                    == 409
                )


def test_live_updates_are_scoped_and_include_urgent_and_voice(env):
    e = env
    (e.tmp_path / "care.json").write_text(Policy(room=11).model_dump_json())
    app = FastAPI()
    app.include_router(family_router(e.tmp_path))
    url = "wss://testserver/link18/care/"
    with TestClient(app, base_url="https://testserver/link18/care/") as c:
        with c.websocket_connect(url + "updates") as denied:
            denied.send_text(e.auth("helper")["Authorization"])
            assert denied.receive()["type"] == "websocket.close"
        with c.websocket_connect(url + "updates") as channel:
            channel.send_text(e.auth("reader")["Authorization"])
            assert channel.receive_json()["care"]["cases"] == []
            e.send()
            e.care.tick()
            for _ in range(4):
                update = channel.receive_json()
                if update["care"]["cases"]:
                    break
            assert update["care"]["cases"][0]["kind"] == 4
            assert update["board"]["s"] == 4
            assert "retired" not in update["board"]
            with c.websocket_connect(url + "voice") as caller:
                caller.send_text(e.auth("elder")["Authorization"])
                assert caller.receive_text() == "waiting"
                assert channel.receive_json()["care"]["incoming"]
        with c.websocket_connect(url + "updates") as elder:
            elder.send_text(e.auth("elder")["Authorization"])
            frame = elder.receive_json()
            assert frame["care"]["cases"] == [] and frame["board"] is None


def test_stale_board_and_failed_dial(env):
    e = env
    e.send(5)
    e.care.tick()
    e.clock[0] += 20
    assert not e.care.view("dialer")["event"]
    e.send(5)
    e.act("dialer", "claim")
    e.act("dialer", "failed")
    e.care.tick()
    assert e.sent == ["check"]
    e.act("reader", "connected")
    e.act("reader", "resolve")
    e.send(4)
    e.care.tick()
    assert e.sent[-1] == "help"
    with pytest.raises(HTTPException):
        e.act("reader", "resolve")


def test_broken_care_policy_does_not_disable_device(env):
    (env.tmp_path / "care.json").write_text("invalid")
    app = FastAPI()
    app.include_router(family_router(env.tmp_path))
    with TestClient(app, base_url="https://testserver/link18/") as c:
        assert c.get("care/").status_code == 404
        event = {"id": 1, "s": 4, "src": 1, "live": 1, "fresh": 1, "got": 0}
        assert c.post("send", headers=env.auth("device"), json=event).text == "0\n"


def test_serial_result_contract():
    from scripts.morning_bridge import ask

    for code, out in ((3, "safe"), (4, "help"), (5, "unclear"), (6, "fault")):
        lines = iter(
            [
                b"BJA17 STATUS voice=17 frame=3 mode=0 display=1 clients=0 result=0 got=0\n",
                b"BJA17 ASK\n",
                f"BJA17 END result={code} score=97\n".encode(),
            ]
        )
        writes = []
        assert (
            ask(
                SimpleNamespace(
                    readline=lambda lines=lines: next(lines), write=writes.append
                )
            )
            == out
        )
        assert writes == [b"BJA17 INFO\n", b"BJA17 TEST\n"]


async def test_hybrid_to_phone_and_feedback(env):
    import asyncio
    from datetime import datetime, timedelta

    from baijiaan.agents.guardian_agents import BaiJiaAnAgentBrain
    from baijiaan.config import Settings
    from baijiaan.hub.event_hub import BaiJiaAnEventHub
    from baijiaan.hub.morning import CST
    from baijiaan.memory.store import BaiJiaAnMemoryStore
    from baijiaan.schemas.events import StandardEvent
    from baijiaan.schemas.models import ElderReplyRequest

    mem = BaiJiaAnMemoryStore(env.tmp_path / "memory.db")
    hub = BaiJiaAnEventHub(
        mem,
        BaiJiaAnAgentBrain(
            Settings(mode="hybrid", llm_api_key="", feishu_webhook_url="")
        ),
    )
    now = datetime(2026, 12, 19, 7, 15, tzinfo=CST)
    hub.clock = lambda: now.timestamp()
    env.care.hub = hub
    env.care.clock = hub.clock
    try:
        await hub.ingest_event(
            StandardEvent(
                type="power",
                user_id="elder_001",
                source="ha.smart_plug",
                ts=now,
                payload={"power_w": 0, "is_real_hardware": True},
            )
        )
        await asyncio.gather(*hub._jobs)
        a = env.care.morning()
        assert a.status == "WAITING_ELDER_REPLY"
        env.care.tick(a)
        assert not env.care.view("dialer")["event"]
        now += timedelta(seconds=300)
        await hub.expire(a.user_id, a.alert_id, a.deadline)
        env.care.tick(env.care.morning())
        assert env.care.view("dialer")["event"] == "morning-" + a.alert_id
        result = await hub.handle_elder_reply(
            a.alert_id, ElderReplyRequest(channel="xiaozhi_voice", reply_text="我没事")
        )
        assert result["is_safe"]
        env.care.tick(env.care.morning())
        assert not env.care.view("dialer")["event"] and not env.sent
    finally:
        await hub.close()
        mem.close()


def test_full_app_side_by_side(tmp_path, monkeypatch):
    from baijiaan.api.app import create_app
    from baijiaan.config import Settings
    from scripts.prepare_contact import prepare

    base = tmp_path / "private"
    directory = prepare(base, "https://example.org", 7, 30)
    with pytest.raises(FileExistsError):
        prepare(base, "https://example.org", 7, 30)

    def header(role):
        key = (directory / (role + ".private")).read_text().split("#")[-1]
        return {"Authorization": "Bearer " + key}

    monkeypatch.chdir(base)
    app = create_app(
        Settings(llm_api_key="", feishu_webhook_url="", db_path=base / "test.db")
    )
    with TestClient(app, base_url="https://example.org/link18/") as c:
        assert c.get("./").status_code == 200
        assert c.get("care/").status_code == 200
        assert c.get("care/state", headers=header("reader")).json()["cases"] == []
        payload = {"id": 77, "s": 4, "src": 1, "got": 0, "fresh": 1, "live": 1}
        assert c.post("send", headers=header("device"), json=payload).text == "0\n"
        for _ in range(25):
            rows = c.get("care/state", headers=header("reader")).json()["cases"]
            if rows:
                break
            time.sleep(0.1)
        assert rows[0]["event"] == "board-77"
        assert rows[0]["notifications"]["help"] == "disabled"
        assert not c.get("care/state", headers=header("dialer")).json()["event"]
        assert (
            c.post("seen", headers=header("reader"), json={"id": 77}).status_code == 200
        )
        assert c.post("send", headers=header("device"), json=payload).text == "1\n"


def test_new_help_requires_new_confirmation(env):
    e = env

    def seen(**extra):
        return e.c.post("seen", headers=e.auth("reader"), json={"id": 123, **extra})

    assert e.send(5).text == "0\n"
    assert seen().status_code == 200
    assert e.send(5, got=1).text == "1\n"
    e.care.tick()
    e.clock[0] += 1900
    # Old packets can echo an earlier read receipt while the new SOS arrives.
    assert e.send(4, got=1).text == "0\n"
    assert e.send(4, got=1).text == "0\n"
    e.care.tick()
    assert e.sent == ["help"]
    assert seen().status_code == 409
    assert seen(s=5).status_code == 409
    reply = seen(s=4).json()
    assert reply["got"] == 1 and reply["board"] == 0
    assert e.send(4, got=1).text == "1\n"
    assert e.c.get("state", headers=e.auth("reader")).json()["board"] == 1
    e.care.tick()
    assert e.sent == ["help"]


def test_xiaomi_separate_once_and_no_replay(env, monkeypatch):
    e = env
    e.cfg.xiaomi_push = True
    with patch("baijiaan.api.care.push_xiaomi", return_value="unknown") as send:
        assert e.send().text == "0\n"
        for _ in range(5):
            e.care.tick()
        send.assert_called_once_with("board-123", "help")
        assert e.sent == ["help"]
        row = e.care.view("reader")["cases"][0]
        assert row["notifications"] == {"mi:help": "unknown", "help": "accepted"}
        assert e.send().text == "0\n"
        e.act("reader", "request")
        e.care.tick()
        assert e.sent == ["help", "visit"]
        assert send.call_count == 1


def test_enabling_does_not_resend_old_help(env):
    env.send()
    env.care.tick()
    env.cfg.xiaomi_push = True
    with patch("baijiaan.api.care.push_xiaomi") as sender:
        env.care.tick()
        sender.assert_not_called()


def test_xiaomi_form_and_errors(monkeypatch):
    from urllib.parse import parse_qs

    from baijiaan.adapters.xiaomi import push_xiaomi

    for key in ("BJA_MI_REG_ID", "BJA_MI_CHANNEL", "BJA_MI_SECRET"):
        monkeypatch.delenv(key, raising=False)
    assert push_xiaomi("board-123", "help") == "unconfigured"
    device = secrets.token_hex(24)
    secret = secrets.token_hex(24)
    monkeypatch.setenv("BJA_MI_SECRET", secret)
    monkeypatch.setenv("BJA_MI_CHANNEL", "test-private")
    monkeypatch.setenv("BJA_MI_REG_ID", device + "," + device)
    assert push_xiaomi("board-123", "help") == "invalid"
    monkeypatch.setenv("BJA_MI_REG_ID", device)
    keys = []

    def handle(req):
        assert str(req.url) == "https://api.xmpush.xiaomi.com/v3/message/regid"
        assert req.headers["Authorization"] == "key=" + secret
        body = req.content.decode()
        assert "board-123" not in body and secret not in body
        data = parse_qs(body)
        assert data["registration_id"] == [device]
        assert data["extra.channel_id"] == ["test-private"]
        assert data["time_to_live"] == ["60000"]
        keys.append(data["extra.jobkey"][0])
        return httpx.Response(200, json={"result": "ok", "code": 0})

    for kind in ("help", "help", "check"):
        assert push_xiaomi("board-123", kind, httpx.MockTransport(handle)) == "accepted"
    assert keys[0] == keys[1] != keys[2]

    def timeout(req):
        raise httpx.ReadTimeout("offline")

    assert push_xiaomi("board-123", "help", httpx.MockTransport(timeout)) == "unknown"
    assert push_xiaomi("board-123", "visit", httpx.MockTransport(handle)) == "invalid"
    deny = httpx.MockTransport(
        lambda req: httpx.Response(200, json={"result": "error", "code": 1})
    )
    assert push_xiaomi("board-123", "help", deny) == "rejected"


def test_disabled_channel_is_final_at_insert(env):
    from contextlib import closing

    env.cfg.family_push = False
    env.cfg.xiaomi_push = True
    with closing(env.care.db()) as db, db:
        env.care.job(db, "board-123", "help")
        assert dict(db.execute("SELECT kind,state FROM jobs")) == {
            "help": "disabled",
            "mi:help": "queued",
        }
