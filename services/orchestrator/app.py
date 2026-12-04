"""M3 thin supervisor. Every stage is traced and progress is pushed to M1."""

import json
import os
import time
from pathlib import Path

import httpx
from fastapi import FastAPI
from libs.schemas.models import (
    Dimension,
    DiscoveryOrchestrationRequest,
    DiscoveryOrchestrationResponse,
    EvidenceItem,
    HealthResponse,
    ProgressEvent,
    RunOrchestrationRequest,
    RunStatus,
    SearchRequest,
    TraceKind,
    TraceRecord,
    ValidationPlanResponse,
    Verdict,
    VerdictRequest,
)
from redis.asyncio import Redis

from .guards import require_evidence
from .state import BudgetExceeded, BudgetLimits, RunState, WorkflowState, state_dict

app = FastAPI(title="M3 Workflow Orchestrator", version="0.1.0")
SERVICES = {
    "M4": os.getenv("M4_URL", "http://scouts:8000"),
    "M5": os.getenv("M5_URL", "http://tools:8000"),
    "M6": os.getenv("M6_URL", "http://kb:8000"),
    "M7": os.getenv("M7_URL", "http://analyst:8000"),
    "M9": os.getenv("M9_URL", "http://validators:8000"),
    "M10": os.getenv("M10_URL", "http://scorer:8000"),
    "M11": os.getenv("M11_URL", "http://verdict:8000"),
    "M12": os.getenv("M12_URL", "http://critic:8000"),
    "M13": os.getenv("M13_URL", "http://agentops:8000"),
}
BUDGET_CONFIG = os.getenv("BUDGET_CONFIG", "config/budgets.json")
DIMENSIONS: tuple[Dimension, ...] = tuple(Dimension)
redis = Redis.from_url(os.getenv("REDIS_URL", "redis://redis:6379/0"), decode_responses=True)


def limits() -> dict[str, int | float]:
    path = Path(BUDGET_CONFIG)
    if not path.exists():
        return {"max_pages": 40, "max_steps": 32, "max_tokens": 12000, "max_cost_usd": 0.25}
    return json.loads(path.read_text(encoding="utf-8"))["per_run"]


def guard_budget(run: RunState) -> None:
    BudgetLimits.from_mapping(limits()).enforce(run)


async def _save_state(run: RunState) -> None:
    await redis.setex(f"run:{run.run_id}:orchestration", 86400, json.dumps(state_dict(run)))


async def _move(run: RunState, state: WorkflowState) -> None:
    run.transition(state)
    await _save_state(run)


async def _count_step(run: RunState, pages: int = 0) -> None:
    run.step += 1
    run.pages += pages
    guard_budget(run)
    await _save_state(run)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", module="M3")


@app.get("/ready", response_model=HealthResponse)
def ready() -> HealthResponse:
    return HealthResponse(status="ready", module="M3")


async def _post(client: httpx.AsyncClient, module: str, path: str, payload: dict) -> dict:
    last_error: Exception | None = None
    for attempt in range(2):
        try:
            response = await client.post(f"{SERVICES[module]}{path}", json=payload)
            response.raise_for_status()
            return response.json()
        except (httpx.TimeoutException, httpx.ConnectError, httpx.HTTPStatusError) as exc:
            last_error = exc
            if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code < 500:
                raise
            if attempt == 1:
                raise
    raise RuntimeError("service call failed") from last_error


async def _trace(
    client: httpx.AsyncClient,
    req: RunOrchestrationRequest,
    step: int,
    agent: str,
    kind: TraceKind,
    input_value: str,
    output_value: str,
    cache_hit: bool = False,
    latency_ms: int = 0,
    tokens_in: int = 0,
    tokens_out: int = 0,
    cost_usd: float = 0,
) -> None:
    await _post(
        client,
        "M13",
        "/trace",
        TraceRecord(
            run_id=req.run_id,
            step_id=step,
            parent_step=step - 1 if step else None,
            agent=agent,
            kind=kind,
            input=input_value,
            output=output_value,
            latency_ms=latency_ms,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=cost_usd,
            cache_hit=cache_hit,
        ).model_dump(mode="json"),
    )


async def _event(
    client: httpx.AsyncClient,
    req: RunOrchestrationRequest,
    agent: str,
    kind: str,
    message: str,
    tool: str | None = None,
    spend: float = 0,
) -> None:
    event = ProgressEvent(
        run_id=req.run_id, agent=agent, kind=kind, message=message, tool=tool, spend_usd=spend
    )
    response = await client.post(str(req.event_callback), json=event.model_dump(mode="json"))
    response.raise_for_status()


@app.post("/orchestrate/validate", response_model=RunStatus)
async def validate(req: RunOrchestrationRequest) -> RunStatus:
    started = time.monotonic()
    run = RunState(run_id=req.run_id, flow="validate")
    async with httpx.AsyncClient(timeout=20) as client:
        try:
            await _move(run, WorkflowState.INTAKE)
            await _event(
                client, req, "orchestrator", "agent_start", "Starting evidence-first validation"
            )
            scout = await _post(client, "M4", "/scout", {"idea": req.idea})
            await _count_step(run)
            await _trace(client, req, run.step, "scout", TraceKind.TOOL_CALL, req.idea, str(scout))
            await _event(
                client, req, "scout", "tool_call", "Scout sources are ready", "scout_sources"
            )
            await _move(run, WorkflowState.EVIDENCE)
            search = await _post(
                client,
                "M6",
                "/search",
                SearchRequest(
                    query=req.idea,
                    profile_version=req.profile.profile_version,
                    rubric_version="rubrics@v2",
                    engine_version="m11@v2",
                ).model_dump(mode="json"),
            )
            evidence = require_evidence(
                [EvidenceItem.model_validate(item) for item in search["evidence"]]
            )
            await _count_step(run, pages=len(evidence))
            await _trace(
                client,
                req,
                run.step,
                "knowledge_base",
                TraceKind.TOOL_CALL,
                req.idea,
                str(search),
                cache_hit=bool(search.get("cache_hit")),
            )
            await _event(
                client,
                req,
                "knowledge_base",
                "tool_call",
                f"Retrieved {len(evidence)} evidence items",
                "hybrid_search",
            )

            features = await _post(
                client,
                "M7",
                "/features",
                {"idea": req.idea, "evidence_ids": [e.evidence_id for e in evidence]},
            )
            await _count_step(run)
            await _trace(
                client, req, run.step, "analyst", TraceKind.TOOL_CALL, req.idea, str(features)
            )
            await _event(
                client, req, "analyst", "agent_progress", "Computed niche and trend features"
            )

            await _move(run, WorkflowState.SCORING)
            plan_raw = await _post(
                client,
                "M9",
                "/validate",
                {
                    "idea": req.idea,
                    "profile": req.profile.model_dump(mode="json"),
                    "run_id": req.run_id,
                    "evidence": [item.model_dump(mode="json") for item in evidence],
                    "computed_features": features,
                },
            )
            plan = ValidationPlanResponse.model_validate(plan_raw)
            scores = plan.scores
            await _count_step(run)
            await _trace(
                client,
                req,
                run.step,
                "validation_agents",
                TraceKind.DECISION,
                req.idea,
                plan.model_dump_json(),
            )
            run.tokens += sum(score.tokens_in + score.tokens_out for score in scores)
            run.cost_usd += sum(score.cost_usd for score in scores)
            for index, score in enumerate(scores, start=1):
                await _trace(
                    client,
                    req,
                    run.step + index,
                    f"{score.dimension.value}_scorer",
                    TraceKind.LLM_CALL,
                    req.idea,
                    score.model_dump_json(),
                    tokens_in=score.tokens_in,
                    tokens_out=score.tokens_out,
                    cost_usd=score.cost_usd,
                )
            run.step += len(scores)
            guard_budget(run)
            await _save_state(run)

            verdict_req = VerdictRequest(
                idea_id=req.idea_id,
                version=1,
                run_id=req.run_id,
                profile=req.profile,
                scores=scores,
                evidence=evidence,
                estimated_hours=plan.estimated_hours,
                risk_blocker=plan.risk_blocker,
                duplicate_product=plan.duplicate_product,
                rubric_version="rubrics@v2",
            )
            result_raw = await _post(client, "M11", "/verdict", verdict_req.model_dump(mode="json"))
            result = Verdict.model_validate(result_raw)
            await _move(run, WorkflowState.VERDICT)
            await _count_step(run)
            await _trace(
                client,
                req,
                run.step,
                "verdict_engine",
                TraceKind.DECISION,
                verdict_req.model_dump_json(),
                result.model_dump_json(),
                latency_ms=int((time.monotonic() - started) * 1000),
            )

            await _event(
                client, req, "orchestrator", "run_complete", "Validation complete", spend=0
            )
            await _move(run, WorkflowState.COMPLETE)
            return RunStatus(run_id=req.run_id, status="complete", result=result)
        except Exception as exc:
            try:
                if run.state not in {WorkflowState.COMPLETE, WorkflowState.FAILED}:
                    if isinstance(exc, BudgetExceeded):
                        await _move(run, WorkflowState.BUDGET_STOP)
                    else:
                        await _move(run, WorkflowState.FAILED)
                await _event(
                    client,
                    req,
                    "orchestrator",
                    "run_error",
                    f"Validation failed: {type(exc).__name__}",
                )
            except Exception:
                pass
            status = "budget_stop" if isinstance(exc, BudgetExceeded) else "failed"
            return RunStatus(run_id=req.run_id, status=status, error=str(exc)[:500])


@app.post("/orchestrate/discover", response_model=DiscoveryOrchestrationResponse)
def discover(payload: DiscoveryOrchestrationRequest) -> DiscoveryOrchestrationResponse:
    return DiscoveryOrchestrationResponse(status="stub", run_id=payload.run_id, ideas=[])
