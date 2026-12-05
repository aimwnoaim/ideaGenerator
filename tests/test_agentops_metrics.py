import json
from datetime import UTC, datetime

from fastapi.testclient import TestClient
from libs.schemas.models import TraceKind, TraceRecord
from services.agentops import app as agentops


def test_metrics_aggregate_trace_cost_latency_cache_and_fallback(tmp_path, monkeypatch):
    monkeypatch.setattr(agentops, "TRACE_DIR", tmp_path)
    run_id = "run_metric"
    records = [
        TraceRecord(
            run_id=run_id,
            step_id=0,
            agent="scorer",
            kind=TraceKind.LLM_CALL,
            latency_ms=10,
            cost_usd=0.04,
            cache_hit=True,
        ),
        TraceRecord(
            run_id=run_id,
            step_id=1,
            agent="scorer",
            kind=TraceKind.LLM_CALL,
            tool="fallback",
            latency_ms=100,
            cost_usd=0.06,
        ),
        TraceRecord(
            run_id=run_id,
            step_id=2,
            agent="verdict_engine",
            kind=TraceKind.DECISION,
            output='{"verdict":"GO"}',
            latency_ms=2,
        ),
    ]
    (tmp_path / f"{run_id}.jsonl").write_text("\n".join(row.model_dump_json() for row in records))

    response = TestClient(agentops.app).get("/metrics")

    assert response.status_code == 200
    assert "idea_cost_per_verdict_usd 0.1" in response.text
    assert 'idea_agent_latency_ms{agent="scorer",quantile="0.5"} 10.0' in response.text
    assert 'idea_agent_latency_ms{agent="scorer",quantile="0.95"} 100.0' in response.text
    assert "idea_cache_hit_ratio 1.0" in response.text
    assert "idea_model_fallbacks_total 1.0" in response.text


def test_drift_distribution_reports_percentage_point_shift(tmp_path, monkeypatch):
    monkeypatch.setattr(agentops, "TRACE_DIR", tmp_path / "traces")
    monkeypatch.setenv("EVAL_RESULTS_DIR", str(tmp_path / "reports"))
    agentops.TRACE_DIR.mkdir()
    report_dir = tmp_path / "reports"
    report_dir.mkdir()
    earlier = datetime(2026, 1, 1, tzinfo=UTC)
    later = datetime(2026, 1, 2, tzinfo=UTC)
    report_template = {
        "before": {"cards": 1, "stale_cards": 0, "sources": 0, "platforms": 0, "niches": 0},
        "after": {"cards": 2, "stale_cards": 0, "sources": 0, "platforms": 0, "niches": 0},
        "card_count_change": 1,
        "clustering": {},
        "niche_coverage": [],
        "source_failures": {},
    }
    for name, timestamp in (("drift_2026-01-01.json", earlier), ("drift_2026-01-02.json", later)):
        (report_dir / name).write_text(
            json.dumps({**report_template, "created_at": timestamp.isoformat()})
        )
    traced = [
        TraceRecord(
            run_id="run_before",
            step_id=0,
            agent="verdict_engine",
            kind=TraceKind.DECISION,
            output='{"verdict":"GO"}',
            ts=earlier,
        ),
        TraceRecord(
            run_id="run_after_go",
            step_id=0,
            agent="verdict_engine",
            kind=TraceKind.DECISION,
            output='{"verdict":"GO"}',
            ts=later,
        ),
        TraceRecord(
            run_id="run_after_no",
            step_id=0,
            agent="verdict_engine",
            kind=TraceKind.DECISION,
            output='{"verdict":"NO_GO"}',
            ts=later,
        ),
    ]
    (agentops.TRACE_DIR / "runs.jsonl").write_text(
        "\n".join(row.model_dump_json() for row in traced)
    )

    response = TestClient(agentops.app).get("/drift/latest")

    assert response.status_code == 200
    assert response.json()["before_verdict_distribution"] == {"GO": 1}
    assert response.json()["after_verdict_distribution"] == {"GO": 1, "NO_GO": 1}
    assert response.json()["verdict_distribution_shift_pct_points"] == {"GO": -50.0, "NO_GO": 50.0}
