"""Run the deterministic M11 engine against a human-labelled JSONL set."""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
import time
from pathlib import Path

import httpx
from libs.schemas.models import (
    EvaluationBaseline,
    EvaluationReport,
    LabeledVerdictCase,
    Verdict,
    VerdictName,
)
from services.verdict.engine import evaluate


def load_cases(path: Path) -> tuple[list[LabeledVerdictCase], str]:
    raw = path.read_bytes()
    cases = [
        LabeledVerdictCase.model_validate_json(line)
        for line in raw.decode("utf-8").splitlines()
        if line.strip()
    ]
    if not cases:
        raise ValueError(f"labelled evaluation set is empty: {path}")
    case_ids = [case.case_id for case in cases]
    if len(case_ids) != len(set(case_ids)):
        raise ValueError("labelled evaluation set has duplicate case_id values")
    return cases, hashlib.sha256(raw).hexdigest()


def _request_m11(client: httpx.Client, url: str, payload: dict) -> Verdict:
    for attempt in range(2):
        try:
            response = client.post(f"{url.rstrip('/')}/verdict", json=payload)
            response.raise_for_status()
            return Verdict.model_validate(response.json())
        except httpx.HTTPError:
            if attempt == 1:
                raise
            time.sleep(0.1)
    raise AssertionError("unreachable M11 retry state")


def _baseline_matrix() -> dict[str, dict[str, int]]:
    return {label.value: {pred.value: 0 for pred in VerdictName} for label in VerdictName}


def evaluate_dataset(
    dataset_path: Path,
    baseline_path: Path,
    output_path: Path,
    m11_url: str | None = None,
    accept_new_baseline: bool = False,
) -> EvaluationReport:
    cases, dataset_hash = load_cases(dataset_path)
    matrix = _baseline_matrix()
    correct = 0
    if m11_url:
        client_context = httpx.Client(timeout=httpx.Timeout(15, connect=3))
    else:
        client_context = None
    try:
        for case in cases:
            if client_context is None:
                verdict = evaluate(case.request)
            else:
                verdict = _request_m11(
                    client_context,
                    m11_url or "",
                    case.request.model_dump(mode="json"),
                )
            expected = case.expected_verdict.value
            actual = verdict.verdict.value
            matrix[expected][actual] += 1
            correct += expected == actual
    finally:
        if client_context is not None:
            client_context.close()
    accuracy = correct / len(cases)
    regression_reasons: list[str] = []
    if baseline_path.exists() and not accept_new_baseline:
        baseline = EvaluationBaseline.model_validate_json(baseline_path.read_text(encoding="utf-8"))
        if baseline.dataset_sha256 != dataset_hash:
            raise ValueError("labelled dataset hash differs from the stored baseline")
        baseline_accuracy = baseline.accuracy
        if accuracy < baseline_accuracy:
            regression_reasons.append(
                f"accuracy fell from {baseline_accuracy:.4f} to {accuracy:.4f}"
            )
        for label, prior_row in baseline.confusion_matrix.items():
            prior_total = sum(prior_row.values())
            current_row = matrix.get(label, {})
            current_total = sum(current_row.values())
            if not prior_total or not current_total:
                continue
            prior_recall = prior_row.get(label, 0) / prior_total
            current_recall = current_row.get(label, 0) / current_total
            if current_recall < prior_recall:
                regression_reasons.append(
                    f"{label} recall fell from {prior_recall:.4f} to {current_recall:.4f}"
                )
    elif accept_new_baseline:
        baseline = EvaluationBaseline(
            dataset_sha256=dataset_hash,
            sample_count=len(cases),
            accuracy=accuracy,
            confusion_matrix=matrix,
        )
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        baseline_path.write_text(baseline.model_dump_json(indent=2) + "\n", encoding="utf-8")
        baseline_accuracy = accuracy
    else:
        raise FileNotFoundError(
            f"evaluation baseline is missing: {baseline_path}; create it only after review with --accept-new-baseline"
        )
    report = EvaluationReport(
        dataset_sha256=dataset_hash,
        sample_count=len(cases),
        accuracy=accuracy,
        confusion_matrix=matrix,
        baseline_accuracy=baseline_accuracy,
        regressed=bool(regression_reasons),
        regression_reasons=regression_reasons,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("eval/labelled/verdicts.jsonl"))
    parser.add_argument(
        "--baseline", type=Path, default=Path("eval/baselines/verdict-baseline.json")
    )
    parser.add_argument("--output", type=Path, default=Path("eval/results/evaluation.json"))
    parser.add_argument("--m11-url", default=os.getenv("M11_URL"))
    parser.add_argument("--accept-new-baseline", action="store_true")
    args = parser.parse_args()
    try:
        report = evaluate_dataset(
            args.dataset, args.baseline, args.output, args.m11_url, args.accept_new_baseline
        )
    except (OSError, ValueError, httpx.HTTPError) as exc:
        print(f"evaluation failed: {exc}", file=sys.stderr)
        return 2
    print(report.model_dump_json(indent=2))
    return 1 if report.regressed else 0


if __name__ == "__main__":
    raise SystemExit(main())
