"""Recompute the deterministic M11 verdict from a persisted M3 trace."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from libs.schemas.models import TraceRecord, TraceReplayResponse, Verdict, VerdictRequest
from services.verdict.engine import evaluate


def _canonical(verdict: Verdict) -> str:
    return json.dumps(verdict.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))


def _digest(verdict: Verdict) -> str:
    return hashlib.sha256(_canonical(verdict).encode("utf-8")).hexdigest()


def replay_records(records: list[TraceRecord]) -> TraceReplayResponse:
    if not records:
        raise ValueError("cannot replay an empty trace")
    run_ids = {str(record.run_id) for record in records}
    if len(run_ids) != 1:
        raise ValueError("trace contains more than one run id")
    terminal = [
        record for record in records if record.agent == "verdict_engine" and record.output.strip()
    ]
    if not terminal:
        raise ValueError("trace has no recorded M11 decision input and output")
    final = max(terminal, key=lambda record: (record.step_id, record.ts))
    request = VerdictRequest.model_validate_json(final.input)
    recorded = Verdict.model_validate_json(final.output)
    if request.run_id != final.run_id or recorded.run_id != final.run_id:
        raise ValueError("M11 request and output do not belong to the trace run")
    replayed = evaluate(request)
    recorded_hash = _digest(recorded)
    replayed_hash = _digest(replayed)
    versions = dict(recorded.versions)
    return TraceReplayResponse(
        run_id=final.run_id,
        tool_results_replayed=sum(
            record.kind.value in {"tool_call", "llm_call"} for record in records
        ),
        verdict=replayed,
        recorded_verdict_sha256=recorded_hash,
        replayed_verdict_sha256=replayed_hash,
        matches_recorded=recorded_hash == replayed_hash,
        versions=versions,
    )


def replay(run_id: str, trace_dir: Path | None = None) -> int:
    directory = trace_dir or Path("traces")
    path = directory / f"{run_id}.jsonl"
    if not path.is_file():
        print(f"Trace not found: {path}", file=sys.stderr)
        return 1
    try:
        records = [
            TraceRecord.model_validate_json(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        result = replay_records(records)
    except (OSError, ValueError) as exc:
        print(f"Replay failed: {exc}", file=sys.stderr)
        return 2
    print(result.model_dump_json(indent=2))
    return 0 if result.matches_recorded else 3


if __name__ == "__main__":
    if len(sys.argv) not in {2, 3}:
        raise SystemExit("usage: python -m services.agentops.replay RUN_ID [TRACE_DIR]")
    raise SystemExit(replay(sys.argv[1], Path(sys.argv[2]) if len(sys.argv) == 3 else None))
