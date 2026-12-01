import pytest
from libs.schemas.models import (
    ChallengeObjection,
    Dimension,
    Goal,
    VerdictName,
    VerdictRequest,
    WhatIfVerdictRequest,
)
from services.verdict.engine import (
    adjusted_weights,
    apply_whatif,
    base_verdict,
    evaluate,
    score_total,
)

from tests.helpers import evidence, profile, scores


def request(**kwargs) -> VerdictRequest:
    values = {
        "idea_id": "idea-1",
        "run_id": "run_1",
        "profile": profile(),
        "scores": scores(),
        "evidence": evidence(),
        "estimated_hours": 80,
    }
    values.update(kwargs)
    return VerdictRequest(**values)


def test_go_is_deterministic_and_reports_sensitivity():
    candidate = request()
    verdict = evaluate(candidate)
    assert verdict.model_dump_json() == evaluate(candidate).model_dump_json()
    assert verdict.verdict == VerdictName.GO
    assert verdict.score == 80
    assert verdict.sensitivity.runs == 14
    assert verdict.versions["engine"] == "m11@v2"


def test_evidence_gate_abstains():
    assert evaluate(request(evidence=evidence(1))).verdict == VerdictName.INSUFFICIENT_EVIDENCE


def test_feasibility_and_risk_hard_gates_decide_no_go():
    assert evaluate(request(estimated_hours=999)).verdict == VerdictName.NO_GO
    assert evaluate(request(risk_blocker="privacy blocker")).verdict == VerdictName.NO_GO


def test_duplicate_gate_only_passes_when_differentiation_is_three_or_more():
    low = scores()
    low = [
        item.model_copy(update={"score": 2.0})
        if item.dimension == Dimension.DIFFERENTIATION
        else item
        for item in low
    ]
    assert (
        evaluate(request(scores=low, duplicate_product="Existing Product")).verdict
        == VerdictName.NO_GO
    )
    enough = [
        item.model_copy(update={"score": 3.0})
        if item.dimension == Dimension.DIFFERENTIATION
        else item
        for item in low
    ]
    assert (
        evaluate(request(scores=enough, duplicate_product="Existing Product")).gates.duplicate.value
        == "pass"
    )


def test_low_confidence_abstains_and_low_score_is_no_go():
    assert (
        evaluate(request(scores=scores(confidence=0.1))).verdict
        == VerdictName.INSUFFICIENT_EVIDENCE
    )
    assert evaluate(request(scores=scores(value=2.0))).verdict == VerdictName.NO_GO


def test_goal_weights_match_configured_presets():
    result = evaluate(request(profile=profile(Goal.PORTFOLIO)))
    assert result.weights[Dimension.FEASIBILITY] == 25
    assert sum(result.weights.values()) == 100


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (3.5, VerdictName.GO),
        (3.4995, VerdictName.PIVOT),
        (2.5, VerdictName.PIVOT),
        (2.4995, VerdictName.NO_GO),
    ],
)
def test_threshold_edges(value, expected):
    assert evaluate(request(scores=scores(value=value))).verdict == expected


def test_floor_breach_pivots_even_when_weighted_total_is_above_no_go():
    low_floor = [
        item.model_copy(update={"score": 1.0})
        if item.dimension == Dimension.DEMAND_PAIN
        else item.model_copy(update={"score": 4.0})
        for item in scores()
    ]
    result = evaluate(request(scores=low_floor))
    assert result.score == 65
    assert result.verdict == VerdictName.PIVOT


def test_floor_boundary_at_exactly_one_point_five_passes():
    boundary = [
        item.model_copy(update={"score": 1.5})
        if item.dimension == Dimension.DEMAND_PAIN
        else item.model_copy(update={"score": 5.0})
        for item in scores()
    ]
    result = evaluate(request(scores=boundary))
    assert result.score == 82.5
    assert result.verdict == VerdictName.GO


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (3.5005, VerdictName.GO),  # 70.01
        (2.4995, VerdictName.NO_GO),  # 49.99
        (2.5, VerdictName.PIVOT),  # 50.00
    ],
)
def test_project_threshold_edges(value, expected):
    assert evaluate(request(scores=scores(value=value))).verdict == expected


def test_confidence_edge_at_half_passes():
    edge_scores = scores(confidence=0.45714285714285713)
    result = evaluate(request(scores=edge_scores))
    assert result.confidence == 0.5
    assert result.verdict != VerdictName.INSUFFICIENT_EVIDENCE


def test_evidence_gate_counts_independent_urls_not_duplicate_card_ids():
    items = evidence(3)
    items = [item.model_copy(update={"card_id": "same-card"}) for item in items]
    result = evaluate(request(evidence=items))
    assert result.gates.evidence.value == "pass"
    assert result.confidence == 0.81


def test_weight_redistribution_preserves_sum_for_every_dimension():
    result = evaluate(request())
    for dimension in Dimension:
        for factor in (0.8, 1.2):
            changed = adjusted_weights(result.weights, dimension, factor)
            assert sum(changed.values()) == pytest.approx(100)
            assert all(weight > 0 for weight in changed.values())


def test_supported_challenges_are_capped_at_one_point_total():
    objections = [
        ChallengeObjection(
            dimension=Dimension.DEMAND_PAIN, evidence_ids=["card_0#c0"], supported=True
        ),
        ChallengeObjection(
            dimension=Dimension.COMPETITION, evidence_ids=["card_1#c0"], supported=True
        ),
        ChallengeObjection(dimension=Dimension.RISK, evidence_ids=["card_2#c0"], supported=True),
        ChallengeObjection(
            dimension=Dimension.LEARNING, evidence_ids=["card_404#c0"], supported=True
        ),
        ChallengeObjection(
            dimension=Dimension.DIFFERENTIATION, evidence_ids=["card_0#c0"], supported=False
        ),
    ]
    result = evaluate(request(accepted_objections=objections))
    adjusted = {score.dimension: score for score in result.scores}
    assert adjusted[Dimension.DEMAND_PAIN].score == 3.5
    assert adjusted[Dimension.COMPETITION].score == 3.5
    assert adjusted[Dimension.RISK].score == 4.0
    assert adjusted[Dimension.DEMAND_PAIN].confidence == 0.8
    assert adjusted[Dimension.COMPETITION].confidence == 0.8


def test_unsupported_and_fabricated_score_evidence_ids_are_rejected_or_discarded():
    unsupported = ChallengeObjection(
        dimension=Dimension.DEMAND_PAIN,
        evidence_ids=["card_404#c0"],
        supported=True,
    )
    result = evaluate(request(accepted_objections=[unsupported]))
    assert result.scores[0].score == 4.0
    bad_scores = scores()
    bad_scores[0] = bad_scores[0].model_copy(update={"evidence_ids": ["card_404#c0"]})
    with pytest.raises(ValueError, match="absent from supplied evidence"):
        evaluate(request(scores=bad_scores))


def test_worked_example_is_go_borderline_and_names_a_stabilizing_change():
    values = {
        Dimension.DEMAND_PAIN: 3.5,
        Dimension.COMPETITION: 2.0,
        Dimension.DIFFERENTIATION: 3.0,
        Dimension.FEASIBILITY: 4.0,
        Dimension.RISK: 3.5,
        Dimension.LEARNING: 4.5,
    }
    worked_scores = [
        score.model_copy(update={"score": values[score.dimension], "confidence": 0.8})
        for score in scores()
    ]
    candidate = request(profile=profile(Goal.PORTFOLIO), scores=worked_scores)
    baseline = evaluate(candidate)
    assert baseline.score == 70.5
    assert baseline.verdict == VerdictName.GO
    assert baseline.stability.value == "BORDERLINE"
    assert baseline.sensitivity.runs == 14
    assert baseline.what_would_make_go
    suggestion = baseline.what_would_make_go[0]
    assert suggestion.dimension == Dimension.COMPETITION
    assert suggestion.score_delta is not None and suggestion.score_delta > 0.8
    assert suggestion.new_verdict == VerdictName.GO
    applied = apply_whatif(
        WhatIfVerdictRequest(
            change=suggestion.change,
            candidate=candidate,
            dimension=suggestion.dimension,
            score_delta=suggestion.score_delta,
        )
    )
    assert applied.version == candidate.version + 1
    assert applied.verdict == VerdictName.GO
    assert applied.stability.value == "STABLE"
    example_change = apply_whatif(
        WhatIfVerdictRequest(
            change="Raise Competition from 2.0 to 3.0",
            candidate=candidate,
            dimension=Dimension.COMPETITION,
            score_delta=1,
        )
    )
    assert example_change.score == 73.5
    assert example_change.sensitivity.flipped == 0
    adjusted = adjusted_weights(baseline.weights, Dimension.FEASIBILITY, 0.8)
    changed_scores = {score.dimension: score.score for score in example_change.scores}
    assert score_total(changed_scores, adjusted) == pytest.approx(73.07, abs=0.01)
    assert (
        base_verdict(
            score_total({score.dimension: score.score for score in baseline.scores}, adjusted),
            {score.dimension: score.score for score in baseline.scores},
            baseline.confidence,
            baseline.thresholds,
        )
        == VerdictName.PIVOT
    )


def test_available_time_changes_verdict_for_same_idea_and_whatif_versions():
    large_team = profile(hours_per_week=20).model_copy(update={"weeks_available": 10})
    solo = profile(hours_per_week=2).model_copy(update={"weeks_available": 10})
    large = request(profile=large_team, estimated_hours=100)
    small = request(profile=solo, estimated_hours=100)
    assert evaluate(large).verdict == VerdictName.GO
    assert evaluate(small).verdict == VerdictName.NO_GO
    what_if = apply_whatif(
        WhatIfVerdictRequest(
            change="Reduce scope by 80 hours",
            candidate=small,
            extra_hours=80,
        )
    )
    assert what_if.version == small.version + 1
    assert what_if.verdict == VerdictName.GO
    assert what_if.what_if_change == "Reduce scope by 80 hours"


def test_gate_reasons_name_missing_evidence_hours_risk_and_duplicate():
    thin = evaluate(request(evidence=evidence(1)))
    assert "3 independent source URLs" in thin.gate_reasons["evidence"]
    hours = evaluate(request(estimated_hours=999))
    assert "hours" in hours.gate_reasons["feasibility"]
    risk = evaluate(request(risk_blocker="unlicensed student records"))
    assert "unlicensed student records" in risk.gate_reasons["risk"]
    duplicate = evaluate(request(duplicate_product="SameApp", scores=scores(value=2.0)))
    assert "SameApp" in duplicate.gate_reasons["duplicate"]
