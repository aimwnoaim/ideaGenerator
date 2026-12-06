import json
from pathlib import Path

import pytest
from libs.schemas.models import TraceKind, TraceRecord, VerdictRequest
from services.agentops.replay import replay, replay_records
from services.verdict.engine import evaluate

from tests.helpers import evidence, profile, scores


def verdict_request() -> VerdictRequest:
    return VerdictRequest(
        idea_id="idea-replay",
        run_id="run_replay1",
        profile=profile(),
        scores=scores(),
        evidence=evidence(),
        estimated_hours=60,
    )


def stored_trace(corrupt_output: bool = False) -> list[TraceRecord]:
    request = verdict_request()
    verdict = evaluate(request)
    output = verdict.model_dump_json()
    if corrupt_output:
        output = output.replace('"score":80.0', '"score":70.0')
    return [
        TraceRecord(
            run_id=request.run_id,
            step_id=2,
            agent="kb",
            kind=TraceKind.TOOL_CALL,
            tool="search",
            input='{"query":"student demand"}',
            output='{"evidence_ids":["card_0#c0"]}',
        ),
        TraceRecord(
            run_id=request.run_id,
            step_id=10,
            agent="verdict_engine",
            kind=TraceKind.DECISION,
            input=request.model_dump_json(),
            output=output,
            versions=verdict.versions,
        ),
    ]


def test_replay_recomputes_the_same_m11_verdict_from_recorded_inputs():
    report = replay_records(stored_trace())
    assert report.matches_recorded
    assert report.tool_results_replayed == 1
    assert report.verdict.score == 80
    assert report.versions["engine"] == "m11@v2"
    assert report.recorded_verdict_sha256 == report.replayed_verdict_sha256


def test_replay_reports_a_changed_recorded_verdict():
    report = replay_records(stored_trace(corrupt_output=True))
    assert not report.matches_recorded
    assert report.recorded_verdict_sha256 != report.replayed_verdict_sha256


def test_replay_rejects_a_trace_without_terminal_verdict():
    with pytest.raises(ValueError, match="no recorded M11"):
        replay_records(stored_trace()[:1])


def test_trace_write_persists_jsonl_and_indexes_completion(tmp_path: Path, monkeypatch):
    from services.agentops import app as module

    class MemoryIndex:
        def __init__(self):
            self.rows = []

        def index(self, run_id, cost, latency, status):
            self.rows.append((run_id, cost, latency, status))

    index = MemoryIndex()
    monkeypatch.setattr(module, "TRACE_DIR", tmp_path)
    monkeypatch.setattr(module, "repository", index)
    final = stored_trace()[-1]
    result = module.write_trace(final)
    persisted = (tmp_path / f"{final.run_id}.jsonl").read_text(encoding="utf-8")
    assert result.accepted
    assert TraceRecord.model_validate_json(persisted).agent == "verdict_engine"
    assert index.rows == [(final.run_id, 0, 0, "complete")]


def test_replay_cli_returns_success_for_equivalent_recorded_run(tmp_path, capsys):
    trace = tmp_path / "run_replay1.jsonl"
    trace.write_text("\n".join(item.model_dump_json() for item in stored_trace()), encoding="utf-8")
    assert replay("run_replay1", tmp_path) == 0
    assert json.loads(capsys.readouterr().out)["matches_recorded"] is True
