import json
from pathlib import Path

import pytest
from jobs.evaluation.run import evaluate_dataset, load_cases
from libs.schemas.models import EvaluationBaseline, VerdictName, VerdictRequest

from tests.helpers import evidence, profile, scores


def case_record(expected: VerdictName) -> dict:
    request = VerdictRequest(
        idea_id="evaluation-idea",
        run_id="run_evalcase",
        profile=profile(),
        scores=scores(),
        evidence=evidence(),
        estimated_hours=60,
    )
    return {
        "case_id": "case-1",
        "expected_verdict": expected.value,
        "request": request.model_dump(mode="json"),
    }


def dataset(tmp_path: Path, expected: VerdictName) -> Path:
    path = tmp_path / "verdicts.jsonl"
    path.write_text(json.dumps(case_record(expected)) + "\n", encoding="utf-8")
    return path


def test_evaluation_writes_confusion_matrix_and_reviewed_baseline(tmp_path):
    path = dataset(tmp_path, VerdictName.GO)
    baseline = tmp_path / "baseline.json"
    report_path = tmp_path / "results" / "report.json"
    report = evaluate_dataset(path, baseline, report_path, accept_new_baseline=True)
    assert report.accuracy == 1.0
    assert report.confusion_matrix["GO"]["GO"] == 1
    assert report.baseline_accuracy == 1.0
    assert not report.regressed
    assert report_path.is_file()
    assert EvaluationBaseline.model_validate_json(baseline.read_text()).sample_count == 1


def test_regression_gate_flags_accuracy_below_same_dataset_baseline(tmp_path):
    path = dataset(tmp_path, VerdictName.NO_GO)
    cases, digest = load_cases(path)
    baseline = tmp_path / "baseline.json"
    baseline.write_text(
        EvaluationBaseline(
            dataset_sha256=digest,
            sample_count=len(cases),
            accuracy=1.0,
            confusion_matrix={"NO-GO": {"NO-GO": 1}},
        ).model_dump_json(),
        encoding="utf-8",
    )
    report = evaluate_dataset(path, baseline, tmp_path / "report.json")
    assert report.accuracy == 0.0
    assert report.baseline_accuracy == 1.0
    assert report.regressed


def test_missing_baseline_requires_explicit_acceptance(tmp_path):
    path = dataset(tmp_path, VerdictName.GO)
    with pytest.raises(FileNotFoundError, match="--accept-new-baseline"):
        evaluate_dataset(path, tmp_path / "missing.json", tmp_path / "report.json")


def test_dataset_change_requires_a_new_baseline(tmp_path):
    path = dataset(tmp_path, VerdictName.GO)
    baseline = tmp_path / "baseline.json"
    baseline.write_text(
        EvaluationBaseline(
            dataset_sha256="0" * 64,
            sample_count=1,
            accuracy=1.0,
            confusion_matrix={"GO": {"GO": 1}},
        ).model_dump_json(),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="hash differs"):
        evaluate_dataset(path, baseline, tmp_path / "report.json")


def test_regression_gate_checks_each_verdict_recall_not_only_accuracy(tmp_path):
    cases = [case_record(VerdictName.GO), case_record(VerdictName.NO_GO)]
    cases[1]["case_id"] = "case-2"
    cases[1]["request"]["run_id"] = "run_evalcase2"
    path = tmp_path / "verdicts.jsonl"
    path.write_text("\n".join(json.dumps(item) for item in cases) + "\n", encoding="utf-8")
    _, digest = load_cases(path)
    baseline = tmp_path / "baseline.json"
    baseline.write_text(
        EvaluationBaseline(
            dataset_sha256=digest,
            sample_count=2,
            accuracy=0.5,
            confusion_matrix={"GO": {"GO": 0, "NO-GO": 1}, "NO-GO": {"GO": 0, "NO-GO": 1}},
        ).model_dump_json(),
        encoding="utf-8",
    )
    report = evaluate_dataset(path, baseline, tmp_path / "report.json")
    assert report.accuracy == 0.5
    assert report.regressed
    assert any("NO-GO recall fell" in reason for reason in report.regression_reasons)
