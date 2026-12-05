"""M3 thin supervisor. Every stage is traced and progress is pushed to M1."""

import asyncio
import hashlib
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from libs.schemas.models import (
    CompetitorLookupResponse,
    Dimension,
    DiscoveredIdea,
    DiscoveryOrchestrationRequest,
    DiscoveryOrchestrationResponse,
    ExistingProduct,
    FeatureResponse,
    GapResponse,
    HealthResponse,
    HttpUrl,
    IdeaGap,
    IdeaGenerationRequest,
    IdeaGenerationResponse,
    IngestRequest,
    IngestResponse,
    NicheListResponse,
    PartialRerunRequest,
    ProgressEvent,
    RawIdea,
    RunOrchestrationRequest,
    RunStatus,
    ScoutResponse,
    SearchRequest,
    SearchResponse,
    StudentProfile,
    TraceKind,
    TraceRecord,
    ValidationPlanResponse,
    Verdict,
    VerdictRequest,
)
from pydantic import TypeAdapter
from redis.asyncio import Redis

from .guards import require_evidence
from .rerun import clarification_can_change_verdict, reusable_checkpoint
from .state import BudgetExceeded, BudgetLimits, RunState, WorkflowState, state_dict

app = FastAPI(title="M3 Workflow Orchestrator", version="0.1.0")
SERVICES = {
    "M2": os.getenv("M2_URL", "http://profile:8000"),
    "M4": os.getenv("M4_URL", "http://scouts:8000"),
    "M5": os.getenv("M5_URL", "http://tools:8000"),
    "M6": os.getenv("M6_URL", "http://kb:8000"),
    "M7": os.getenv("M7_URL", "http://analyst:8000"),
    "M8": os.getenv("M8_URL", "http://ideation:8000"),
    "M9": os.getenv("M9_URL", "http://validators:8000"),
    "M10": os.getenv("M10_URL", "http://scorer:8000"),
    "M11": os.getenv("M11_URL", "http://verdict:8000"),
    "M12": os.getenv("M12_URL", "http://critic:8000"),
    "M13": os.getenv("M13_URL", "http://agentops:8000"),
}
BUDGET_CONFIG = os.getenv("BUDGET_CONFIG", "config/budgets.json")
DIMENSIONS: tuple[Dimension, ...] = tuple(Dimension)
redis = Redis.from_url(os.getenv("REDIS_URL", "redis://redis:6379/0"), decode_responses=True)


def budget_settings() -> dict:
    path = Path(BUDGET_CONFIG)
    if not path.exists():
        return {
            "per_run": {
                "max_pages": 40,
                "max_steps": 32,
                "max_tokens": 12000,
                "max_cost_usd": 0.25,
            },
            "approval_required_above_usd": 0.10,
            "deep_search_cost_estimate_usd": 0.12,
            "deep_search_min_evidence": 3,
            "deep_search_page_reserve": 10,
            "approval_timeout_seconds": 120,
        }
    return json.loads(path.read_text(encoding="utf-8"))


def limits() -> dict[str, int | float]:
    return budget_settings()["per_run"]


def guard_budget(run: RunState) -> None:
    BudgetLimits.from_mapping(limits()).enforce(run)


async def _save_state(run: RunState) -> None:
    await redis.setex(
        f"run:{run.run_id}:orchestration:{run.flow}", 86400, json.dumps(state_dict(run))
    )


async def _load_state(run_id: str, flow: str) -> RunState | None:
    stored = await redis.get(f"run:{run_id}:orchestration:{flow}")
    if stored is None:
        return None
    try:
        return RunState.from_dict(json.loads(stored))
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        await redis.delete(f"run:{run_id}:orchestration:{flow}")
        return None


async def _move(run: RunState, state: WorkflowState) -> None:
    run.transition(state)
    await _save_state(run)


async def _count_step(run: RunState, pages: int = 0) -> None:
    run.step += 1
    run.pages += pages
    guard_budget(run)
    await _save_state(run)


async def _wait_for_approval(run_id: str, timeout_seconds: float) -> str | None:
    key = f"run:{run_id}:approval"
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        decision = await redis.get(key)
        if decision in {"approve", "decline"}:
            await redis.delete(key)
            return decision
        await asyncio.sleep(min(0.5, max(0, deadline - time.monotonic())))
    return None


def _published_at(value: object) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, int | float) and not isinstance(value, bool):
        return datetime.fromtimestamp(value, UTC)
    if isinstance(value, str):
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    raise ValueError("scout publication time has an unsupported format")


def _scoring_features(features: FeatureResponse) -> dict[str, float | int | str | bool]:
    """Exclude M7 evidence IDs from M9/M10's scalar feature map."""
    return features.model_dump(mode="json", exclude={"evidence_ids"})


async def _run_deep_search(
    client: httpx.AsyncClient,
    req: RunOrchestrationRequest,
    run: RunState,
    estimate_usd: float,
) -> None:
    settings = budget_settings()
    reserve = int(settings.get("deep_search_page_reserve", 10))
    page_limit = int(limits()["max_pages"])
    if page_limit - run.pages - reserve < 20 and not run.checkpoint.get("deep_search_complete"):
        raise BudgetExceeded("pages", page_limit + 1, page_limit)
    requires_approval = estimate_usd > float(settings.get("approval_required_above_usd", 0.10))
    if not run.checkpoint.get("deep_search_authorized"):
        if requires_approval:
            if run.state != WorkflowState.AWAITING_APPROVAL:
                await redis.delete(f"run:{req.run_id}:approval")
                await _move(run, WorkflowState.AWAITING_APPROVAL)
                await _event(
                    client,
                    req,
                    "orchestrator",
                    "approval_required",
                    f"M4 deep search is estimated at ${estimate_usd:.3f} local compute cost. "
                    f"Approve or decline with POST /runs/{req.run_id}/approve.",
                    tool="deep_search",
                    estimated_cost=estimate_usd,
                )
            decision = await _wait_for_approval(
                req.run_id, float(settings.get("approval_timeout_seconds", 120))
            )
            if decision != "approve":
                await _move(run, WorkflowState.BUDGET_STOP)
                status = "approval_timeout" if decision is None else "declined"
                await _trace(
                    client,
                    req,
                    run.step + 1,
                    "approval_gate",
                    TraceKind.DECISION,
                    f"estimated deep-search cost ${estimate_usd:.3f}",
                    status,
                )
                raise PermissionError(status)
            await _move(run, WorkflowState.EVIDENCE)
            await _trace(
                client,
                req,
                run.step + 1,
                "approval_gate",
                TraceKind.DECISION,
                f"estimated deep-search cost ${estimate_usd:.3f}",
                "approved",
                cost_usd=estimate_usd,
            )
        run.checkpoint["deep_search_authorized"] = True
    if not run.checkpoint.get("deep_search_cost_charged"):
        run.cost_usd += estimate_usd
        guard_budget(run)
        run.checkpoint["deep_search_cost_charged"] = True
        await _save_state(run)
    for source in ("hackernews", "github", "producthunt"):
        if run.checkpoint.get("deep_search_complete"):
            break
        scout_key = f"scout:{source}"
        if scout_key not in run.checkpoint and page_limit - run.pages - reserve < 20:
            break
        if scout_key in run.checkpoint:
            scout = ScoutResponse.model_validate(run.checkpoint[scout_key])
        else:
            raw = await _post(client, "M4", "/scout", {"idea": req.idea, "source": source})
            scout = ScoutResponse.model_validate(raw)
            scout.items = scout.items[:20]
            run.checkpoint[scout_key] = scout.model_dump(mode="json")
            await _save_state(run)
        items = scout.items
        counted_key = f"scout_counted:{source}"
        if not run.checkpoint.get(counted_key):
            run.step += 1
            run.pages += len(items)
            run.checkpoint[counted_key] = True
            guard_budget(run)
            await _save_state(run)
        trace_key = f"scout_traced:{source}"
        if not run.checkpoint.get(trace_key):
            await _trace(
                client,
                req,
                run.step,
                "source_scout",
                TraceKind.TOOL_CALL,
                req.idea,
                json.dumps({"source": source, "status": scout.status, "items": items}),
            )
            run.checkpoint[trace_key] = True
            await _save_state(run)
        if items and not run.checkpoint.get(f"ingested:{source}"):
            raw_ideas = [
                RawIdea.model_validate(
                    {
                        "name": item["name"],
                        "summary": item["summary"],
                        "url": item["url"],
                        "source": item["source"],
                        "external_id": item.get("external_id"),
                        "published_at": _published_at(item.get("published_at")),
                    }
                )
                for item in items
            ]
            ingest = IngestRequest(source=source, items=raw_ideas)
            result = IngestResponse.model_validate(
                await _post(client, "M6", "/ingest", ingest.model_dump(mode="json"))
            )
            await _trace(
                client,
                req,
                run.step + 1,
                "knowledge_ingestion",
                TraceKind.TOOL_CALL,
                source,
                result.model_dump_json(),
            )
            run.checkpoint[f"ingest_result:{source}"] = result.model_dump(mode="json")
        run.checkpoint[f"ingested:{source}"] = True
        await _save_state(run)
    run.checkpoint["deep_search_complete"] = True
    await _save_state(run)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", module="M3")


@app.get("/ready", response_model=HealthResponse)
async def ready() -> HealthResponse:
    try:
        await redis.ping()
    except Exception as exc:
        raise HTTPException(503, "orchestrator state store unavailable") from exc
    return HealthResponse(status="ready", module="M3")


async def _post(client: httpx.AsyncClient, module: str, path: str, payload: dict) -> dict:
    last_error: Exception | None = None
    for attempt in range(2):
        try:
            response = await client.post(f"{SERVICES[module]}{path}", json=payload)
            response.raise_for_status()
            return response.json()
        except (
            httpx.TimeoutException,
            httpx.ConnectError,
            httpx.ReadError,
            httpx.HTTPStatusError,
        ) as exc:
            last_error = exc
            if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code < 500:
                raise
            if attempt == 1:
                raise
    raise RuntimeError("service call failed") from last_error


async def _get(client: httpx.AsyncClient, module: str, path: str) -> dict:
    last_error: Exception | None = None
    for attempt in range(2):
        try:
            response = await client.get(f"{SERVICES[module]}{path}")
            response.raise_for_status()
            return response.json()
        except (
            httpx.TimeoutException,
            httpx.ConnectError,
            httpx.ReadError,
            httpx.HTTPStatusError,
        ) as exc:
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
    estimated_cost: float | None = None,
) -> None:
    event = ProgressEvent(
        run_id=req.run_id,
        agent=agent,
        kind=kind,
        message=message,
        tool=tool,
        spend_usd=spend,
        estimated_cost_usd=estimated_cost,
    )
    response = await client.post(str(req.event_callback), json=event.model_dump(mode="json"))
    response.raise_for_status()


@app.post("/orchestrate/validate", response_model=RunStatus)
async def validate(req: RunOrchestrationRequest) -> RunStatus:
    started = time.monotonic()
    flow = f"validate:{req.idea_id}"
    run = await _load_state(req.run_id, flow) or RunState(run_id=req.run_id, flow=flow)
    if run.state == WorkflowState.COMPLETE:
        if "result" in run.checkpoint:
            return RunStatus(
                run_id=req.run_id,
                status="complete",
                result=Verdict.model_validate(run.checkpoint["result"]),
            )
        return RunStatus(
            run_id=req.run_id,
            status=str(run.checkpoint.get("terminal_status", "insufficient_evidence")),
            error=str(run.checkpoint.get("terminal_error", "Run completed without a verdict.")),
        )
    if run.state == WorkflowState.BUDGET_STOP:
        return RunStatus(
            run_id=req.run_id,
            status=str(run.checkpoint.get("terminal_status", "budget_stop")),
            error=str(run.checkpoint.get("terminal_error", "Run budget reached.")),
        )
    if run.state == WorkflowState.FAILED:
        return RunStatus(
            run_id=req.run_id,
            status="failed",
            error=str(run.checkpoint.get("terminal_error", "Run failed.")),
        )
    async with httpx.AsyncClient(timeout=20) as client:
        try:
            if run.state == WorkflowState.QUEUED:
                await _move(run, WorkflowState.INTAKE)
                await _event(
                    client,
                    req,
                    "orchestrator",
                    "agent_start",
                    "Starting evidence-first validation",
                )
            if run.state == WorkflowState.INTAKE:
                await _move(run, WorkflowState.EVIDENCE)

            if "initial_search" not in run.checkpoint:
                raw_search = await _post(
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
                initial_search = SearchResponse.model_validate(raw_search)
                run.checkpoint["initial_search"] = initial_search.model_dump(mode="json")
                run.step += 1
                run.pages += len(initial_search.evidence)
                guard_budget(run)
                await _save_state(run)
                await _trace(
                    client,
                    req,
                    run.step,
                    "knowledge_base",
                    TraceKind.TOOL_CALL,
                    req.idea,
                    initial_search.model_dump_json(),
                    cache_hit=initial_search.cache_hit,
                )
            initial_search = SearchResponse.model_validate(run.checkpoint["initial_search"])
            evidence = initial_search.evidence
            minimum_evidence = int(budget_settings().get("deep_search_min_evidence", 3))
            if len(evidence) < minimum_evidence:
                estimate = float(budget_settings().get("deep_search_cost_estimate_usd", 0.12))
                try:
                    await _run_deep_search(client, req, run, estimate)
                except PermissionError as exc:
                    status = str(exc)
                    run.checkpoint["terminal_status"] = status
                    run.checkpoint["terminal_error"] = (
                        "Deep search approval timed out."
                        if status == "approval_timeout"
                        else "Deep search was declined."
                    )
                    await _save_state(run)
                    await _event(
                        client,
                        req,
                        "approval_gate",
                        status,
                        "Deep search approval timed out."
                        if status == "approval_timeout"
                        else "Deep search was declined; no scout sources were queried.",
                        tool="deep_search",
                    )
                    return RunStatus(
                        run_id=req.run_id,
                        status=status,
                        error=run.checkpoint["terminal_error"],
                    )
                if "final_search" not in run.checkpoint:
                    final_raw = await _post(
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
                    final_search = SearchResponse.model_validate(final_raw)
                    run.checkpoint["final_search"] = final_search.model_dump(mode="json")
                    run.step += 1
                    run.pages += len(final_search.evidence)
                    guard_budget(run)
                    await _save_state(run)
                    await _trace(
                        client,
                        req,
                        run.step,
                        "knowledge_base",
                        TraceKind.TOOL_CALL,
                        req.idea,
                        final_search.model_dump_json(),
                        cache_hit=final_search.cache_hit,
                    )
                final_search = SearchResponse.model_validate(run.checkpoint["final_search"])
                evidence = final_search.evidence
            if not evidence:
                run.checkpoint["terminal_status"] = "insufficient_evidence"
                run.checkpoint["terminal_error"] = (
                    "No relevant KB or scout evidence was found; demand, competition and feasibility could not be scored."
                )
                await _move(run, WorkflowState.COMPLETE)
                return RunStatus(
                    run_id=req.run_id,
                    status="insufficient_evidence",
                    error=run.checkpoint["terminal_error"],
                )
            evidence = require_evidence(evidence)
            if "features" not in run.checkpoint:
                features_raw = await _post(
                    client,
                    "M7",
                    "/features",
                    {"idea": req.idea, "evidence_ids": [e.evidence_id for e in evidence]},
                )
                features = FeatureResponse.model_validate(features_raw)
                run.checkpoint["features"] = features.model_dump(mode="json")
                run.step += 1
                guard_budget(run)
                await _save_state(run)
                await _trace(
                    client,
                    req,
                    run.step,
                    "analyst",
                    TraceKind.TOOL_CALL,
                    req.idea,
                    features.model_dump_json(),
                )
            features = FeatureResponse.model_validate(run.checkpoint["features"])

            if run.state == WorkflowState.EVIDENCE:
                await _move(run, WorkflowState.SCORING)
            if "plan" not in run.checkpoint:
                plan_raw = await _post(
                    client,
                    "M9",
                    "/validate",
                    {
                        "idea": req.idea,
                        "profile": req.profile.model_dump(mode="json"),
                        "run_id": req.run_id,
                        "evidence": [item.model_dump(mode="json") for item in evidence],
                        "computed_features": _scoring_features(features),
                    },
                )
                plan = ValidationPlanResponse.model_validate(plan_raw)
                run.checkpoint["plan"] = plan.model_dump(mode="json")
                run.step += 1 + len(plan.scores)
                run.tokens += sum(score.tokens_in + score.tokens_out for score in plan.scores)
                run.cost_usd += sum(score.cost_usd for score in plan.scores)
                guard_budget(run)
                await _save_state(run)
                await _trace(
                    client,
                    req,
                    run.step - len(plan.scores),
                    "validation_agents",
                    TraceKind.DECISION,
                    req.idea,
                    plan.model_dump_json(),
                )
                for index, score in enumerate(plan.scores, start=1):
                    await _trace(
                        client,
                        req,
                        run.step - len(plan.scores) + index,
                        f"{score.dimension.value}_scorer",
                        TraceKind.LLM_CALL,
                        req.idea,
                        score.model_dump_json(),
                        tokens_in=score.tokens_in,
                        tokens_out=score.tokens_out,
                        cost_usd=score.cost_usd,
                    )
            plan = ValidationPlanResponse.model_validate(run.checkpoint["plan"])

            verdict_req = VerdictRequest(
                idea_id=req.idea_id,
                version=int(run.checkpoint.get("next_version", 1)),
                run_id=req.run_id,
                profile=req.profile,
                scores=plan.scores,
                evidence=evidence,
                estimated_hours=plan.estimated_hours,
                risk_blocker=plan.risk_blocker,
                duplicate_product=plan.duplicate_product,
                rubric_version="rubrics@v2",
            )
            if run.state == WorkflowState.SCORING:
                await _move(run, WorkflowState.VERDICT)
            if "result" not in run.checkpoint:
                result_raw = await _post(
                    client, "M11", "/verdict", verdict_req.model_dump(mode="json")
                )
                result = Verdict.model_validate(result_raw)
                run.checkpoint["result"] = result.model_dump(mode="json")
                run.step += 1
                guard_budget(run)
                await _save_state(run)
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
            result = Verdict.model_validate(run.checkpoint["result"])

            await _event(
                client, req, "orchestrator", "run_complete", "Validation complete", spend=0
            )
            await _move(run, WorkflowState.COMPLETE)
            return RunStatus(run_id=req.run_id, status="complete", result=result)
        except Exception as exc:
            try:
                if run.state not in {WorkflowState.COMPLETE, WorkflowState.FAILED}:
                    run.checkpoint["terminal_error"] = str(exc)[:500]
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
            if isinstance(exc, BudgetExceeded):
                run.checkpoint["terminal_status"] = status
                await _save_state(run)
            return RunStatus(run_id=req.run_id, status=status, error=str(exc)[:500])


@app.post("/orchestrate/partial-rerun", response_model=RunStatus)
async def partial_rerun(payload: PartialRerunRequest) -> RunStatus:
    """Start a new run while retaining checkpoints unaffected by the user change."""
    request = payload.request
    parent = await _load_state(payload.previous_run_id, f"validate:{request.idea_id}")
    if parent is None:
        raise HTTPException(404, "previous run checkpoints were not found")
    # Validate the declared change before persisting any new state.
    checkpoint = reusable_checkpoint(parent.checkpoint, payload.changed_fields)
    previous_result = parent.checkpoint.get("result")
    next_version = (
        Verdict.model_validate(previous_result).version + 1 if previous_result is not None else 1
    )
    checkpoint["next_version"] = next_version
    checkpoint["partial_rerun_from"] = payload.previous_run_id
    run = RunState(
        run_id=request.run_id,
        flow=f"validate:{request.idea_id}",
        step=parent.step,
        pages=parent.pages,
        tokens=parent.tokens,
        cost_usd=parent.cost_usd,
        checkpoint=checkpoint,
    )
    await _save_state(run)
    if previous_result is not None:
        verdict = Verdict.model_validate(previous_result)
        if not clarification_can_change_verdict(verdict.sensitivity.model_dump()):
            # Sensitivity is recorded for the audit trail; a user change may still
            # be explicitly requested, so rerun it, but never ask a follow-up.
            run.checkpoint["clarification_skipped"] = "engine sensitivity reported no flips"
            await _save_state(run)
    return await validate(request)


@app.post("/orchestrate/discover", response_model=DiscoveryOrchestrationResponse)
async def discover(payload: DiscoveryOrchestrationRequest) -> DiscoveryOrchestrationResponse:
    run = RunState(run_id=payload.run_id, flow="discover")
    callback = TypeAdapter(HttpUrl).validate_python(
        f"http://gateway:8000/internal/runs/{payload.run_id}/events"
    )
    results: list[DiscoveredIdea] = []
    current_req: RunOrchestrationRequest | None = None
    async with httpx.AsyncClient(timeout=45) as client:
        try:
            await _move(run, WorkflowState.INTAKE)
            profile = StudentProfile.model_validate(
                await _get(client, "M2", f"/users/{payload.user_id}/profile")
            )
            await _count_step(run)
            current_req = RunOrchestrationRequest(
                run_id=payload.run_id,
                idea_id="discover",
                idea=payload.request.niche or "ranked niche discovery",
                profile=profile,
                event_callback=callback,
            )
            await _move(run, WorkflowState.EVIDENCE)
            niche_response = NicheListResponse.model_validate(
                await _post(client, "M7", "/niches", {})
            )
            await _count_step(run)
            await _trace(
                client,
                current_req,
                100 + run.step,
                "niche_analyst",
                TraceKind.TOOL_CALL,
                json.dumps({"requested_niche": payload.request.niche}),
                niche_response.model_dump_json(),
            )
            await _event(
                client,
                current_req,
                "niche_analyst",
                "agent_progress",
                f"Ranked {len(niche_response.niches)} knowledge-base niches",
            )
            niches = niche_response.niches
            if payload.request.niche:
                needle = payload.request.niche.casefold()
                niches = [
                    niche
                    for niche in niches
                    if needle in {niche.id.casefold(), niche.name.casefold()}
                ]
            else:
                niches = sorted(
                    niches,
                    key=lambda niche: (niche.trend == "rising", niche.mentions, niche.size),
                    reverse=True,
                )

            remaining = payload.request.limit
            for niche in niches:
                if remaining <= 0:
                    break
                raw_gaps = await _post(client, "M7", "/gaps", {"niche_id": niche.id})
                gap_payload = GapResponse.model_validate(raw_gaps)
                await _count_step(run)
                await _trace(
                    client,
                    current_req,
                    100 + run.step,
                    "gap_analyst",
                    TraceKind.TOOL_CALL,
                    niche.id,
                    json.dumps(raw_gaps, ensure_ascii=False),
                )
                gaps = [
                    IdeaGap(
                        problem=str(item["problem"]),
                        evidence_ids=item["evidence_ids"],
                        competitor_density=int(item["competitor_density"]),
                    )
                    for item in gap_payload.gaps
                ]
                await _event(
                    client,
                    current_req,
                    "gap_analyst",
                    "agent_progress",
                    f"Found {len(gaps)} evidence-backed gaps in {niche.name}",
                )
                if not gaps:
                    continue
                search_raw = await _post(
                    client,
                    "M6",
                    "/search",
                    SearchRequest(
                        query=f"{niche.name} " + " ".join(gap.problem for gap in gaps[:8]),
                        niche=niche.name,
                        limit=20,
                        profile_version=profile.profile_version,
                        rubric_version="rubrics@v2",
                        engine_version="m11@v2",
                    ).model_dump(mode="json"),
                )
                search = SearchResponse.model_validate(search_raw)
                evidence = search.evidence
                await _count_step(run, pages=len(evidence))
                await _event(
                    client,
                    current_req,
                    "knowledge_base",
                    "tool_call",
                    f"Retrieved {len(evidence)} evidence items for {niche.name}",
                    "hybrid_search",
                )
                await _trace(
                    client,
                    current_req,
                    100 + run.step,
                    "knowledge_base",
                    TraceKind.TOOL_CALL,
                    niche.name,
                    search.model_dump_json(),
                    cache_hit=search.cache_hit,
                )
                if not evidence:
                    continue
                evidence_ids = {item.evidence_id for item in evidence}
                gaps = [gap for gap in gaps if set(gap.evidence_ids).issubset(evidence_ids)]
                if not gaps:
                    continue
                competitor_payload = CompetitorLookupResponse.model_validate(
                    await _post(client, "M6", "/competitors", {"idea": niche.name, "limit": 10})
                )
                products = [
                    ExistingProduct(
                        card_id=item.card_id,
                        name=item.name,
                        customer=item.customer,
                        evidence_ids=[item.evidence.evidence_id],
                    )
                    for item in competitor_payload.candidates
                    if item.evidence.evidence_id in evidence_ids
                ]
                await _count_step(run)
                await _trace(
                    client,
                    current_req,
                    100 + run.step,
                    "competitor_lookup",
                    TraceKind.TOOL_CALL,
                    niche.name,
                    competitor_payload.model_dump_json(),
                )
                await _move(run, WorkflowState.IDEATION)
                generated = IdeaGenerationResponse.model_validate(
                    await _post(
                        client,
                        "M8",
                        "/generate",
                        IdeaGenerationRequest(
                            profile=profile,
                            niche=niche.name,
                            gaps=gaps[:20],
                            evidence=evidence[:100],
                            existing_products=products,
                            run_id=payload.run_id,
                        ).model_dump(mode="json"),
                    )
                )
                await _count_step(run)
                await _trace(
                    client,
                    current_req,
                    100 + run.step,
                    "idea_generation",
                    TraceKind.DECISION,
                    json.dumps(
                        {"niche": niche.name, "profile": profile.model_dump(exclude={"user_id"})},
                        ensure_ascii=False,
                    ),
                    generated.model_dump_json(),
                )
                await _move(run, WorkflowState.GAP_ANALYSIS)
                await _move(run, WorkflowState.DEBATE)
                current_req = RunOrchestrationRequest(
                    run_id=payload.run_id,
                    idea_id="discover",
                    idea=niche.name,
                    profile=profile,
                    event_callback=callback,
                )
                await _event(
                    client,
                    current_req,
                    "ideator",
                    "agent_progress",
                    f"M8 debate produced {len(generated.ideas)} evidence-grounded ideas for {niche.name}",
                )
                for idea in generated.ideas[:remaining]:
                    idea_id = "idea_" + hashlib.sha256(idea.title.encode()).hexdigest()[:12]
                    current_req = RunOrchestrationRequest(
                        run_id=payload.run_id,
                        idea_id=idea_id,
                        idea=f"{idea.title}. {idea.problem} {idea.solution}",
                        profile=profile,
                        event_callback=callback,
                    )
                    validation = await validate(current_req)
                    if validation.status == "budget_stop":
                        await _move(run, WorkflowState.BUDGET_STOP)
                        break
                    if validation.status != "complete" or validation.result is None:
                        continue
                    verdict = validation.result
                    results.append(
                        DiscoveredIdea(
                            idea=idea,
                            verdict=verdict,
                            short_reason=(
                                f"{verdict.verdict.value}: {verdict.score:.1f}/100; "
                                f"{verdict.stability.value.lower()}"
                            ),
                        )
                    )
                    remaining -= 1
                    if remaining <= 0:
                        break
                if run.state == WorkflowState.BUDGET_STOP or remaining <= 0:
                    break
            if run.state == WorkflowState.BUDGET_STOP:
                return DiscoveryOrchestrationResponse(
                    status="budget_stop",
                    run_id=payload.run_id,
                    ideas=results,
                    error="Run budget reached; approval or a smaller request is required.",
                )
            if run.state == WorkflowState.EVIDENCE:
                await _move(run, WorkflowState.COMPLETE)
            if run.state == WorkflowState.DEBATE:
                if results:
                    await _move(run, WorkflowState.SCORING)
                    await _move(run, WorkflowState.VERDICT)
                else:
                    await _move(run, WorkflowState.COMPLETE)
            if run.state != WorkflowState.COMPLETE:
                await _move(run, WorkflowState.COMPLETE)
            return DiscoveryOrchestrationResponse(
                status="complete" if results else "insufficient_evidence",
                run_id=payload.run_id,
                ideas=results,
            )
        except Exception as exc:
            if run.state not in {WorkflowState.COMPLETE, WorkflowState.FAILED}:
                try:
                    await _move(
                        run,
                        WorkflowState.BUDGET_STOP
                        if isinstance(exc, BudgetExceeded)
                        else WorkflowState.FAILED,
                    )
                except ValueError:
                    pass
            if current_req is not None:
                try:
                    await _event(
                        client,
                        current_req,
                        "orchestrator",
                        "run_error",
                        f"Discovery failed: {type(exc).__name__}",
                    )
                except Exception:
                    pass
            return DiscoveryOrchestrationResponse(
                status="budget_stop" if isinstance(exc, BudgetExceeded) else "failed",
                run_id=payload.run_id,
                ideas=[],
                error=(
                    "Run budget reached; approval or a smaller request is required."
                    if isinstance(exc, BudgetExceeded)
                    else f"Discovery failed: {type(exc).__name__}"
                ),
            )
