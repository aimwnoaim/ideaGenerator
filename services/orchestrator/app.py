"""M3 thin supervisor. Every stage is traced and progress is pushed to M1."""

import json
import os
import time
from pathlib import Path

import httpx
from fastapi import FastAPI
from libs.schemas.models import (
    Dimension,
    DiscoverRequest,
    DiscoveryOrchestrationRequest,
    DiscoveryOrchestrationResponse,
    EvidenceItem,
    HealthResponse,
    ProgressEvent,
    RunOrchestrationRequest,
    RunStatus,
    SearchRequest,
    StudentProfile,
    TraceKind,
    TraceRecord,
    ValidationPlanRequest,
    ValidationPlanResponse,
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
    "M8": os.getenv("M8_URL", "http://ideation:8000"),
    "M9": os.getenv("M9_URL", "http://validators:8000"),
    "M10": os.getenv("M10_URL", "http://scorer:8000"),
    "M11": os.getenv("M11_URL", "http://verdict:8000"),
    "M12": os.getenv("M12_URL", "http://critic:8000"),
    "M13": os.getenv("M13_URL", "http://agentops:8000"),
}
BUDGET_CONFIG = os.getenv("BUDGET_CONFIG", "config/budgets.json")
DIMENSIONS: tuple[Dimension, ...] = tuple(Dimension)


def _scalar_features(features: dict) -> dict[str, float | int | str | bool]:
    """Keep M7's metadata out of M9's scalar feature contract.

    The M7 response also carries ``evidence_ids`` for provenance. Passing that
    list as a computed feature violates ValidationPlanRequest's scalar-value
    schema and makes M9 reject an otherwise valid run with HTTP 422.
    """
    return {
        key: value for key, value in features.items() if isinstance(value, float | int | str | bool)
    }


def _validation_plan_payload(
    idea: str,
    profile: StudentProfile,
    run_id: str,
    evidence: list[EvidenceItem],
    features: dict,
) -> dict:
    return ValidationPlanRequest(
        idea=idea,
        profile=profile,
        run_id=run_id,
        evidence=evidence,
        computed_features=_scalar_features(features),
    ).model_dump(mode="json")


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
        except (httpx.TimeoutException, httpx.TransportError, httpx.HTTPStatusError) as exc:
            last_error = exc
            if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code < 500:
                detail = exc.response.text[:1000].strip()
                raise RuntimeError(
                    f"{module} {path} rejected the request with HTTP "
                    f"{exc.response.status_code}: {detail or 'no response detail'}"
                ) from exc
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
    async with httpx.AsyncClient(timeout=180) as client:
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
                    query=req.idea,
                    profile_version=req.profile.profile_version,
                    rubric_version="rubrics@v2",
                    engine_version="m11@v2",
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

            plan_raw = await _post(
                client,
                "M9",
                "/validate",
                _validation_plan_payload(req.idea, req.profile, req.run_id, evidence, features),
            )
            plan = ValidationPlanResponse.model_validate(plan_raw)
            scores = plan.scores
            step += 1
            guard_budget(step, pages=len(evidence))
            await _trace(
                client,
                req,
                step,
                "validation_agents",
                TraceKind.DECISION,
                req.idea,
                plan.model_dump_json(),
            )
            tokens_used += sum(score.tokens_in + score.tokens_out for score in scores)
            cost_used += sum(score.cost_usd for score in scores)
            for index, score in enumerate(scores, start=1):
                await _trace(
                    client,
                    req,
                    step + index,
                    f"{score.dimension.value}_scorer",
                    TraceKind.LLM_CALL,
                    req.idea,
                    score.model_dump_json(),
                    tokens_in=score.tokens_in,
                    tokens_out=score.tokens_out,
                    cost_usd=score.cost_usd,
                )
            step += len(scores)
            guard_budget(step, pages=len(evidence), tokens=tokens_used, cost_usd=cost_used)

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
            return RunStatus(
                run_id=req.run_id, status="failed", error=f"{type(exc).__name__}: {exc}"[:500]
            )


@app.post("/orchestrate/discover", response_model=DiscoveryOrchestrationResponse)
async def discover(payload: DiscoveryOrchestrationRequest) -> DiscoveryOrchestrationResponse:
    request: DiscoverRequest = payload.request
    async with httpx.AsyncClient(timeout=300) as client:
        try:
            if request.niche:
                queries = [request.niche]
            else:
                niches = await _post(client, "M7", "/niches", {})
                queries = [item["name"] for item in niches.get("niches", [])[: request.limit]]
            if not queries:
                return DiscoveryOrchestrationResponse(
                    status="insufficient_evidence", run_id=payload.run_id
                )

            ranked: list[dict] = []
            for index, query in enumerate(queries[: request.limit]):
                search = await _post(
                    client,
                    "M6",
                    "/search",
                    SearchRequest(
                        query=query,
                        niche=request.niche or query,
                        limit=10,
                        rubric_version="rubrics@v2",
                        engine_version="m11@v2",
                    ).model_dump(mode="json"),
                )
                evidence = require_evidence(
                    [EvidenceItem.model_validate(item) for item in search.get("evidence", [])]
                )
                if not evidence:
                    continue
                features = await _post(
                    client,
                    "M7",
                    "/features",
                    {"idea": query, "evidence_ids": [item.evidence_id for item in evidence]},
                )
                generated = await _post(
                    client,
                    "M8",
                    "/generate",
                    {
                        "profile": {
                            **payload.profile.model_dump(mode="json"),
                        },
                        "niche": query,
                        "evidence_ids": [item.evidence_id for item in evidence],
                        "evidence": [item.model_dump(mode="json") for item in evidence],
                    },
                )
                candidates = generated.get("ideas", []) or [query]
                for candidate_index, candidate in enumerate(candidates[:3]):
                    idea_text = str(candidate)
                    if len(idea_text.strip()) < 5:
                        continue
                    plan = ValidationPlanResponse.model_validate(
                        await _post(
                            client,
                            "M9",
                            "/validate",
                            _validation_plan_payload(
                                idea_text, payload.profile, payload.run_id, evidence, features
                            ),
                        )
                    )
                    result = Verdict.model_validate(
                        await _post(
                            client,
                            "M11",
                            "/verdict",
                            VerdictRequest(
                                idea_id=f"discovery_{index}_{candidate_index}_{payload.run_id}",
                                run_id=payload.run_id,
                                profile=payload.profile,
                                scores=plan.scores,
                                evidence=evidence,
                                estimated_hours=plan.estimated_hours,
                                risk_blocker=plan.risk_blocker,
                                duplicate_product=plan.duplicate_product,
                                rubric_version="rubrics@v2",
                            ).model_dump(mode="json"),
                        )
                    )
                    ranked.append(
                        {
                            "idea": {
                                "title": idea_text[:160],
                                "problem": evidence[0].quote[:1000],
                                "solution": idea_text,
                                "differentiator": "Generated from retrieved niche evidence",
                            },
                            "verdict": result.model_dump(mode="json"),
                            "short_reason": result.gate_reasons.get(
                                "evidence", "Ranked by M11 verdict score"
                            ),
                        }
                    )
            ranked.sort(key=lambda item: item["verdict"]["score"], reverse=True)
            return DiscoveryOrchestrationResponse(
                status="complete" if ranked else "insufficient_evidence",
                run_id=payload.run_id,
                ideas=ranked[: request.limit],
            )
        except Exception as exc:
            return DiscoveryOrchestrationResponse(
                status="failed", run_id=payload.run_id, error=f"{type(exc).__name__}: {exc}"[:500]
            )
