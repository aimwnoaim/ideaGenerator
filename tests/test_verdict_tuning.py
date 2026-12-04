import json
from pathlib import Path

from jobs.finetune.tune_verdict import split_for, weight_candidates
from libs.schemas.models import Dimension


def test_tuning_weight_perturbations_preserve_the_weight_sum():
    base = json.loads((Path(__file__).resolve().parents[1] / "config/decision.json").read_text())
    candidates = list(weight_candidates(base))
    assert len(candidates) == 36
    for candidate in candidates:
        assert all(abs(sum(group.values()) - 100) < 1e-6 for group in candidate["weights"].values())
        assert all(
            set(group) == {dimension.value for dimension in Dimension}
            for group in candidate["weights"].values()
        )


def test_holdout_split_is_stable_and_by_idea():
    assert split_for("card_shared") == split_for("card_shared")
    assert split_for("card_a") in {"train", "holdout"}
