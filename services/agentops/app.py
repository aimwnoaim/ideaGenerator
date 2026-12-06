import json
import math
import os
from pathlib import Path
from threading import Lock

from fastapi import HTTPException
from fastapi.responses import Response
from libs.schemas.models import (
    DriftReport,
    RunId,
    TraceRecord,
    TraceRecordsResponse,
    TraceReplayResponse,
    TraceWriteResponse,
)
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Gauge, generate_latest
from services.module_api import create_module

from .replay import replay_records
from .repositories import TraceIndexRepository

TRACE_DIR = Path(os.getenv("TRACE_DIR", "/traces"))
DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql+psycopg://idea:idea@postgres:5432/idea_generator"
)
repository = TraceIndexRepository(DATABASE_URL)
write_lock = Lock()


def write_trace(payload: TraceRecord) -> TraceWriteResponse:
    TRACE_DIR.mkdir(parents=True, exist_ok=True)
    path = TRACE_DIR / f"{payload.run_id}.jsonl"
    with write_lock, path.open("a", encoding="utf-8") as stream:
        stream.write(payload.model_dump_json() + "\n")
    try:
        status = (
            "failed"
            if payload.error
            else "complete"
            if payload.agent == "verdict_engine" and payload.kind.value == "decision"
            else "running"
        )
        repository.index(payload.run_id, payload.cost_usd, payload.latency_ms, status)
    except Exception as exc:
        raise HTTPException(503, "trace index unavailable") from exc
    return TraceWriteResponse(accepted=True)


def read_trace(run_id: RunId) -> TraceRecordsResponse:
    path = TRACE_DIR / f"{run_id}.jsonl"
    if not path.is_file():
        raise HTTPException(404, "trace not found")
    return TraceRecordsResponse(
        records=[
            TraceRecord.model_validate_json(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    )


def replay_run(run_id: RunId) -> TraceReplayResponse:
    trace = read_trace(run_id)
    try:
        return replay_records(trace.records)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


def read_drift() -> DriftReport:
    result_dir = Path(os.getenv("EVAL_RESULTS_DIR", "eval/results"))
    reports = sorted(result_dir.glob("drift_*.json"), reverse=True)
    if not reports:
        raise HTTPException(404, "no ingestion drift report is available")
    try:
        report = DriftReport.model_validate_json(reports[0].read_text(encoding="utf-8"))
        previous_at = (
            DriftReport.model_validate_json(reports[1].read_text(encoding="utf-8")).created_at
            if len(reports) > 1
            else None
        )
        before, after = _verdict_distributions(previous_at, report.created_at)
        if before and after:
            labels = set(before) | set(after)
            before_total, after_total = sum(before.values()), sum(after.values())
            report = report.model_copy(
                update={
                    "before_verdict_distribution": before,
                    "after_verdict_distribution": after,
                    "verdict_distribution_shift_pct_points": {
                        label: round(
                            100 * after.get(label, 0) / after_total
                            - 100 * before.get(label, 0) / before_total,
                            2,
                        )
                        for label in labels
                    },
                }
            )
        return report
    except (OSError, ValueError) as exc:
        raise HTTPException(500, "latest drift report is invalid") from exc


def _verdict_distributions(previous_at, current_at) -> tuple[dict[str, int], dict[str, int]]:
    before: dict[str, int] = {}
    after: dict[str, int] = {}
    if not TRACE_DIR.is_dir():
        return before, after
    for path in TRACE_DIR.glob("*.jsonl"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = TraceRecord.model_validate_json(line)
            if record.agent != "verdict_engine" or record.kind.value != "decision":
                continue
            verdict = json.loads(record.output).get("verdict")
            if not verdict:
                continue
            if previous_at and previous_at <= record.ts < current_at:
                target = before
            elif record.ts >= current_at:
                target = after
            else:
                continue
            target[verdict] = target.get(verdict, 0) + 1
    return before, after


def metrics() -> Response:
    registry = CollectorRegistry()
    cost = Gauge(
        "idea_cost_per_verdict_usd", "Mean traced cost per completed verdict", registry=registry
    )
    latency = Gauge(
        "idea_agent_latency_ms",
        "Traced agent latency percentiles",
        ["agent", "quantile"],
        registry=registry,
    )
    cache = Gauge(
        "idea_cache_hit_ratio",
        "Fraction of traced cache lookups served from cache",
        registry=registry,
    )
    fallbacks = Gauge(
        "idea_model_fallbacks_total", "Traced model fallback calls", registry=registry
    )
    approvals = Gauge("idea_approvals_total", "Traced approval events", registry=registry)
    records: list[TraceRecord] = []
    if TRACE_DIR.is_dir():
        for path in TRACE_DIR.glob("*.jsonl"):
            records.extend(
                TraceRecord.model_validate_json(line)
                for line in path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            )
    completed = {
        str(row.run_id)
        for row in records
        if row.agent == "verdict_engine" and row.kind.value == "decision"
    }
    costs = {
        run: sum(row.cost_usd for row in records if str(row.run_id) == run) for run in completed
    }
    cost.set(sum(costs.values()) / len(costs) if costs else 0)
    lookups = [
        row
        for row in records
        if row.agent in {"kb", "knowledge_base"}
        or "search" in (row.tool or "").lower()
        or row.cache_hit
    ]
    cache.set(sum(row.cache_hit for row in lookups) / len(lookups) if lookups else 0)
    fallbacks.set(sum(row.tool == "fallback" for row in records))
    approvals.set(sum("approval" in f"{row.agent} {row.tool or ''}".lower() for row in records))
    for agent in {row.agent for row in records}:
        values = sorted(row.latency_ms for row in records if row.agent == agent)
        if values:
            latency.labels(agent, "0.5").set(values[math.ceil(len(values) * 0.5) - 1])
            latency.labels(agent, "0.95").set(values[math.ceil(len(values) * 0.95) - 1])
    return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)


app = create_module("M13", "M13 AgenticOps", {"/trace": write_trace}, ready_check=repository.ping)
app.add_api_route("/runs/{run_id}/trace", read_trace, methods=["GET"])
app.add_api_route("/runs/{run_id}/replay", replay_run, methods=["GET"])
app.add_api_route("/drift/latest", read_drift, methods=["GET"])
app.add_api_route("/metrics", metrics, methods=["GET"])
