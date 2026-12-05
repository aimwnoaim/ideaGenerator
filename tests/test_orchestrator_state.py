import pytest
from libs.schemas.models import FeatureResponse
from services.orchestrator.app import _scoring_features
from services.orchestrator.state import (
    BudgetExceeded,
    BudgetLimits,
    InvalidTransition,
    RunState,
    WorkflowState,
    state_dict,
)


def test_validate_state_machine_allows_legal_transitions_and_rejects_skips():
    run = RunState(run_id="run_abc", flow="validate")
    run.transition(WorkflowState.INTAKE)
    run.transition(WorkflowState.EVIDENCE)
    run.transition(WorkflowState.SCORING)
    with pytest.raises(InvalidTransition):
        run.transition(WorkflowState.COMPLETE)
    run.transition(WorkflowState.VERDICT)
    run.transition(WorkflowState.CHALLENGE)
    run.transition(WorkflowState.COMPLETE)


def test_discover_state_machine_supports_bounded_debate_cycle():
    run = RunState(run_id="run_discover", flow="discover")
    for state in (
        WorkflowState.INTAKE,
        WorkflowState.EVIDENCE,
        WorkflowState.IDEATION,
        WorkflowState.GAP_ANALYSIS,
        WorkflowState.DEBATE,
        WorkflowState.IDEATION,
        WorkflowState.GAP_ANALYSIS,
        WorkflowState.DEBATE,
        WorkflowState.SCORING,
        WorkflowState.VERDICT,
        WorkflowState.COMPLETE,
    ):
        run.transition(state)


def test_budget_enforcement_uses_cumulative_counters():
    run = RunState(run_id="run_budget", flow="validate", step=3, pages=5, tokens=120, cost_usd=0.2)
    limits = BudgetLimits(max_steps=4, max_pages=5, max_tokens=120, max_cost_usd=0.2)
    limits.enforce(run)
    run.pages += 1
    with pytest.raises(BudgetExceeded, match="pages budget"):
        limits.enforce(run)


def test_persisted_run_state_round_trips():
    original = RunState(
        "run_resume",
        "validate",
        state=WorkflowState.EVIDENCE,
        step=2,
        pages=3,
        checkpoint={"evidence": [{"evidence_id": "ev-1"}]},
    )
    restored = RunState.from_dict(state_dict(original))
    assert restored == original


def test_scoring_features_excludes_the_evidence_id_list():
    features = FeatureResponse(
        n_sources=2,
        n_platforms=2,
        trend_growth=0.1,
        cache_hit=False,
        complaint_count=1,
        competitor_count=0,
        evidence_ids=["card_1#c0"],
    )
    assert _scoring_features(features) == {
        "n_sources": 2,
        "n_platforms": 2,
        "trend_growth": 0.1,
        "cache_hit": False,
        "complaint_count": 1,
        "competitor_count": 0,
    }


def test_budget_stop_is_a_valid_terminal_checkpoint_from_active_states():
    run = RunState(run_id="run_stop", flow="validate")
    run.transition(WorkflowState.INTAKE)
    run.transition(WorkflowState.BUDGET_STOP)
    run.transition(WorkflowState.AWAITING_APPROVAL)
    run.transition(WorkflowState.BUDGET_STOP)
    with pytest.raises(InvalidTransition):
        run.transition(WorkflowState.COMPLETE)
