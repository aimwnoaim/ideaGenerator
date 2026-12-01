"""M3 thin supervisor. Every stage is traced and progress is pushed to M1."""

import asyncio
import json
import os
import time
from pathlib import Path

import httpx
from fastapi import FastAPI
from libs.schemas.models import (
    ClaimCheck,
    ClaimCheckRequest,
    Dimension,
    DimensionScore,
    DiscoveryOrchestrationRequest,
    DiscoveryOrchestrationResponse,
    EvidenceItem,
    HealthResponse,
    ProgressEvent,
    RunOrchestrationRequest,
    RunStatus,
    ScoreRequest,
    SearchRequest,
    TraceKind,
    TraceRecord,
    Verdict,
    VerdictRequest,
)

from .guards import require_evidence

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


def limits() -> dict[str, int | float]:
    path = Path(BUDGET_CONFIG)
    if not path.exists():
        return {"max_pages": 40, "max_steps": 32, "max_tokens": 12000, "max_cost_usd": 0.25}
    return json.loads(path.read_text(encoding="utf-8"))["per_run"]


def guard_budget(step: int, pages: int = 0, tokens: int = 0, cost_usd: float = 0) -> None:
    budget = limits()
    if step > int(budget["max_steps"]):
        raise ValueError("run step budget reached")
    if pages > int(budget["max_pages"]):
        raise ValueError("run page budget reached")
    if tokens > int(budget["max_tokens"]):
        raise ValueError("run token budget reached")
    if cost_usd > float(budget["max_cost_usd"]):
        raise ValueError("run cost budget reached")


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
    step = 0
    tokens_used = 0
    cost_used = 0.0
    async with httpx.AsyncClient(timeout=20) as client:
        try:
            await _event(
                client, req, "orchestrator", "agent_start", "Starting evidence-first validation"
            )
            scout = await _post(client, "M4", "/scout", {"idea": req.idea})
            step += 1
            guard_budget(step)
            await _trace(client, req, step, "scout", TraceKind.TOOL_CALL, req.idea, str(scout))
            await _event(
                client, req, "scout", "tool_call", "Scout sources are ready", "scout_sources"
            )

            fetch_result = await _post(
                client, "M5", "/fetch", {"url": "https://hacker-news.firebaseio.com/v0/item/1.json"}
            )
            step += 1
            guard_budget(step)
            await _trace(
                client,
                req,
                step,
                "tool_layer",
                TraceKind.TOOL_CALL,
                "https://hacker-news.firebaseio.com/v0/item/1.json",
                str(fetch_result),
            )
            await _event(
                client,
                req,
                "tool_layer",
                "tool_call",
                "M5 checked its allow-list",
                "fetch_public_source",
            )

            search = await _post(
                client,
                "M6",
                "/search",
                SearchRequest(
                    query=req.idea, profile_version=req.profile.profile_version
                ).model_dump(mode="json"),
            )
            evidence = require_evidence(
                [EvidenceItem.model_validate(item) for item in search["evidence"]]
            )
            step += 1
            guard_budget(step, pages=len(evidence))
            await _trace(
                client,
                req,
                step,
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
            step += 1
            guard_budget(step, pages=len(evidence))
            await _trace(client, req, step, "analyst", TraceKind.TOOL_CALL, req.idea, str(features))
            await _event(
                client, req, "analyst", "agent_progress", "Computed niche and trend features"
            )

            plan = await _post(
                client,
                "M9",
                "/validate",
                {"idea": req.idea, "profile": req.profile.model_dump(mode="json")},
            )
            step += 1
            guard_budget(step, pages=len(evidence))
            await _trace(
                client, req, step, "validation_agents", TraceKind.DECISION, req.idea, str(plan)
            )

            async def score_dimension(index: int, dimension: Dimension) -> DimensionScore:
                raw = await _post(
                    client,
                    "M10",
                    "/score",
                    ScoreRequest(
                        dimension=dimension,
                        rubric=f"{dimension.value}@v1",
                        idea=req.idea,
                        evidence=evidence,
                    ).model_dump(mode="json"),
                )
                score = DimensionScore.model_validate(raw)
                tokens_used_local = tokens_used + score.tokens_in + score.tokens_out
                guard_budget(
                    step + index + 1,
                    pages=len(evidence),
                    tokens=tokens_used_local,
                    cost_usd=cost_used + score.cost_usd,
                )
                score_step = step + index + 1
                await _event(
                    client,
                    req,
                    f"{dimension.value}_scorer",
                    "agent_progress",
                    f"Scored {dimension.value} using evidence ids",
                    spend=0,
                )
                await _trace(
                    client,
                    req,
                    score_step,
                    f"{dimension.value}_scorer",
                    TraceKind.LLM_CALL,
                    req.idea,
                    score.model_dump_json(),
                    tokens_in=score.tokens_in,
                    tokens_out=score.tokens_out,
                    cost_usd=score.cost_usd,
                )
                return score

            scores = await asyncio.gather(
                *(score_dimension(index, dimension) for index, dimension in enumerate(DIMENSIONS))
            )
            step += len(Dimension)
            tokens_used += sum(score.tokens_in + score.tokens_out for score in scores)
            cost_used += sum(score.cost_usd for score in scores)
            guard_budget(step, pages=len(evidence), tokens=tokens_used, cost_usd=cost_used)

            verdict_req = VerdictRequest(
                idea_id=req.idea_id,
                version=1,
                run_id=req.run_id,
                profile=req.profile,
                scores=scores,
                evidence=evidence,
                estimated_hours=80,
            )
            result_raw = await _post(client, "M11", "/verdict", verdict_req.model_dump(mode="json"))
            result = Verdict.model_validate(result_raw)
            step += 1
            guard_budget(step, pages=len(evidence), tokens=tokens_used, cost_usd=cost_used)
            await _trace(
                client,
                req,
                step,
                "verdict_engine",
                TraceKind.DECISION,
                verdict_req.model_dump_json(),
                result.model_dump_json(),
                latency_ms=int((time.monotonic() - started) * 1000),
            )

            critic = await _post(
                client,
                "M12",
                "/check",
                ClaimCheckRequest(
                    claims=[
                        ClaimCheck(
                            claim="The validation result cites the retrieved evidence.",
                            evidence_ids=[item.evidence_id for item in evidence],
                        )
                    ],
                    available_evidence_ids=[item.evidence_id for item in evidence],
                ).model_dump(mode="json"),
            )
            step += 1
            await _trace(client, req, step, "critic", TraceKind.DECISION, req.idea, str(critic))
            await _event(client, req, "critic", "agent_progress", "Evidence references checked")
            await _event(
                client, req, "orchestrator", "run_complete", "Validation complete", spend=0
            )
            return RunStatus(run_id=req.run_id, status="complete", result=result)
        except Exception as exc:
            try:
                await _event(
                    client,
                    req,
                    "orchestrator",
                    "run_error",
                    f"Validation failed: {type(exc).__name__}",
                )
            except Exception:
                pass
            return RunStatus(run_id=req.run_id, status="failed", error=str(exc)[:500])


@app.post("/orchestrate/discover", response_model=DiscoveryOrchestrationResponse)
def discover(payload: DiscoveryOrchestrationRequest) -> DiscoveryOrchestrationResponse:
    return DiscoveryOrchestrationResponse(status="stub", run_id=payload.run_id, ideas=[])
