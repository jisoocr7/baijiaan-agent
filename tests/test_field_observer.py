"""The stock speaker's local page can be observed without controlling the speaker."""
import httpx
import pytest

from scripts import field_observer as observer


def sample(**kw):
    return dict(dict(id=42, age=0, s=0, src=0, got=0, fresh=1), **kw)


def test_button_is_forwarded_once_without_hardware_writes():
    events = iter([sample(), sample(src=2, s=4, id=43), sample(src=3, s=4, id=44, fresh=0)])
    calls = []
    def get(req):
        assert req.method == "GET" and str(req.url) == "http://192.168.4.1/state"
        assert "authorization" not in req.headers
        return httpx.Response(200, json=next(events))
    def post(req):
        import json
        assert req.method == "POST" and str(req.url) == "https://127.0.0.1:18447/link18/send"
        calls.append(json.loads(req.content))
        return httpx.Response(200, text="0\n")
    with httpx.Client(transport=httpx.MockTransport(get)) as board, \
            httpx.Client(transport=httpx.MockTransport(post)) as local:
        assert observer.observe(board, local, "test", interval=0) == "submitted"
    assert calls == [dict(id=44, s=4, src=3, fresh=0, live=1, got=0)]


@pytest.mark.parametrize("bad", [sample(s=4,src=3), sample(s=4,src=1), sample(s="4"),
                                 sample(got=True), sample(id=-1), sample(age=1.1), {}])
def test_refuse_existing_help_or_invalid_initial_frame(bad):
    with httpx.Client(transport=httpx.MockTransport(lambda req:httpx.Response(200,json=bad))) as board:
        with pytest.raises(ValueError):
            observer.observe(board, None, "test", interval=0)


def test_only_fresh_unread_new_event():
    event = sample(id=50,s=4,src=1)
    assert observer.new_help(event,42)
    for change in [dict(got=1),dict(src=2),dict(age=30),dict(s=5),dict(id=42)]:
        assert not observer.new_help(event | change,42)
