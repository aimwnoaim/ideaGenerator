import pytest
from libs.schemas.models import (
    Compute,
    EvidenceItem,
    Goal,
    StudentProfile,
    ValidationPlanRequest,
)
from pydantic import ValidationError
from services.orchestrator.app import _scalar_features


def test_m9_contract_rejects_non_scalar_computed_features():
    profile = StudentProfile(
        user_id="user-1",
        hours_per_week=10,
        weeks_available=12,
        team_size=1,
        compute=Compute.LAPTOP,
        goal=Goal.COURSE_PROJECT,
    )
    evidence = EvidenceItem(
        evidence_id="chunk-1",
        card_id="card-1",
        quote="Evidence excerpt supports this plan.",
        source="test",
        url="https://example.com/item",
        retrieved_at="2026-12-06T00:00:00Z",
    )
    with pytest.raises(ValidationError):
        ValidationPlanRequest(
            idea="A study planner",
            profile=profile,
            run_id="run_bad422",
            evidence=[evidence],
            computed_features={"n_platforms": 1, "evidence_ids": ["chunk-1"]},
        )


def test_orchestrator_filters_m7_provenance_before_m9():
    features = {
        "n_platforms": 1,
        "trend_growth": 0.25,
        "cache_hit": False,
        "evidence_ids": ["chunk-1"],
    }
    filtered = _scalar_features(features)
    assert filtered == {"n_platforms": 1, "trend_growth": 0.25, "cache_hit": False}
