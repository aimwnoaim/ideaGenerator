import pytest
from services.orchestrator.rerun import (
    clarification_can_change_verdict,
    invalidated_checkpoints,
    reusable_checkpoint,
)


def test_profile_edit_reuses_evidence_and_features_but_recomputes_scores():
    checkpoint = {
        "initial_search": {"evidence": ["e1"]},
        "final_search": {"evidence": ["e1", "e2"]},
        "features": {"n_sources": 2},
        "plan": {"scores": [1]},
        "result": {"verdict": "PIVOT"},
        "terminal_error": "old error",
    }

    result = reusable_checkpoint(checkpoint, ["profile.hours_per_week"])

    assert set(result) == {"initial_search", "final_search", "features"}
    assert result["features"] == checkpoint["features"]
    assert invalidated_checkpoints(["profile.hours_per_week"]) == {"plan", "result"}


def test_idea_change_invalidates_evidence_and_all_downstream_results():
    assert invalidated_checkpoints(["idea"]) >= {
        "initial_search",
        "final_search",
        "features",
        "plan",
        "result",
    }


def test_engine_sensitivity_skips_questions_when_no_candidate_change_can_flip():
    assert not clarification_can_change_verdict({"runs": 14, "flipped": 0})
    assert clarification_can_change_verdict({"runs": 14, "flipped": 1})


def test_unknown_change_is_rejected_before_checkpoint_reuse():
    with pytest.raises(ValueError, match="changed_fields"):
        reusable_checkpoint({"result": {"verdict": "GO"}}, ["typo"])
