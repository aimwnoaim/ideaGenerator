import json
from datetime import UTC, date, datetime
from pathlib import Path

import jsonschema
from libs.schemas.models import (
    AuthResponse,
    Dimension,
    DimensionScore,
    EvidenceItem,
    Goal,
    IdeaCard,
    ProfileUpdate,
    ProgressEvent,
    RegisterRequest,
    StudentProfile,
    TraceKind,
    TraceRecord,
)


def test_guide_sample_contracts_validate_and_export_schemas():
    profile = StudentProfile(
        user_id="u_12",
        skills=["python", "react"],
        hours_per_week=10,
        weeks_available=12,
        team_size=2,
        compute="laptop",
        goal="course_project",
        interests=["education"],
    )
    evidence = EvidenceItem(
        evidence_id="card_8f21#c2",
        card_id="card_8f21",
        quote="Export is slow",
        source="hackernews",
        url="https://news.ycombinator.com/item?id=1",
        retrieved_at=datetime.now(UTC),
    )
    score = DimensionScore(
        dimension=Dimension.DEMAND_PAIN,
        score=3.5,
        confidence=0.7,
        evidence_ids=[evidence.evidence_id],
        features={"n_sources": 4, "trend_growth": 0.31},
        reason="Short explanation citing card_8f21#c2",
        rubric_version="demand_pain@v3",
        model="scorer@v2",
    )
    card = IdeaCard(
        id="card_8f21",
        name="ExampleApp",
        summary="A public tool",
        problem="A recurring problem",
        customer="Developers",
        niche_tags=["devtools"],
        source="hackernews",
        url="https://example.com",
        published_at=date(2026, 3, 2),
        fetched_at=date(2026, 11, 10),
        text="Cleaned text",
    )
    trace = TraceRecord(
        run_id="run_90",
        step_id=12,
        parent_step=9,
        agent="competition_scorer",
        kind=TraceKind.TOOL_CALL,
        tool="search_kb",
        input="query",
        output="result",
        tokens_in=812,
        tokens_out=140,
        cost_usd=0.0004,
        latency_ms=930,
        retries=0,
        model="scorer@v2",
        cache_hit=False,
    )
    samples = [
        (IdeaCard, card),
        (StudentProfile, profile),
        (EvidenceItem, evidence),
        (DimensionScore, score),
        (TraceRecord, trace),
        (
            ProgressEvent,
            ProgressEvent(
                run_id="run_0123456789abcdef",
                agent="approval_gate",
                kind="approval_required",
                message="Deep search estimate",
                estimated_cost_usd=0.08,
            ),
        ),
        (
            RegisterRequest,
            RegisterRequest(email="student@example.edu", password="a-long-password-123"),
        ),
        (AuthResponse, AuthResponse(access_token="token")),
        (
            ProfileUpdate,
            ProfileUpdate(
                skills=[],
                hours_per_week=10,
                weeks_available=12,
                team_size=1,
                compute="laptop",
                goal=Goal.COURSE_PROJECT,
                interests=[],
            ),
        ),
    ]
    repo = Path(__file__).resolve().parents[1]
    for model, sample in samples:
        schema_path = repo / "schemas" / f"{model.__name__}.schema.json"
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator(schema).validate(sample.model_dump(mode="json"))
        model.model_validate(sample.model_dump(mode="json"))
