from datetime import UTC, datetime

from libs.schemas.models import Dimension, DimensionScore, EvidenceItem, Goal, StudentProfile


def evidence(count: int = 3) -> list[EvidenceItem]:
    sources = ["hackernews", "github", "producthunt", "hackernews"]
    return [
        EvidenceItem(
            evidence_id=f"card_{i}#c0",
            card_id=f"card_{i}",
            quote="A public user describes the problem.",
            source=sources[i],
            url=f"https://example.com/{i}",
            retrieved_at=datetime.now(UTC),
        )
        for i in range(count)
    ]


def profile(goal: Goal = Goal.STARTUP, hours_per_week: int = 10) -> StudentProfile:
    return StudentProfile(
        user_id="u-test",
        skills=["python"],
        hours_per_week=hours_per_week,
        weeks_available=12,
        team_size=1,
        compute="laptop",
        goal=goal,
        interests=["education"],
    )


def scores(value: float = 4.0, confidence: float = 0.9) -> list[DimensionScore]:
    return [
        DimensionScore(
            dimension=d,
            score=value,
            confidence=confidence,
            evidence_ids=["card_0#c0"],
            features={"n_sources": 3},
            reason="Public evidence supports this score.",
            rubric_version=f"{d.value}@v2",
            model="recorded-response@v2",
        )
        for d in Dimension
    ]
