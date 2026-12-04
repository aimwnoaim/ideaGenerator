"""Tune M11 against a labelled holdout; writes candidate metrics before applying config."""

import argparse
import copy
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from libs.schemas.models import VerdictName, VerdictRequest  # noqa: E402
from services.verdict.engine import evaluate  # noqa: E402

LABELS = {value.value for value in VerdictName}


def split_for(idea_id):
    return (
        "holdout" if int(hashlib.sha256(idea_id.encode()).hexdigest()[:8], 16) % 5 == 0 else "train"
    )


def accuracy(rows, config_path):
    os.environ["DECISION_CONFIG"] = str(config_path)
    correct = 0
    matrix = {label: {pred: 0 for pred in LABELS} for label in LABELS}
    for row in rows:
        actual = row["human"]
        pred = evaluate(VerdictRequest.model_validate(row["request"])).verdict.value
        matrix[actual][pred] += 1
        correct += actual == pred
    return correct / len(rows), matrix


def weight_candidates(base):
    for goal, weights in base["weights"].items():
        sum(weights.values())
        for dimension, value in weights.items():
            for factor in (0.9, 1.1):
                updated = copy.deepcopy(base)
                group = updated["weights"][goal]
                delta = value * (factor - 1)
                group[dimension] = value + delta
                others = [name for name in group if name != dimension]
                rest = sum(group[name] for name in others)
                for name in others:
                    group[name] -= delta * group[name] / rest
                yield updated


def candidates(base):
    for go in (65, 70, 75):
        for no in (45, 50, 55):
            if no >= go:
                continue
            for floor in (1, 1.5, 2):
                item = copy.deepcopy(base)
                item["thresholds"] = {"T_go": go, "T_no": no, "floor": floor}
                yield item
    yield from weight_candidates(base)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--evaluation",
        type=Path,
        required=True,
        help="M3 evaluation JSON containing human labels and request payloads",
    )
    parser.add_argument("--base", type=Path, default=ROOT / "config/decision.json")
    parser.add_argument("--out", type=Path, default=ROOT / "eval/results/verdict_tuning.json")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    data = json.loads(args.evaluation.read_text())
    rows = data.get("cases", [])
    rows = [row for row in rows if row.get("human") in LABELS and row.get("request")]
    if len(rows) < 40:
        raise SystemExit(f"need >=40 labelled ideas with full pipeline requests; found {len(rows)}")
    if len({row["idea_id"] for row in rows}) < 20:
        raise SystemExit("need at least 20 distinct idea ids for held-out guard")
    train = [row for row in rows if split_for(row["idea_id"]) == "train"]
    holdout = [row for row in rows if split_for(row["idea_id"]) == "holdout"]
    if not train or not holdout:
        raise SystemExit("idea-level train/holdout split is empty")
    base = json.loads(args.base.read_text())
    original = Path(tempfile.mkstemp(suffix=".json")[1])
    original.write_text(json.dumps(base))
    base_train, _ = accuracy(train, original)
    base_holdout, before = accuracy(holdout, original)
    best = base
    best_train = base_train
    best_holdout = base_holdout
    with tempfile.TemporaryDirectory() as directory:
        for index, candidate in enumerate(candidates(base)):
            path = Path(directory) / f"{index}.json"
            path.write_text(json.dumps(candidate))
            train_score, _ = accuracy(train, path)
            holdout_score, _ = accuracy(holdout, path)
            if train_score > best_train and holdout_score >= base_holdout:
                best, best_train, best_holdout = candidate, train_score, holdout_score
    candidate_path = Path(tempfile.mkstemp(suffix=".json")[1])
    candidate_path.write_text(json.dumps(best))
    _, after = accuracy(holdout, candidate_path)
    result = {
        "count": len(rows),
        "train_count": len(train),
        "holdout_count": len(holdout),
        "baseline": {
            "train_accuracy": base_train,
            "holdout_accuracy": base_holdout,
            "matrix": before,
        },
        "after": {"train_accuracy": best_train, "holdout_accuracy": best_holdout, "matrix": after},
        "overfit_guard": "candidate must not reduce idea-held-out accuracy",
        "config": best,
        "applied": False,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    if args.apply and best != base:
        best["version"] = "decision-config@tuned"
        args.base.write_text(json.dumps(best, indent=2) + "\n", encoding="utf-8")
        result["applied"] = True
        args.out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(args.out)


if __name__ == "__main__":
    main()
