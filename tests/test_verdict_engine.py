import pytest
from libs.schemas.models import Dimension, Goal, VerdictName, VerdictRequest
from services.verdict.engine import evaluate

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
    verdict = evaluate(request())
    assert verdict.verdict == VerdictName.GO
    assert verdict.score == 80
    assert verdict.sensitivity.runs == 14
    assert verdict.versions["engine"] == "m11@v1"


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
