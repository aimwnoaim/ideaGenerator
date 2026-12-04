import json
from pathlib import Path

import pytest
from fastapi import HTTPException
from libs.schemas.models import (
    ClaimCheckResponse,
    ClaimCheckResult,
    ExistingProduct,
    Goal,
    IdeaGap,
    IdeaGenerationRequest,
    StudentProfile,
)
from services.ideation import app as ideation

from tests.helpers import evidence, profile

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "ideation_responses.jsonl"
RECORDED = {
    item["case"]: item
    for item in (json.loads(line) for line in FIXTURE_PATH.read_text(encoding="utf-8").splitlines())
}


def request(
    *,
    student: StudentProfile | None = None,
    products: list[ExistingProduct] | None = None,
) -> IdeaGenerationRequest:
    records = evidence(3)
    return IdeaGenerationRequest(
        profile=student or profile(),
        niche="education and independent learning",
        gaps=[
            IdeaGap(
                problem="Tutors struggle to spot recurring learner problems.",
                evidence_ids=[records[0].evidence_id],
                competitor_density=1,
            )
        ],
        evidence=records,
        existing_products=products or [],
        run_id="run_ideation",
    )


def record_backend(monkeypatch, skeptic_case: str = "empty_skeptic") -> list[dict]:
    calls: list[dict] = []

    def invoke(agent, context, _run_id, _step_id):
        calls.append({"agent": agent, "context": context})
        if agent == "ideator":
            interests = context["profile"]["interests"]
            case = "climate_ideator" if "climate" in interests else "education_ideator"
        elif agent == "gap_analyst":
            title = context["ideas"][0]["title"]
            case = (
                "climate_gap_analyst"
                if title == "Home Energy Habit Coach"
                else "education_gap_analyst"
            )
        else:
            case = skeptic_case
        return ideation.Completion(
            content=RECORDED[case]["content"],
            model="recorded-fixture@v1",
            tokens_in=120,
            tokens_out=50,
            latency_ms=1,
            retries=0,
        ), RECORDED[case]["content"]

    monkeypatch.setattr(ideation, "_agent_json", invoke)
    monkeypatch.setattr(
        ideation,
        "_critic_check",
        lambda claims, _ids: ClaimCheckResponse(
            results=[
                ClaimCheckResult(
                    claim=claim["claim"],
                    supported=True,
                    evidence_ids=claim["evidence_ids"],
                    reason="Recorded critic response supports the objection.",
                )
                for claim in claims
            ]
        ),
    )
    monkeypatch.setattr(ideation, "_write_trace", lambda _record: None)
    return calls


def test_same_niche_generates_profile_conditioned_ideas(monkeypatch):
    calls = record_backend(monkeypatch)
    education = ideation.generate(request())
    climate_profile = profile().model_copy(
        update={"interests": ["climate"], "goal": Goal.PORTFOLIO}
    )
    climate = ideation.generate(request(student=climate_profile))

    assert education.ideas[0].title == "Tutor Feedback Planner"
    assert climate.ideas[0].title == "Home Energy Habit Coach"
    assert all("user_id" not in call["context"]["profile"] for call in calls)
    assert {call["agent"] for call in calls} == {"ideator", "gap_analyst", "skeptic"}


def test_supported_skeptic_objection_drops_idea(monkeypatch):
    record_backend(monkeypatch, "defeated_skeptic")
    result = ideation.generate(request())

    assert result.ideas == []
    assert result.defeated_ideas == ["Tutor Feedback Planner"]
    assert result.rounds == 3


def test_renamed_existing_product_with_same_customer_and_features_is_dropped(monkeypatch):
    products = [
        ExistingProduct(
            card_id="card_2",
            name="TutorFlow",
            customer="Independent tutors",
            core_features=["task scheduling", "calendar sync"],
            evidence_ids=["card_2#c0"],
        )
    ]
    record_backend(monkeypatch)

    def renamed_copy(agent, context, _run_id, _step_id):
        if agent == "ideator":
            item = {
                "title": "Tutor Scheduler Plus",
                "problem": "Independent tutors struggle to organize weekly lesson work.",
                "customer": "Independent tutors",
                "solution": "A tool offers task scheduling and calendar sync for tutors.",
                "differentiator": "A narrower interface for small tutor teams.",
                "niche_tags": ["education"],
                "required_skills": ["python"],
                "estimated_hours": 60,
                "gap_evidence_ids": ["card_0#c0"],
                "evidence_ids": ["card_0#c0", "card_2#c0"],
            }
            content = json.dumps({"ideas": [item]})
        elif agent == "gap_analyst":
            content = json.dumps(
                {
                    "analyses": [
                        {
                            "idea_title": "Tutor Scheduler Plus",
                            "missing_capability": "A clear shared task view for lesson planning.",
                            "user_complaint": "Tutors say weekly planning takes too long.",
                            "evidence_ids": ["card_0#c0"],
                        }
                    ]
                }
            )
        else:
            content = RECORDED["empty_skeptic"]["content"]
        return ideation.Completion(content, "recorded-fixture@v1", 1, 1, 1, 0), content

    monkeypatch.setattr(ideation, "_agent_json", renamed_copy)
    result = ideation.generate(request(products=products))

    assert result.ideas == []
    assert result.defeated_ideas == ["Tutor Scheduler Plus"]


def test_idea_outside_profile_hours_is_dropped(monkeypatch):
    record_backend(monkeypatch)
    student = profile(hours_per_week=2).model_copy(update={"weeks_available": 4})
    result = ideation.generate(request(student=student))

    assert result.ideas == []
    assert "Tutor Feedback Planner" in result.defeated_ideas


def test_model_output_with_fabricated_evidence_is_rejected(monkeypatch):
    calls = record_backend(monkeypatch)
    previous = ideation._agent_json

    def bad_citation(agent, context, run_id, step_id):
        completion, content = previous(agent, context, run_id, step_id)
        if agent == "ideator":
            value = json.loads(content)
            value["ideas"][0]["evidence_ids"] = ["card_999#c9"]
            content = json.dumps(value)
            return completion, content
        return completion, content

    monkeypatch.setattr(ideation, "_agent_json", bad_citation)
    with pytest.raises(HTTPException) as exc:
        ideation.generate(request())
    assert exc.value.status_code == 502
    assert calls


def test_preferred_model_retries_once_then_uses_open_ollama_fallback(monkeypatch):
    calls: list[str] = []

    def completion(model, _system, _user, _timeout):
        calls.append(model)
        if model == "small-open":
            raise httpx.ConnectError("model unavailable")
        return '{"objections":[]}', 12, 4

    import httpx

    monkeypatch.setenv("IDEATION_MODEL", "small-open")
    monkeypatch.setenv("OLLAMA_FALLBACK_MODEL", "large-open")
    monkeypatch.setattr(ideation, "_ollama_completion", completion)
    monkeypatch.setattr(ideation, "_write_trace", lambda _record: None)

    result = ideation._invoke("skeptic", {"fixture": True}, "run_ideation", 13)

    assert calls == ["small-open", "small-open", "large-open"]
    assert result.model == "large-open"
    assert result.retries == 2


def test_invalid_agent_json_retries_before_using_fallback(monkeypatch):
    calls: list[str] = []

    def completion(model, _system, _user, _timeout):
        calls.append(model)
        if model == "small-open":
            return "{invalid json", 10, 2
        return RECORDED["empty_skeptic"]["content"], 11, 3

    monkeypatch.setenv("IDEATION_MODEL", "small-open")
    monkeypatch.setenv("OLLAMA_FALLBACK_MODEL", "large-open")
    monkeypatch.setattr(ideation, "_ollama_completion", completion)
    monkeypatch.setattr(ideation, "_write_trace", lambda _record: None)

    result = ideation._invoke("skeptic", {"fixture": True}, "run_ideation", 13)

    assert calls == ["small-open", "small-open", "large-open"]
    assert json.loads(result.content) == {"objections": []}
