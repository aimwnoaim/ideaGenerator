"""Deterministic verdict rules. No language model is imported or called here."""

import json
import os
from pathlib import Path

from libs.schemas.models import (
    Dimension,
    DimensionScore,
    GateResults,
    GateStatus,
    Sensitivity,
    Stability,
    Thresholds,
    Verdict,
    VerdictName,
    VerdictRequest,
    WhatWouldMakeGo,
)

DEFAULT_WEIGHTS: dict[str, dict[Dimension, float]] = {
    "startup": {
        Dimension.DEMAND_PAIN: 25,
        Dimension.COMPETITION: 20,
        Dimension.DIFFERENTIATION: 20,
        Dimension.FEASIBILITY: 15,
        Dimension.RISK: 15,
        Dimension.LEARNING: 5,
    },
    "portfolio": {
        Dimension.DEMAND_PAIN: 15,
        Dimension.COMPETITION: 15,
        Dimension.DIFFERENTIATION: 15,
        Dimension.FEASIBILITY: 25,
        Dimension.RISK: 10,
        Dimension.LEARNING: 20,
    },
    "course_project": {
        Dimension.DEMAND_PAIN: 10,
        Dimension.COMPETITION: 10,
        Dimension.DIFFERENTIATION: 15,
        Dimension.FEASIBILITY: 35,
        Dimension.RISK: 10,
        Dimension.LEARNING: 20,
    },
}
THRESHOLDS = Thresholds()
REQUIRED: tuple[Dimension, ...] = tuple(Dimension)


def load_config() -> tuple[dict[str, dict[Dimension, float]], Thresholds]:
    config_path = Path(os.getenv("DECISION_CONFIG", "config/decision.json"))
    if not config_path.exists():
        return DEFAULT_WEIGHTS, THRESHOLDS
    raw = json.loads(config_path.read_text(encoding="utf-8"))
    weights = {
        goal: {Dimension(key): float(value) for key, value in group.items()}
        for goal, group in raw["weights"].items()
    }
    if any(abs(sum(group.values()) - 100) > 1e-6 for group in weights.values()):
        raise ValueError("decision weight sets must sum to 100")
    return weights, Thresholds.model_validate(raw["thresholds"])


def score_total(scores: dict[Dimension, float], weights: dict[Dimension, float]) -> float:
    return sum(scores[d] * weights[d] for d in REQUIRED) / 5.0


def base_verdict(
    score: float, scores: dict[Dimension, float], confidence: float, thresholds: Thresholds
) -> VerdictName:
    if confidence < 0.5:
        return VerdictName.INSUFFICIENT_EVIDENCE
    if score < thresholds.T_no:
        return VerdictName.NO_GO
    if score < thresholds.T_go or any(scores[d] < thresholds.floor for d in REQUIRED[:5]):
        return VerdictName.PIVOT
    return VerdictName.GO


def adjusted_weights(
    weights: dict[Dimension, float], changed: Dimension, factor: float
) -> dict[Dimension, float]:
    """Move one weight by +/-20%, sharing the difference proportionally among the rest."""
    old = weights[changed]
    delta = old * (factor - 1)
    adjusted = dict(weights)
    adjusted[changed] = old + delta
    others = [d for d in REQUIRED if d != changed]
    total = sum(weights[d] for d in others)
    for dimension in others:
        adjusted[dimension] -= delta * weights[dimension] / total
    return adjusted


def evaluate(request: VerdictRequest, thresholds: Thresholds = THRESHOLDS) -> Verdict:
    by_dimension: dict[Dimension, DimensionScore] = {
        Dimension(item.dimension): item for item in request.scores
    }
    if set(by_dimension) != set(REQUIRED):
        raise ValueError("exactly one score for each of the six dimensions is required")
    if any(
        not set(item.evidence_ids).issubset({e.evidence_id for e in request.evidence})
        for item in request.scores
    ):
        raise ValueError("score references evidence id absent from supplied evidence")

    configured_weights, configured_thresholds = load_config()
    thresholds = configured_thresholds if thresholds == THRESHOLDS else thresholds
    weights = configured_weights[str(request.profile.goal)]
    evidence_sources = {item.card_id for item in request.evidence}
    evidence_platforms = {item.source for item in request.evidence}
    evidence_pass = len(evidence_sources) >= 3 and len(evidence_platforms) >= 2
    total_hours = (
        request.profile.hours_per_week * request.profile.weeks_available * request.profile.team_size
    )
    feasible = request.estimated_hours <= total_hours
    score_map: dict[Dimension, float] = {
        dimension: by_dimension[dimension].score for dimension in REQUIRED
    }
    gates = GateResults(
        evidence=GateStatus.PASS if evidence_pass else GateStatus.FAIL,
        feasibility=GateStatus.PASS if feasible else GateStatus.FAIL,
        risk=GateStatus.FAIL if request.risk_blocker else GateStatus.PASS,
        duplicate=(
            GateStatus.FAIL
            if request.duplicate_product and score_map[Dimension.DIFFERENTIATION] < 3
            else GateStatus.PASS
        ),
    )
    confidence = 0.7 * sum(by_dimension[d].confidence for d in REQUIRED) / 6 + 0.3 * min(
        1, len(evidence_sources) / 5
    )
    total = score_total(score_map, weights)
    if gates.evidence == GateStatus.FAIL:
        verdict = VerdictName.INSUFFICIENT_EVIDENCE
    elif (
        gates.feasibility == GateStatus.FAIL
        or gates.risk == GateStatus.FAIL
        or gates.duplicate == GateStatus.FAIL
    ):
        verdict = VerdictName.NO_GO
    else:
        verdict = base_verdict(total, score_map, confidence, thresholds)

    sensitivity_runs = 0
    flipped = 0
    if (
        gates.evidence == GateStatus.PASS
        and gates.feasibility == GateStatus.PASS
        and gates.risk == GateStatus.PASS
        and gates.duplicate == GateStatus.PASS
    ):
        for dimension in REQUIRED:
            for factor in (0.8, 1.2):
                sensitivity_runs += 1
                alt = base_verdict(
                    score_total(score_map, adjusted_weights(weights, dimension, factor)),
                    score_map,
                    confidence,
                    thresholds,
                )
                flipped += alt != verdict
        weakest = min(REQUIRED, key=lambda d: by_dimension[d].confidence)
        for delta in (-1, 1):
            sensitivity_runs += 1
            shifted = dict(score_map)
            shifted[weakest] = min(5, max(0, shifted[weakest] + delta))
            alt = base_verdict(score_total(shifted, weights), shifted, confidence, thresholds)
            flipped += alt != verdict
    stability = Stability.BORDERLINE if flipped else Stability.STABLE
    weakest_score_dimension = min(REQUIRED, key=lambda d: score_map[d])
    what_if: list[WhatWouldMakeGo] = []
    if verdict != VerdictName.GO:
        needed = max(0, thresholds.T_go - total)
        what_if.append(
            WhatWouldMakeGo(
                change=f"Improve {weakest_score_dimension.value} with additional evidence and a stronger score",
                new_score=min(100, total + max(needed, weights[weakest_score_dimension] / 5)),
                new_verdict=VerdictName.GO
                if confidence >= 0.5 and all(score_map[d] >= thresholds.floor for d in REQUIRED[:5])
                else VerdictName.PIVOT,
            )
        )
    return Verdict(
        idea_id=request.idea_id,
        version=request.version,
        run_id=request.run_id,
        verdict=verdict,
        stability=stability,
        score=round(total, 2),
        confidence=round(confidence, 4),
        gates=gates,
        weights=weights,
        thresholds=thresholds,
        scores=request.scores,
        weakest_dimension=weakest_score_dimension,
        what_would_make_go=what_if,
        sensitivity=Sensitivity(runs=sensitivity_runs, flipped=flipped),
        versions={
            "engine": "m11@v1",
            "rubrics": request.rubric_version,
            "profile_weights": f"{request.profile.goal}@v1",
        },
    )
