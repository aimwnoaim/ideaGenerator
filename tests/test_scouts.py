import httpx
from libs.schemas.models import ScoutRequest
from services.scouts import app as scouts


class FakeRedis:
    def __init__(self):
        self.values = {}

    def get(self, key):
        return self.values.get(key)

    def setex(self, key, _ttl, value):
        self.values[key] = value

    def ping(self):
        return True


def test_source_failure_is_reported_without_crashing(monkeypatch):
    monkeypatch.setattr(scouts, "redis", FakeRedis())

    def fail(*_args, **_kwargs):
        raise httpx.ConnectError("M5 unavailable")

    monkeypatch.setattr(scouts, "_fetch", fail)
    result = scouts.scout(ScoutRequest(source="hackernews"))
    assert result.status == "failed"
    assert result.failures == {"hackernews": "ConnectError"}
    assert result.items == []


def test_empty_source_is_a_successful_empty_batch(monkeypatch):
    monkeypatch.setattr(scouts, "redis", FakeRedis())
    monkeypatch.setattr(scouts, "_fetch", lambda *_args, **_kwargs: {"text": "[]"})
    result = scouts.scout(ScoutRequest(source="hackernews"))
    assert result.status == "ok"
    assert result.fetched == 0
    assert result.items == []


def test_m4_calls_only_m5_and_requires_untrusted_marker(monkeypatch):
    calls = []

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"status": "ok", "data": {"text": "[]", "untrusted": True}}

    def post(url, **kwargs):
        calls.append((url, kwargs["json"]))
        return Response()

    monkeypatch.setattr("services.scouts.app.httpx.post", post)
    data = scouts._fetch("https://hacker-news.firebaseio.com/v0/topstories.json")
    assert data["untrusted"] is True
    assert calls[0][0] == "http://tools:8000/fetch"
