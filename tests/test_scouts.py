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


def test_github_search_uses_valid_topic_query_and_maps_recorded_response(monkeypatch):
    requested = []
    monkeypatch.setattr(
        scouts,
        "_fetch",
        lambda url: requested.append(url)
        or {
            "text": '{"items":[{"id":17,"full_name":"demo/study-planner",'
            '"description":"Study planning tool","html_url":"https://github.com/demo/study-planner",'
            '"created_at":"2026-01-01T00:00:00Z","updated_at":"2026-02-01T00:00:00Z"}]}'
        },
    )

    rows, checkpoint = scouts._github()

    assert requested == [
        "https://api.github.com/search/repositories?q=topic%3Astartup&sort=updated&per_page=20"
    ]
    assert rows[0]["external_id"] == "17"
    assert rows[0]["source"] == "github"
    assert checkpoint == "2026-02-01T00:00:00Z"
