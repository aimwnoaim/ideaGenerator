"""Deterministic M11 verdict rules. This module performs no network or model calls."""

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
    WhatIfVerdictRequest,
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
FLOOR_DIMENSIONS = REQUIRED[:5]


def load_config() -> tuple[dict[str, dict[Dimension, float]], Thresholds, str, str]:
    config_path = Path(os.getenv("DECISION_CONFIG", "config/decision.json"))
    if not config_path.exists():
        return DEFAULT_WEIGHTS, THRESHOLDS, "m11@v1", "decision-config@v1"
    raw = json.loads(config_path.read_text(encoding="utf-8"))
    weights = {
        goal: {Dimension(key): float(value) for key, value in group.items()}
        for goal, group in raw["weights"].items()
    }
    if any(
        set(group) != set(REQUIRED) or abs(sum(group.values()) - 100) > 1e-6
        for group in weights.values()
    ):
        raise ValueError("each decision weight set must contain six dimensions and sum to 100")
    thresholds = Thresholds.model_validate(raw["thresholds"])
    if thresholds.T_no >= thresholds.T_go:
        raise ValueError("T_no must be less than T_go")
    return (
        weights,
        thresholds,
        str(raw.get("engine_version", "m11@v1")),
        str(raw.get("version", "decision-config@v1")),
    )


def score_total(scores: dict[Dimension, float], weights: dict[Dimension, float]) -> float:
    return sum(scores[dimension] * weights[dimension] for dimension in REQUIRED) / 5.0


def base_verdict(
    score: float, scores: dict[Dimension, float], confidence: float, thresholds: Thresholds
) -> VerdictName:
    if confidence < 0.5:
        return VerdictName.INSUFFICIENT_EVIDENCE
    if score < thresholds.T_no:
        return VerdictName.NO_GO
    if score < thresholds.T_go or any(scores[d] < thresholds.floor for d in FLOOR_DIMENSIONS):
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
    others = [dimension for dimension in REQUIRED if dimension != changed]
    total = sum(weights[dimension] for dimension in others)
    for dimension in others:
        adjusted[dimension] -= delta * weights[dimension] / total
    return adjusted


def _sensitivity(
    scores: dict[Dimension, float],
    confidences: dict[Dimension, float],
    weights: dict[Dimension, float],
    confidence: float,
    thresholds: Thresholds,
    verdict: VerdictName,
) -> tuple[Sensitivity, list[str]]:
    runs = 0
    flipped = 0
    details: list[str] = []
    for dimension in REQUIRED:
        for factor in (0.8, 1.2):
            runs += 1
            alternative = base_verdict(
                score_total(scores, adjusted_weights(weights, dimension, factor)),
                scores,
                confidence,
                thresholds,
            )
            if alternative != verdict:
                flipped += 1
                details.append(f"{dimension.value} weight {factor:.0%} gives {alternative.value}")
    least_confident = min(REQUIRED, key=lambda dimension: confidences[dimension])
    for delta in (-1.0, 1.0):
        runs += 1
        shifted = dict(scores)
        shifted[least_confident] = min(5.0, max(0.0, shifted[least_confident] + delta))
        alternative = base_verdict(score_total(shifted, weights), shifted, confidence, thresholds)
        if alternative != verdict:
            flipped += 1
            direction = "+1" if delta > 0 else "-1"
            details.append(f"{least_confident.value} score {direction} gives {alternative.value}")
    return Sensitivity(runs=runs, flipped=flipped), details


def _all_gates_pass(gates: GateResults) -> bool:
    return all(
        getattr(gates, dimension) == GateStatus.PASS
        for dimension in ("evidence", "feasibility", "risk", "duplicate")
    )


def _stable_go(
    scores: dict[Dimension, float],
    confidences: dict[Dimension, float],
    weights: dict[Dimension, float],
    confidence: float,
    thresholds: Thresholds,
) -> bool:
    verdict = base_verdict(score_total(scores, weights), scores, confidence, thresholds)
    if verdict != VerdictName.GO:
        return False
    sensitivity, _ = _sensitivity(scores, confidences, weights, confidence, thresholds, verdict)
    return sensitivity.flipped == 0


def _what_would_go(
    request: VerdictRequest,
    scores: dict[Dimension, float],
    confidences: dict[Dimension, float],
    weights: dict[Dimension, float],
    confidence: float,
    thresholds: Thresholds,
    gates: GateResults,
    hours_gap: float,
) -> list[WhatWouldMakeGo]:
    if gates.evidence == GateStatus.FAIL or confidence < 0.5:
        return []
    extra_hours = max(0.0, hours_gap)
    clear_risk = gates.risk == GateStatus.FAIL
    remove_duplicate = gates.duplicate == GateStatus.FAIL
    fixes = []
    if extra_hours:
        fixes.append(f"reduce estimated effort by at least {extra_hours:g} hours")
    if clear_risk:
        fixes.append(f"resolve the named risk blocker: {request.risk_blocker}")
    if remove_duplicate:
        fixes.append(f"differentiate from or replace {request.duplicate_product}")
    base = dict(scores)
    if _all_gates_pass(gates) and _stable_go(base, confidences, weights, confidence, thresholds):
        return []
    if fixes and _stable_go(base, confidences, weights, confidence, thresholds):
        return [
            WhatWouldMakeGo(
                change="; ".join(fixes),
                new_score=round(score_total(base, weights), 2),
                new_verdict=VerdictName.GO,
                extra_hours=extra_hours,
                clear_risk_blocker=clear_risk,
                remove_duplicate=remove_duplicate,
            )
        ]
    weakest = min(REQUIRED, key=lambda dimension: base[dimension])
    for cents in range(1, 501):
        delta = cents / 100
        if base[weakest] + delta <= 5:
            changed = dict(base)
            changed[weakest] += delta
            if _stable_go(changed, confidences, weights, confidence, thresholds):
                dimension = weakest
                message = "; ".join(fixes + [f"improve {dimension.value} by {delta:g} points"])
                return [
                    WhatWouldMakeGo(
                        change=message,
                        new_score=round(score_total(changed, weights), 2),
                        new_verdict=VerdictName.GO,
                        dimension=dimension,
                        score_delta=delta,
                        extra_hours=extra_hours,
                        clear_risk_blocker=clear_risk,
                        remove_duplicate=remove_duplicate,
                    )
                ]
    if fixes:
        return [
            WhatWouldMakeGo(
                change="; ".join(fixes),
                new_score=round(score_total(base, weights), 2),
                new_verdict=VerdictName.PIVOT,
                extra_hours=extra_hours,
                clear_risk_blocker=clear_risk,
                remove_duplicate=remove_duplicate,
            )
        ]
    return []


def evaluate(request: VerdictRequest, thresholds: Thresholds = THRESHOLDS) -> Verdict:
    by_dimension: dict[Dimension, DimensionScore] = {
        Dimension(item.dimension): item for item in request.scores
    }
    if set(by_dimension) != set(REQUIRED) or len(request.scores) != len(REQUIRED):
        raise ValueError("exactly one score for each of the six dimensions is required")
    evidence_by_id = {item.evidence_id: item for item in request.evidence}
    if any(not set(item.evidence_ids).issubset(evidence_by_id) for item in request.scores):
        raise ValueError("score references evidence id absent from supplied evidence")

    configured_weights, configured_thresholds, engine_version, config_version = load_config()
    thresholds = configured_thresholds if thresholds == THRESHOLDS else thresholds
    weights = configured_weights[str(request.profile.goal)]

    adjusted_scores = {dimension: by_dimension[dimension].score for dimension in REQUIRED}
    confidences = {dimension: by_dimension[dimension].confidence for dimension in REQUIRED}
    accepted = 0
    for objection in request.accepted_objections:
        if not objection.supported or not set(objection.evidence_ids).issubset(evidence_by_id):
            continue
        if accepted >= 2:
            break
        accepted += 1
        adjusted_scores[objection.dimension] = max(0.0, adjusted_scores[objection.dimension] - 0.5)
        confidences[objection.dimension] = max(0.0, confidences[objection.dimension] - 0.1)
        current = by_dimension[objection.dimension]
        cited = sorted(set(current.evidence_ids).union(objection.evidence_ids))
        by_dimension[objection.dimension] = current.model_copy(
            update={
                "score": adjusted_scores[objection.dimension],
                "confidence": confidences[objection.dimension],
                "evidence_ids": cited,
                "reason": current.reason + " Accepted evidence-backed challenge.",
            }
        )

    independent_sources = len({str(item.url) for item in request.evidence})
    platforms = {item.source for item in request.evidence}
    evidence_pass = independent_sources >= 3 and len(platforms) >= 2
    available_hours = (
        request.profile.hours_per_week * request.profile.weeks_available * request.profile.team_size
    )
    hours_gap = max(0.0, request.estimated_hours - available_hours)
    feasibility_pass = hours_gap <= 0
    risk_pass = not request.risk_blocker
    duplicate_pass = (
        not request.duplicate_product or adjusted_scores[Dimension.DIFFERENTIATION] >= 3
    )
    gates = GateResults(
        evidence=GateStatus.PASS if evidence_pass else GateStatus.FAIL,
        feasibility=GateStatus.PASS if feasibility_pass else GateStatus.FAIL,
        risk=GateStatus.PASS if risk_pass else GateStatus.FAIL,
        duplicate=GateStatus.PASS if duplicate_pass else GateStatus.FAIL,
    )
    gate_reasons = {
        "evidence": ""
        if evidence_pass
        else f"Need 3 independent source URLs on 2 platforms; found {independent_sources} URLs on {len(platforms)} platform(s).",
        "feasibility": ""
        if feasibility_pass
        else f"Estimated build effort exceeds available time by {hours_gap:g} hours ({request.estimated_hours:g} needed, {available_hours:g} available).",
        "risk": "" if risk_pass else f"Named blocker: {request.risk_blocker}",
        "duplicate": ""
        if duplicate_pass
        else f"Existing product {request.duplicate_product} has the same core user/features and differentiation is below 3.",
    }
    confidence = 0.7 * sum(confidences[d] for d in REQUIRED) / 6 + 0.3 * min(
        1, independent_sources / 5
    )
    score_map = adjusted_scores
    total = score_total(score_map, weights)
    if not evidence_pass:
        verdict = VerdictName.INSUFFICIENT_EVIDENCE
    elif not feasibility_pass or not risk_pass or not duplicate_pass:
        verdict = VerdictName.NO_GO
    else:
        verdict = base_verdict(total, score_map, confidence, thresholds)

    sensitivity = Sensitivity(runs=0, flipped=0)
    sensitivity_details: list[str] = []
    if _all_gates_pass(gates) and confidence >= 0.5:
        sensitivity, sensitivity_details = _sensitivity(
            score_map, confidences, weights, confidence, thresholds, verdict
        )
    stability = Stability.BORDERLINE if sensitivity.flipped else Stability.STABLE
    weakest = min(REQUIRED, key=lambda dimension: score_map[dimension])
    what_if = []
    if verdict != VerdictName.GO or stability == Stability.BORDERLINE:
        what_if = _what_would_go(
            request, score_map, confidences, weights, confidence, thresholds, gates, hours_gap
        )
    final_scores = [by_dimension[dimension] for dimension in REQUIRED]
    prompt_versions = {score.prompt_version for score in final_scores}
    if len(prompt_versions) != 1:
        raise ValueError("all dimension scores in one verdict must use the same prompt version")
    return Verdict(
        idea_id=request.idea_id,
        version=request.version,
        run_id=request.run_id,
        verdict=verdict,
        stability=stability,
        score=round(total, 2),
        confidence=round(confidence, 4),
        gates=gates,
        gate_reasons=gate_reasons,
        weights=weights,
        thresholds=thresholds,
        scores=final_scores,
        evidence=request.evidence,
        estimated_hours=request.estimated_hours,
        risk_blocker=request.risk_blocker,
        duplicate_product=request.duplicate_product,
        weakest_dimension=weakest,
        what_would_make_go=what_if,
        sensitivity=sensitivity,
        sensitivity_details=sensitivity_details,
        versions={
            "engine": engine_version,
            "rubrics": request.rubric_version,
            "prompts": sorted(prompt_versions)[0],
            "profile_weights": f"{request.profile.goal}@{config_version}",
        },
    )


def apply_whatif(request: WhatIfVerdictRequest) -> Verdict:
    if (
        request.dimension is None
        and request.extra_hours == 0
        and not request.clear_risk_blocker
        and not request.remove_duplicate
    ):
        raise ValueError("what-if must include a structured score or gate change")
    candidate = request.candidate.model_copy(deep=True)
    candidate.version += 1
    if request.dimension is not None:
        if request.score_delta is None or request.score_delta <= 0:
            raise ValueError("a positive score_delta is required with dimension")
        candidate.scores = [
            score.model_copy(update={"score": min(5.0, score.score + request.score_delta)})
            if score.dimension == request.dimension
            else score
            for score in candidate.scores
        ]
    elif request.score_delta is not None:
        raise ValueError("dimension is required with score_delta")
    if request.extra_hours:
        candidate.estimated_hours = max(0.0, candidate.estimated_hours - request.extra_hours)
    if request.clear_risk_blocker:
        candidate.risk_blocker = None
    if request.remove_duplicate:
        candidate.duplicate_product = None
    return evaluate(candidate).model_copy(update={"what_if_change": request.change})
