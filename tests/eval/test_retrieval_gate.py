import json
from pathlib import Path


def test_retrieval_quality_gate_has_twenty_handwritten_queries_and_a_baseline():
    root = Path(__file__).resolve().parents[2]
    queries = [
        json.loads(line)
        for line in (root / "eval/retrieval/queries.jsonl").read_text().splitlines()
    ]
    baseline = json.loads((root / "eval/retrieval/baseline.json").read_text())
    assert len(queries) >= 20
    assert all(item["query"].strip() and item["expected_result_min"] > 0 for item in queries)
    assert baseline["metric"] == "recall_at_5"
    assert baseline["status"] == "placeholder"
