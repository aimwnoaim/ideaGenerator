import json

import pytest
from fastapi import HTTPException
from services.agentops import app as agentops


def test_drift_endpoint_reads_latest_valid_report(tmp_path, monkeypatch):
    monkeypatch.setenv("EVAL_RESULTS_DIR", str(tmp_path))
    report = {
        "created_at": "2026-12-01T00:00:00+00:00",
        "before": {"cards": 10, "stale_cards": 1, "sources": 10, "platforms": 2, "niches": 1},
        "after": {"cards": 12, "stale_cards": 0, "sources": 12, "platforms": 3, "niches": 2},
        "card_count_change": 2,
        "clustering": {"clusters": 2, "cards": 12},
        "niche_coverage": [],
        "source_failures": {},
    }
    (tmp_path / "drift_20261201T000000Z.json").write_text(json.dumps(report))
    assert agentops.read_drift().card_count_change == 2


def test_drift_endpoint_reports_missing_data(tmp_path, monkeypatch):
    monkeypatch.setenv("EVAL_RESULTS_DIR", str(tmp_path))
    with pytest.raises(HTTPException) as error:
        agentops.read_drift()
    assert error.value.status_code == 404
