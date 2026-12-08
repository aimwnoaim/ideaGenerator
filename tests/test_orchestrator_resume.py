import sys

import pytest
from libs.schemas.models import (
    Dimension,
    FeatureResponse,
    RunOrchestrationRequest,
    SearchResponse,
    ValidationPlanResponse,
)
from pydantic import TypeAdapter
from services.orchestrator import app as orchestrator
from services.verdict.engine import evaluate

from tests.helpers import evidence, profile, scores


class StateRedis:
    def __init__(self):
        self.values = {}

    async def get(self, key: str):
        return self.values.get(key)

    async def setex(self, key: str, _ttl: int, value: str):
        self.values[key] = value

    async def delete(self, key: str):
        self.values.pop(key, None)


@pytest.mark.asyncio
@pytest.mark.skipif(
    sys.platform == "win32",
    reason="The Windows asyncio proactor cannot initialize its socketpair in this runner.",
)
async def test_validate_retry_uses_saved_result_without_repeating_service_calls(monkeypatch):
    calls = []
    items = evidence()

    async def post(_client, module, path, payload):
        calls.append((module, path))
        if (module, path) == ("M6", "/search"):
            return SearchResponse(evidence=items, cache_hit=False).model_dump(mode="json")
        if (module, path) == ("M7", "/features"):
            return FeatureResponse(
                n_sources=3,
                n_platforms=3,
                trend_growth=0.1,
                cache_hit=False,
                complaint_count=3,
                evidence_ids=[item.evidence_id for item in items],
            ).model_dump(mode="json")
        if (module, path) == ("M9", "/validate"):
            assert "evidence_ids" not in payload["computed_features"]
            assert all(
                isinstance(value, str | int | float | bool)
                for value in payload["computed_features"].values()
            )
            return ValidationPlanResponse(
                scorers=[dimension.value for dimension in Dimension],
                parallel=True,
                scores=scores(),
                estimated_hours=80,
            ).model_dump(mode="json")
        if (module, path) == ("M11", "/verdict"):
            from libs.schemas.models import VerdictRequest

            return evaluate(VerdictRequest.model_validate(payload)).model_dump(mode="json")
        raise AssertionError(f"Unexpected module call {module}{path}")

    async def no_trace(*_args, **_kwargs):
        return None

    async def no_event(*_args, **_kwargs):
        return None

    redis = StateRedis()
    monkeypatch.setattr(orchestrator, "redis", redis)
    monkeypatch.setattr(orchestrator, "_post", post)
    monkeypatch.setattr(orchestrator, "_trace", no_trace)
    monkeypatch.setattr(orchestrator, "_event", no_event)

    req = RunOrchestrationRequest(
        run_id="run_resume",
        idea_id="idea_resume",
        idea="A sufficiently specific student idea",
        profile=profile(),
        event_callback=TypeAdapter(orchestrator.HttpUrl).validate_python(
            "http://gateway:8000/internal/runs/run_resume/events"
        ),
    )

    first = await orchestrator.validate(req)
    calls_after_first = len(calls)
    second = await orchestrator.validate(req)

    assert first.status == second.status == "complete"
    assert first.result == second.result
    assert len(calls) == calls_after_first
    assert calls == [
        ("M6", "/search"),
        ("M7", "/features"),
        ("M9", "/validate"),
        ("M11", "/verdict"),
    ]
