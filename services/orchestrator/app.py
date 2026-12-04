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


async def _run_deep_search(
    client: httpx.AsyncClient,
    req: RunOrchestrationRequest,
    run: RunState,
    estimate_usd: float,
) -> None:
    settings = budget_settings()
    reserve = int(settings.get("deep_search_page_reserve", 10))
    page_limit = int(limits()["max_pages"])
    if page_limit - run.pages - reserve < 20:
        raise BudgetExceeded("pages", page_limit + 1, page_limit)
    requires_approval = estimate_usd > float(settings.get("approval_required_above_usd", 0.10))
    if requires_approval:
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
    run.cost_usd += estimate_usd
    guard_budget(run)
    await _save_state(run)
    remaining_pages = page_limit - run.pages - reserve
    for source in ("hackernews", "github", "producthunt"):
        if remaining_pages < 20:
            break
        raw = await _post(client, "M4", "/scout", {"idea": req.idea, "source": source})
        scout = ScoutResponse.model_validate(raw)
        items = scout.items[:20]
        await _count_step(run, pages=len(items))
        await _trace(
            client,
            req,
            run.step,
            "source_scout",
            TraceKind.TOOL_CALL,
            req.idea,
            json.dumps({"source": source, "status": scout.status, "items": items}),
        )
        if items:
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
        remaining_pages = int(limits()["max_pages"]) - run.pages - reserve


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
        except (httpx.TimeoutException, httpx.ConnectError, httpx.HTTPStatusError) as exc:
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
    run = RunState(run_id=req.run_id, flow="validate")
    async with httpx.AsyncClient(timeout=20) as client:
        try:
            await _move(run, WorkflowState.INTAKE)
            await _event(
                client, req, "orchestrator", "agent_start", "Starting evidence-first validation"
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
            search_response = SearchResponse.model_validate(search)
            evidence = search_response.evidence
            await _count_step(run, pages=len(evidence))
            await _trace(
                client,
                req,
                run.step,
                "knowledge_base",
                TraceKind.TOOL_CALL,
                req.idea,
                str(search),
                cache_hit=search_response.cache_hit,
            )
            minimum_evidence = int(budget_settings().get("deep_search_min_evidence", 3))
            if len(evidence) < minimum_evidence:
                estimate = float(budget_settings().get("deep_search_cost_estimate_usd", 0.12))
                try:
                    await _run_deep_search(client, req, run, estimate)
                except PermissionError as exc:
                    status = str(exc)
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
                        error=(
                            "Deep search approval timed out."
                            if status == "approval_timeout"
                            else "Deep search was declined."
                        ),
                    )
                search_raw = await _post(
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
                search_response = SearchResponse.model_validate(search_raw)
                evidence = search_response.evidence
                await _count_step(run, pages=len(evidence))
                await _trace(
                    client,
                    req,
                    run.step,
                    "knowledge_base",
                    TraceKind.TOOL_CALL,
                    req.idea,
                    search_response.model_dump_json(),
                    cache_hit=search_response.cache_hit,
                )
            if not evidence:
                await _move(run, WorkflowState.COMPLETE)
                return RunStatus(
                    run_id=req.run_id,
                    status="insufficient_evidence",
                    error="No relevant KB or scout evidence was found; demand, competition and feasibility could not be scored.",
                )
            evidence = require_evidence(evidence)
            await _event(
                client,
                req,
                "knowledge_base",
                "tool_call",
                f"Retrieved {len(evidence)} evidence items",
                "hybrid_search",
            )

            features_raw = await _post(
                client,
                "M7",
                "/features",
                {"idea": req.idea, "evidence_ids": [e.evidence_id for e in evidence]},
            )
            features = FeatureResponse.model_validate(features_raw)
            await _count_step(run)
            await _trace(
                client,
                req,
                run.step,
                "analyst",
                TraceKind.TOOL_CALL,
                req.idea,
                features.model_dump_json(),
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
                    "computed_features": features.model_dump(mode="json"),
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
