"""M9 runs four logical validator agents and six evidence-grounded dimension scores."""

import asyncio
import os

import httpx
from fastapi import HTTPException
from libs.schemas.models import (
    Dimension,
    DimensionScore,
    ScoreRequest,
    ValidationPlanRequest,
    ValidationPlanResponse,
)
from services.module_api import create_module

M10_URL = os.getenv("M10_URL", "http://scorer:8000")
M6_URL = os.getenv("M6_URL", "http://kb:8000")
DIMENSIONS: tuple[Dimension, ...] = tuple(Dimension)


def estimate_build_hours(idea: str, profile) -> float:
    """Stable heuristic; the profile comparison is performed by M11 gates."""
    words = len(idea.split())
    base = 40 + min(words, 120) * 1.5
    keywords = {"marketplace": 35, "payments": 30, "ai": 25, "mobile": 20, "integrate": 15}
    lower = idea.lower()
    base += sum(hours for key, hours in keywords.items() if key in lower)
    skill_bonus = min(20, 4 * len(profile.skills))
    return float(max(20, round(base - skill_bonus, 1)))


def _named_blocker(evidence) -> str | None:
    terms = ("illegal", "consent", "privacy", "sensitive data", "safety", "prohibited", "ban")
    for item in evidence:
        quote = item.quote.lower()
        if any(term in quote for term in terms):
            return (
                f"Potential legal, privacy, safety, or platform blocker cited by {item.evidence_id}"
            )
    return None


def _duplicate_product(evidence) -> str | None:
    for item in evidence:
        if any(
            term in item.quote.lower()
            for term in ("competitor", "alternative", "similar product", "marketplace")
        ):
            return f"Potential same-user product cited by {item.evidence_id}"
    return None


async def validate(payload: ValidationPlanRequest) -> ValidationPlanResponse:
    if not payload.evidence:
        raise HTTPException(422, "validators abstain without evidence")

    async def lookup_competitors() -> str | None:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(
                f"{M6_URL}/competitors", json={"idea": payload.idea, "limit": 10}
            )
            response.raise_for_status()
        candidates = response.json().get("candidates", [])
        if not candidates:
            return None
        candidate = candidates[0]
        return f"{candidate['name']} (same-user candidate; evidence {candidate['evidence']['evidence_id']})"

    estimated_hours = estimate_build_hours(payload.idea, payload.profile)
    available_hours = (
        payload.profile.hours_per_week * payload.profile.weeks_available * payload.profile.team_size
    )

    async def score_dimension(dimension: Dimension) -> DimensionScore:
        features = dict(payload.computed_features)
        if dimension == Dimension.FEASIBILITY:
            features.update(
                {
                    "estimated_build_hours": estimated_hours,
                    "available_hours": available_hours,
                    "hours_gap": available_hours - estimated_hours,
                    "skill_count": len(payload.profile.skills),
                }
            )
        request = ScoreRequest(
            dimension=dimension,
            rubric=f"{dimension.value}@v2",
            idea=payload.idea,
            evidence=payload.evidence,
            run_id=payload.run_id,
            computed_features=features,
        )
        try:
            async with httpx.AsyncClient(timeout=100) as client:
                response = await client.post(
                    f"{M10_URL}/score", json=request.model_dump(mode="json")
                )
                response.raise_for_status()
            return DimensionScore.model_validate(response.json())
        except (httpx.HTTPError, ValueError) as exc:
            raise HTTPException(503, f"{dimension.value} scorer unavailable") from exc

    async def score_all() -> list[DimensionScore]:
        results = await asyncio.gather(
            *(score_dimension(dimension) for dimension in DIMENSIONS), return_exceptions=True
        )
        failures = [
            f"{dimension.value}: {type(result).__name__}"
            for dimension, result in zip(DIMENSIONS, results, strict=True)
            if isinstance(result, BaseException)
        ]
        if failures:
            raise HTTPException(503, "scorer failures: " + "; ".join(failures))
        return [result for result in results if isinstance(result, DimensionScore)]

    try:
        scores, duplicate_product = await asyncio.wait_for(
            asyncio.gather(score_all(), lookup_competitors()), timeout=110
        )
    except TimeoutError as exc:
        raise HTTPException(504, "validation scorer timeout") from exc
    return ValidationPlanResponse(
        scorers=["demand_pain", "competition_differentiation", "feasibility", "risk_learning"],
        parallel=True,
        scores=scores,
        estimated_hours=estimated_hours,
        risk_blocker=_named_blocker(payload.evidence),
        duplicate_product=duplicate_product or _duplicate_product(payload.evidence),
    )


app = create_module("M9", "M9 Validation Agents", {"/validate": validate})
