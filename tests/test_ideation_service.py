import pytest
from fastapi.testclient import TestClient
from libs.schemas.models import (
    Compute,
    EvidenceItem,
    Goal,
    IdeaGap,
    IdeaGenerationRequest,
    StudentProfile,
)
from pydantic import ValidationError
from services.ideation import app as ideation


def _request():
    profile = StudentProfile(
        user_id="user-1",
        skills=["python"],
        hours_per_week=10,
        weeks_available=12,
        team_size=1,
        compute=Compute.LAPTOP,
        goal=Goal.COURSE_PROJECT,
    )
    evidence = EvidenceItem(
        evidence_id="chunk-1",
        card_id="card-1",
        quote="Small food co-ops struggle to coordinate local deliveries.",
        source="survey report",
        url="https://example.com/report",
        retrieved_at="2026-12-06T00:00:00Z",
    )
    return IdeaGenerationRequest(
        profile=profile,
        niche="local delivery",
        gaps=[
            IdeaGap(
                problem="Co-ops need better delivery coordination.",
                evidence_ids=["chunk-1"],
                competitor_density=1,
            )
        ],
        evidence=[evidence],
    )


def test_ideation_rejects_gap_ids_without_matching_evidence():
    request = _request().model_dump(mode="json")
    request["gaps"][0]["evidence_ids"] = ["missing-chunk"]
    response = TestClient(ideation.app).post("/generate", json=request)
    assert response.status_code == 422
    assert "every gap citation" in response.json()["detail"]


def test_ideation_contract_requires_gaps_and_bounded_evidence():
    request = _request().model_dump(mode="json")
    request["evidence"][0]["quote"] = "x" * 8001
    with pytest.raises(ValidationError):
        IdeaGenerationRequest.model_validate(request)
