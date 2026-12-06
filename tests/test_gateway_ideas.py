import pytest
from fastapi import HTTPException
from libs.schemas.models import (
    ChallengeRequest,
    CompareRequest,
    Dimension,
    DiscoverRequest,
    VerdictRequest,
    WhatIfRequest,
    WhatIfVerdictRequest,
    WhatWouldMakeGo,
)
from services.gateway import app as gateway
from services.verdict.engine import apply_whatif, evaluate

from tests.helpers import evidence, profile, scores


class MemoryRedis:
    def __init__(self):
        self.hashes = {}
        self.sets = {}
        self.values = {}

    async def hset(self, name, key=None, value=None, mapping=None):
        self.hashes.setdefault(name, {})
        self.hashes[name].update(mapping or {key: value})

    async def hgetall(self, name):
        return dict(self.hashes.get(name, {}))

    async def sadd(self, name, value):
        self.sets.setdefault(name, set()).add(value)

    async def smembers(self, name):
        return set(self.sets.get(name, set()))

    async def set(self, name, value, ex=None):
        self.values[name] = value

    async def expire(self, *_args, **_kwargs):
        return True

    async def rpush(self, *_args, **_kwargs):
        return 1


def request(run_id="run_gateway1", idea_id="idea_gateway1"):
    return VerdictRequest(
        idea_id=idea_id,
        run_id=run_id,
        profile=profile(),
        scores=scores(),
        evidence=evidence(),
        estimated_hours=60,
    )


@pytest.mark.asyncio
async def test_discover_requires_saved_profile(monkeypatch):
    class Response:
        status_code = 404

        @staticmethod
        def json():
            return {"detail": "profile not found"}

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get(self, _url):
            return Response()

    monkeypatch.setattr(gateway.httpx, "AsyncClient", lambda **_kwargs: Client())
    with pytest.raises(HTTPException) as caught:
        await gateway.discover(DiscoverRequest(limit=1), uid="user1")
    assert caught.value.status_code == 409
    assert "save a profile" in caught.value.detail


@pytest.mark.asyncio
async def test_history_and_two_idea_comparison_are_owner_scoped(monkeypatch):
    store = MemoryRedis()
    monkeypatch.setattr(gateway, "redis", store)
    for idea_id in ("idea_gateway1", "idea_gateway2"):
        item = request(idea_id=idea_id)
        verdict = evaluate(item)
        await gateway._persist_idea("user1", idea_id, f"Idea {idea_id}", item.run_id, verdict)

    history = await gateway.ideas(uid="user1")
    compared = await gateway.compare(
        CompareRequest(idea_ids=["idea_gateway1", "idea_gateway2"]), uid="user1"
    )

    assert len(history.ideas) == 2
    assert len(compared.ideas) == 2
    assert compared.ideas[0].verdict.scores[0].evidence_ids == ["card_0#c0"]
    with pytest.raises(HTTPException) as caught:
        await gateway.versions("idea_gateway1", uid="user2")
    assert caught.value.status_code == 404


@pytest.mark.asyncio
async def test_supported_challenge_applies_exact_m11_adjustment(monkeypatch):
    candidate = request()
    old = evaluate(candidate)
    from libs.schemas.models import IdeaVersionRecord

    record = IdeaVersionRecord(
        version=old.version, text="Idea", run_id=candidate.run_id, verdict=old
    )
    monkeypatch.setattr(
        gateway, "_owned_idea", lambda *_: __import__("asyncio").sleep(0, result=({}, [record]))
    )
    monkeypatch.setattr(
        gateway,
        "_trace_verdict_request",
        lambda *_: __import__("asyncio").sleep(0, result=(candidate, old)),
    )
    monkeypatch.setattr(gateway, "_store_status", lambda *_: __import__("asyncio").sleep(0))
    monkeypatch.setattr(gateway, "_persist_idea", lambda *_: __import__("asyncio").sleep(0))
    monkeypatch.setattr(gateway, "_record_verdict", lambda *_: __import__("asyncio").sleep(0))

    async def fake_post(url, path, payload, timeout=15):
        if path == "/check":
            return {"results": [{"supported": True, "reason": "Supported by the cited source."}]}
        return evaluate(type(candidate).model_validate(payload)).model_dump(mode="json")

    monkeypatch.setattr(gateway, "_post_service", fake_post)
    response = await gateway.challenge(
        "idea_gateway1",
        ChallengeRequest(
            claim="Students report high costs",
            evidence_ids=[candidate.evidence[0].evidence_id],
            dimension=Dimension.DEMAND_PAIN,
        ),
        uid="user1",
    )

    assert response.supported
    before = next(score for score in old.scores if score.dimension == Dimension.DEMAND_PAIN)
    after = next(
        score for score in response.verdict.scores if score.dimension == Dimension.DEMAND_PAIN
    )
    assert before.score - after.score == 0.5
    assert before.confidence - after.confidence == pytest.approx(0.1)
    assert response.verdict.version == old.version + 1


@pytest.mark.asyncio
async def test_what_if_requires_an_engine_suggestion_and_creates_version_two(monkeypatch):
    candidate = request()
    suggestion = WhatWouldMakeGo(
        change="Improve competition score by 1 point",
        new_score=80,
        new_verdict="GO",
        dimension=Dimension.COMPETITION,
        score_delta=1,
    )
    old = evaluate(candidate).model_copy(update={"what_would_make_go": [suggestion]})
    from libs.schemas.models import IdeaVersionRecord

    record = IdeaVersionRecord(
        version=old.version, text="Idea", run_id=candidate.run_id, verdict=old
    )

    async def owned(*_):
        return {}, [record]

    async def trace(*_):
        return candidate, old

    async def no_op(*_):
        return None

    monkeypatch.setattr(gateway, "_owned_idea", owned)
    monkeypatch.setattr(gateway, "_trace_verdict_request", trace)
    monkeypatch.setattr(gateway, "_store_status", no_op)
    monkeypatch.setattr(gateway, "_persist_idea", no_op)
    monkeypatch.setattr(gateway, "_record_verdict", no_op)

    async def fake_post(url, path, payload, timeout=15):
        assert path == "/whatif"
        return apply_whatif(WhatIfVerdictRequest.model_validate(payload)).model_dump(mode="json")

    monkeypatch.setattr(gateway, "_post_service", fake_post)
    result = await gateway.whatif(
        "idea_gateway1", WhatIfRequest(change=suggestion.change), uid="user1"
    )

    assert result.version == 2
    assert result.what_if_change == suggestion.change
    changed = next(score for score in result.scores if score.dimension == Dimension.COMPETITION)
    assert changed.score == 5
