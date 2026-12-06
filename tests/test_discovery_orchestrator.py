import asyncio

from libs.schemas.models import (
    Compute,
    DiscoverRequest,
    DiscoveryOrchestrationRequest,
    Goal,
    StudentProfile,
)
from services.orchestrator import app as orchestrator


def _evidence():
    return {
        "evidence_id": "chunk-1",
        "card_id": "card-1",
        "quote": "Small teams struggle to coordinate local food deliveries.",
        "source": "github",
        "url": "https://example.com/card-1",
        "retrieved_at": "2026-12-06T00:00:00Z",
    }


def test_discover_returns_ranked_scored_ideas(monkeypatch):
    async def fake_post(_client, module, path, payload):
        if module == "M7" and path == "/niches":
            return {"niches": [{"name": "local delivery"}]}
        if module == "M6":
            return {"evidence": [_evidence()]}
        if module == "M8":
            return {"ideas": ["A shared dispatch tool for neighborhood food co-ops"]}
        if module == "M7":
            return {"n_platforms": 1}
        if module == "M9":
            return {
                "scorers": ["recorded"],
                "parallel": True,
                "scores": [
                    {
                        "dimension": dimension,
                        "score": 4,
                        "confidence": 0.8,
                        "evidence_ids": ["chunk-1"],
                        "reason": "supported",
                        "rubric_version": "rubrics@v2",
                        "model": "recorded",
                    }
                    for dimension in (
                        "demand_pain",
                        "competition",
                        "differentiation",
                        "feasibility",
                        "risk",
                        "learning",
                    )
                ],
                "estimated_hours": 40,
            }
        if module == "M11":
            return {
                "idea_id": payload["idea_id"],
                "version": 1,
                "run_id": payload["run_id"],
                "verdict": "GO",
                "stability": "STABLE",
                "score": 80,
                "confidence": 0.8,
                "gates": {
                    "evidence": "pass",
                    "feasibility": "pass",
                    "risk": "pass",
                    "duplicate": "pass",
                },
                "weights": {
                    dimension: 1 / 6
                    for dimension in (
                        "demand_pain",
                        "competition",
                        "differentiation",
                        "feasibility",
                        "risk",
                        "learning",
                    )
                },
                "thresholds": {"T_go": 70, "T_no": 50, "floor": 1.5},
                "scores": payload["scores"],
                "evidence": payload["evidence"],
                "estimated_hours": 40,
                "sensitivity": {"runs": 14, "flipped": 0},
                "versions": {"engine": "m11@v2"},
            }
        raise AssertionError((module, path))

    monkeypatch.setattr(orchestrator, "_post", fake_post)
    request = DiscoveryOrchestrationRequest(
        run_id="run_discover123",
        user_id="user-1",
        request=DiscoverRequest(limit=5),
        profile=StudentProfile(
            user_id="user-1",
            hours_per_week=10,
            weeks_available=12,
            team_size=1,
            compute=Compute.LAPTOP,
            goal=Goal.COURSE_PROJECT,
        ),
    )
    result = asyncio.run(orchestrator.discover(request))
    assert result.status != "failed", result.error
    assert result.status == "complete"
    assert result.ideas[0]["verdict"]["score"] == 80
    assert result.ideas[0]["verdict"]["evidence"][0]["evidence_id"] == "chunk-1"


def test_discover_returns_insufficient_evidence(monkeypatch):
    async def fake_post(_client, module, _path, _payload):
        if module == "M7":
            return {"niches": []}
        raise AssertionError(module)

    monkeypatch.setattr(orchestrator, "_post", fake_post)
    request = DiscoveryOrchestrationRequest(
        run_id="run_discover456",
        user_id="user-1",
        request=DiscoverRequest(limit=3),
        profile=StudentProfile(
            user_id="user-1",
            hours_per_week=10,
            weeks_available=12,
            team_size=1,
            compute=Compute.LAPTOP,
            goal=Goal.COURSE_PROJECT,
        ),
    )
    result = asyncio.run(orchestrator.discover(request))
    assert result.status == "insufficient_evidence"
    assert result.ideas == []


def test_discover_service_error_is_returned_as_failure(monkeypatch):
    async def fake_post(*_args, **_kwargs):
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(orchestrator, "_post", fake_post)
    request = DiscoveryOrchestrationRequest(
        run_id="run_discover789",
        user_id="user-1",
        request=DiscoverRequest(niche="payments", limit=1),
        profile=StudentProfile(
            user_id="user-1",
            hours_per_week=10,
            weeks_available=12,
            team_size=1,
            compute=Compute.LAPTOP,
            goal=Goal.COURSE_PROJECT,
        ),
    )
    result = asyncio.run(orchestrator.discover(request))
    assert result.status == "failed"
    assert "database unavailable" in result.error
