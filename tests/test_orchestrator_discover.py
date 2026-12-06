import sys
from datetime import UTC, datetime

import pytest
from libs.schemas.models import (
    Compute,
    DiscoverRequest,
    DiscoveryOrchestrationRequest,
    Goal,
    RunStatus,
    Stability,
    StudentProfile,
    Verdict,
    VerdictName,
)
from services.orchestrator import app as orchestrator
from services.orchestrator.state import RunState


@pytest.mark.asyncio
@pytest.mark.skipif(
    sys.platform == "win32",
    reason="The Windows asyncio proactor cannot initialize its socketpair in this runner.",
)
async def test_discover_runs_ranked_niche_through_m8_and_validation(monkeypatch):
    profile = StudentProfile(
        user_id="user-1",
        skills=["python"],
        hours_per_week=8,
        weeks_available=12,
        team_size=1,
        compute=Compute.LAPTOP,
        goal=Goal.COURSE_PROJECT,
        interests=["education"],
        profile_version=2,
    )
    evidence = {
        "evidence_id": "ev-1",
        "card_id": "card-1",
        "quote": "Students report a difficult and manual process for finding tutors.",
        "source": "test-source",
        "url": "https://evidence.example/item",
        "retrieved_at": datetime.now(UTC).isoformat(),
    }
    generated_idea = {
        "title": "Tutor Match Planner",
        "problem": "Students struggle to find a tutor with matching availability.",
        "customer": "University students",
        "solution": "A schedule aware matching planner for campus tutors.",
        "differentiator": "Uses course and schedule context to improve matches.",
        "niche_tags": ["education"],
        "required_skills": ["python"],
        "estimated_hours": 30,
        "gap_evidence_ids": ["ev-1"],
        "evidence_ids": ["ev-1"],
        "gap_analysis": {
            "idea_title": "Tutor Match Planner",
            "missing_capability": "Existing tools omit campus availability.",
            "user_complaint": "Scheduling across campus tutors is difficult.",
            "evidence_ids": ["ev-1"],
        },
    }

    async def fake_get(_client, module, path):
        assert module == "M2"
        assert path == "/users/user-1/profile"
        return profile.model_dump(mode="json")

    async def fake_post(_client, module, path, _payload):
        if (module, path) == ("M7", "/niches"):
            return {
                "niches": [
                    {
                        "id": "niche-1",
                        "name": "Campus Tutoring",
                        "size": 20,
                        "trend_slope": 0.5,
                        "trend": "rising",
                        "mentions": 40,
                    }
                ]
            }
        if (module, path) == ("M7", "/gaps"):
            return {
                "gaps": [
                    {
                        "problem": "Students report a difficult process finding tutors.",
                        "evidence_ids": ["ev-1"],
                        "competitor_density": 0,
                        "niche_id": 1,
                    }
                ]
            }
        if (module, path) == ("M6", "/search"):
            return {"evidence": [evidence], "cache_hit": False}
        if (module, path) == ("M6", "/competitors"):
            return {"candidates": []}
        if (module, path) == ("M8", "/generate"):
            return {
                "ideas": [generated_idea],
                "evidence_ids": ["ev-1"],
                "rounds": 1,
                "defeated_ideas": [],
                "prompt_version": "ideation@v1",
                "model": "fixture-model",
            }
        raise AssertionError(f"unexpected service call: {module}{path}")

    async def fake_save_state(_run: RunState):
        return None

    async def fake_event(*_args, **_kwargs):
        return None

    async def fake_trace(*_args, **_kwargs):
        return None

    async def fake_validate(req):
        assert req.profile.profile_version == 2
        assert "Tutor Match Planner" in req.idea
        # Bypass Verdict's deep result validation here; this test isolates M3 wiring.
        checked_verdict = Verdict.model_construct(
            idea_id="idea-1",
            version=1,
            run_id=req.run_id,
            verdict=VerdictName.GO,
            stability=Stability.STABLE,
            score=82.0,
        )
        return RunStatus(run_id=req.run_id, status="complete", result=checked_verdict)

    monkeypatch.setattr(orchestrator, "_get", fake_get)
    monkeypatch.setattr(orchestrator, "_post", fake_post)
    monkeypatch.setattr(orchestrator, "_save_state", fake_save_state)
    monkeypatch.setattr(orchestrator, "_event", fake_event)
    monkeypatch.setattr(orchestrator, "_trace", fake_trace)
    monkeypatch.setattr(orchestrator, "validate", fake_validate)

    response = await orchestrator.discover(
        DiscoveryOrchestrationRequest(
            run_id="run_discover1",
            user_id="user-1",
            request=DiscoverRequest(niche="Campus Tutoring", limit=1),
        )
    )

    assert response.status == "complete"
    assert len(response.ideas) == 1
    assert response.ideas[0].idea.title == "Tutor Match Planner"
    assert response.ideas[0].verdict.verdict == VerdictName.GO
    assert response.ideas[0].short_reason.startswith("GO: 82.0/100")
