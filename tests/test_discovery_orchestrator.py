import asyncio

import pytest
from fastapi.testclient import TestClient
from libs.schemas.models import (
    Compute,
    DiscoverRequest,
    DiscoveryOrchestrationRequest,
    Goal,
    RunOrchestrationRequest,
    StudentProfile,
    ValidationPlanRequest,
)
from pydantic import ValidationError
from services.orchestrator import app as orchestrator
from services.validators import app as validators


def test_scalar_features_drop_provenance_lists():
    assert orchestrator._scalar_features(
        {
            "n_sources": 2,
            "trend_growth": 0.25,
            "cache_hit": False,
            "evidence_ids": ["chunk-1"],
        }
    ) == {"n_sources": 2, "trend_growth": 0.25, "cache_hit": False}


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
            return {
                "n_sources": 2,
                "n_platforms": 1,
                "trend_growth": 0.1,
                "cache_hit": False,
                "complaint_count": 1,
                "competitor_count": 0,
                "evidence_ids": ["chunk-1"],
            }
        if module == "M9":
            validated = ValidationPlanRequest.model_validate(payload)
            assert "evidence_ids" not in validated.computed_features
            assert validated.computed_features["n_platforms"] == 1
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


def test_validate_filters_m7_list_fields_and_satisfies_m9_contract(monkeypatch):
    async def fake_post(_client, module, path, payload):
        if module == "M4":
            return {"status": "ok", "sources": ["github"], "scheduled": False, "fetched": 1}
        if module == "M5":
            return {"status": "ok", "data": {"untrusted": True}}
        if module == "M6":
            return {"evidence": [_evidence()], "cache_hit": False}
        if module == "M7" and path == "/features":
            return {
                "n_sources": 1,
                "n_platforms": 1,
                "trend_growth": 0.25,
                "cache_hit": False,
                "complaint_count": 1,
                "competitor_count": 0,
                "evidence_ids": ["chunk-1"],
            }
        if module == "M9" and path == "/validate":
            validated = ValidationPlanRequest.model_validate(payload)
            assert "evidence_ids" not in validated.computed_features
            assert validated.computed_features == {
                "n_sources": 1,
                "n_platforms": 1,
                "trend_growth": 0.25,
                "cache_hit": False,
                "complaint_count": 1,
                "competitor_count": 0,
            }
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
        if module == "M11" and path == "/verdict":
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
        if module == "M13":
            return {"accepted": True}
        raise AssertionError((module, path))

    async def fake_event(*_args, **_kwargs):
        return None

    monkeypatch.setattr(orchestrator, "_post", fake_post)
    monkeypatch.setattr(orchestrator, "_event", fake_event)
    req = RunOrchestrationRequest(
        run_id="run_validate123",
        idea_id="idea_123",
        idea="A study planner that turns course deadlines into weekly plans",
        profile=StudentProfile(
            user_id="user-1",
            hours_per_week=10,
            weeks_available=12,
            team_size=1,
            compute=Compute.LAPTOP,
            goal=Goal.COURSE_PROJECT,
        ),
        event_callback="http://gateway:8000/internal/runs/run_validate123/events",
    )
    status = asyncio.run(orchestrator.validate(req))
    assert status.status == "complete", status.error
    assert status.result is not None
    assert status.result.verdict.value == "GO"


def test_m9_contract_still_rejects_non_scalar_computed_features():
    profile = StudentProfile(
        user_id="user-1",
        hours_per_week=10,
        weeks_available=12,
        team_size=1,
        compute=Compute.LAPTOP,
        goal=Goal.COURSE_PROJECT,
    )
    with pytest.raises(ValidationError):
        ValidationPlanRequest(
            idea="A study planner",
            profile=profile,
            run_id="run_bad422",
            evidence=[_evidence()],
            computed_features={"n_platforms": 1, "evidence_ids": ["chunk-1"]},
        )

    client = TestClient(validators.app)
    response = client.post(
        "/validate",
        json={
            "idea": "A study planner",
            "profile": profile.model_dump(mode="json"),
            "run_id": "run_bad422",
            "evidence": [_evidence()],
            "computed_features": {"n_platforms": 1, "evidence_ids": ["chunk-1"]},
        },
    )
    assert response.status_code == 422
