import asyncio
import json
import struct
import time
from queue import Queue

import pytest
from fastapi.testclient import TestClient
from scripts import field_family as lab
from scripts import voice18_bridge as bridge
from scripts.field_soak import count


def test_tray_evidence_requires_exact_tag():
    lines = ["I BJAUsb  : not-listed-11 asleep", "I BJAUsb  : listed-110 awake"]
    assert count(lines, "listed-11") == 0
    assert count(lines + ["I BJAUsb  : listed-11 asleep"], "listed-11") == 1


@pytest.fixture
def family(tmp_path):
    app = lab.make_app(tmp_path)
    roles = json.loads((tmp_path/"current.private").read_text())
    with TestClient(app, base_url="https://testserver/link18/") as c:
        yield c, roles


def test_pair(family):
    c, roles = family
    path = "pair"
    body = roles["code"]
    assert c.post(path,content=body,headers={"Origin":"https://example.org"}).status_code==403
    assert c.post(path,content=body+"0").status_code==403
    assert c.post(path,content=body).text==roles["reader"]
    assert c.post(path,content=body).status_code==403
    assert c.post("send",headers={"Authorization":"Bearer "+roles["reader"]},json=dict(
        id=123, s=4,src=1,got=0,live=1,fresh=1)).status_code==403


def test_attempts(family):
    c, roles = family
    bad = "111111" if roles["code"]!="111111" else "000000"
    for _ in range(6):
        assert c.post("pair",content=bad).status_code==403
    assert c.post("pair",content=roles["code"]).status_code==403


def test_scope():
    for addr in ("0.0.0.0","224.0.0.1","1.1.1.1","127.0.0.1","::1","10.0.0.1/8"):
        with pytest.raises(ValueError):
            lab.lan_ip(addr)
    assert lab.lan_ip("192.168.1.3")=="192.168.1.3"


class Board:
    def __init__(self):
        self.received = []
        self.input = Queue()
    def write(self, frame):
        self.received.append(frame)
        return len(frame)
    def readline(self):
        return b"BJA18 LIVE\n"
    def read(self,n):
        return self.input.get(timeout=2)


def test_button_receipt(family):
    c, roles = family
    board = Board()
    auth = {"Authorization":"Bearer "+roles["reader"]}
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(1) as pool:
        future = pool.submit(bridge.notify,board,c,roles["device"],5,0.1)
        for _ in range(50):
            state = c.get("state",headers=auth).json()
            if state["s"]==4:
                break
            time.sleep(0.02)
        assert state["s"]==4 and state["got"]==0 and not board.received
        assert c.post("seen",headers=auth,json=dict(id=state["id"],s=4)).status_code==200
        assert future.result()
    assert board.received==[b"BJA18 SEEN\n"]
    assert c.get("state",headers=auth).json()["board"]==1
    assert not bridge.notify(board,c,roles["device"],0)
    assert board.received[-1]==b"BJA18 FAIL\n"


def test_corrupt():
    board = Board()
    board.input.put(b"BJAU")
    board.input.put(bytes(2052))
    with pytest.raises(IOError):
        bridge.read_audio(board)
    with pytest.raises(ValueError):
        bridge.encode(bytes(3))
    board.input.put(b"BJA1")
    board.input.put(b"8 END\n")
    assert bridge.read_audio(board) is None


def test_audio():
    up = struct.pack("<h", 321)*1024
    down = struct.pack("<h", -456)*1024
    board = Board()
    board.input.put(b"BJAU")
    board.input.put(bridge.encode(up)[4:])
    class Socket:
        sent = []
        async def send(self,data):
            self.sent.append(data)
        async def recv(self):
            if len(board.received)==1:
                return down
            while not self.sent:
                await asyncio.sleep(.01)
            board.input.put(b"BJA1")
            board.input.put(b"8 END\n")
            return "ended"
    ws = Socket()
    asyncio.run(bridge.duplex(board,ws))
    assert ws.sent==[up]
    assert board.received==[b"BJA18 START\n",bridge.encode(down),b"STOP"]


def test_no_mic_on_decline(monkeypatch):
    board=Board()
    class Peer:
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def send(self,t):pass
        async def recv(self):return "declined"
    monkeypatch.setattr(bridge.websockets,"connect",lambda *a,**k:Peer())
    assert not asyncio.run(bridge.voice(board,"https://localhost/",None,"test"))
    assert not board.received
