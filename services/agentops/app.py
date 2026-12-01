import json
import os
from pathlib import Path
from threading import Lock

from fastapi import HTTPException
from libs.schemas.models import (
    DriftReport,
    RunId,
    TraceRecord,
    TraceRecordsResponse,
    TraceWriteResponse,
)
from services.module_api import create_module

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
        repository.index(payload.run_id, payload.cost_usd, payload.latency_ms, "running")
    except Exception as exc:
        raise HTTPException(503, "trace index unavailable") from exc
    return TraceWriteResponse(accepted=True)


def read_trace(run_id: RunId) -> TraceRecordsResponse:
    path = TRACE_DIR / f"{run_id}.jsonl"
    if not path.is_file():
        raise HTTPException(404, "trace not found")
    return TraceRecordsResponse(
        records=[json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    )


def read_drift() -> DriftReport:
    result_dir = Path(os.getenv("EVAL_RESULTS_DIR", "eval/results"))
    reports = sorted(result_dir.glob("drift_*.json"), reverse=True)
    if not reports:
        raise HTTPException(404, "no ingestion drift report is available")
    try:
        return DriftReport.model_validate_json(reports[0].read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HTTPException(500, "latest drift report is invalid") from exc


app = create_module("M13", "M13 AgenticOps", {"/trace": write_trace}, ready_check=repository.ping)
app.add_api_route("/runs/{run_id}/trace", read_trace, methods=["GET"])
app.add_api_route("/drift/latest", read_drift, methods=["GET"])
