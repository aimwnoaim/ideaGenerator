import sys

import pytest
from libs.schemas.models import Compute, Goal, StudentProfile
from services.validators.app import _duplicate_product, _named_blocker, estimate_build_hours

from tests.helpers import evidence


def profile(skills=None):
    return StudentProfile(
        user_id="student",
        hours_per_week=10,
        weeks_available=4,
        team_size=1,
        compute=Compute.LAPTOP,
        goal=Goal.COURSE_PROJECT,
        skills=skills or [],
    )


def test_effort_estimate_is_deterministic_and_skill_sensitive():
    idea = "Build an AI marketplace mobile app"
    assert estimate_build_hours(idea, profile()) == estimate_build_hours(idea, profile())
    assert estimate_build_hours(idea, profile(["python", "react"])) < estimate_build_hours(
        idea, profile()
    )


def test_risk_and_competitor_flags_name_the_citing_evidence():
    items = evidence()
    items[0] = items[0].model_copy(
        update={"quote": "A similar product competitor has privacy and consent issues."}
    )
    assert items[0].evidence_id in _named_blocker(items)
    assert items[0].evidence_id in _duplicate_product(items)


def test_no_evidence_is_not_a_scoring_input():
    assert _named_blocker([]) is None
    assert _duplicate_product([]) is None


@pytest.mark.skipif(
    sys.platform == "win32",
    reason="Windows asyncio task scheduling stalls under this host runtime; enabled on Linux CI",
)
@pytest.mark.asyncio
async def test_m9_requests_six_dimensions_in_parallel_and_returns_effort(monkeypatch):
    import services.validators.app as validators
    from libs.schemas.models import ValidationPlanRequest

    class Response:
        def __init__(self, body):
            self.body = body

        def raise_for_status(self):
            pass

        def json(self):
            return self.body

    class Client:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, url, json):
            if url.endswith("/competitors"):
                return Response({"candidates": []})
            return Response(
                {
                    "dimension": json["dimension"],
                    "score": 3,
                    "confidence": 0.7,
                    "evidence_ids": [x["evidence_id"] for x in json["evidence"]],
                    "features": {},
                    "reason": "Cited evidence supports this draft score.",
                    "rubric_version": json["rubric"],
                    "model": "test",
                }
            )

    monkeypatch.setattr(validators.httpx, "AsyncClient", Client)
    result = await validators.validate(
        ValidationPlanRequest(
            idea="Build an AI marketplace mobile app",
            profile=profile(["python"]),
            run_id="run_validation",
            evidence=evidence(),
        )
    )
    assert len(result.scores) == 6
    assert result.parallel is True
    assert result.estimated_hours > 0
    assert {score.dimension for score in result.scores} == set(
        __import__("libs.schemas.models", fromlist=["Dimension"]).Dimension
    )
