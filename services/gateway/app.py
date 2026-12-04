"""M1 public API gateway. It is the browser's only backend entry point."""

import asyncio
import hashlib
import json
import os
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import jwt
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from libs.schemas.models import (
    AnswerRequest,
    ApprovalRequest,
    AuthResponse,
    ChallengeRequest,
    CompareRequest,
    DiscoverRequest,
    DiscoveryOrchestrationRequest,
    DiscoveryOrchestrationResponse,
    GenericResponse,
    HealthResponse,
    HttpUrl,
    LoginRequest,
    ProfileUpdate,
    ProgressEvent,
    RegisterRequest,
    RunId,
    RunOrchestrationRequest,
    RunResponse,
    RunStatus,
    RuntimeConfig,
    StudentProfile,
    ValidateRequest,
    Verdict,
    WhatIfRequest,
)
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, generate_latest
from pydantic import TypeAdapter
from redis.asyncio import Redis


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    await resume_pending_runs()
    yield


app = FastAPI(title="M1 API Gateway", version="0.1.0", lifespan=lifespan)
origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "").split(",") if x.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Authorization", "Content-Type"],
)
redis = Redis.from_url(os.getenv("REDIS_URL", "redis://redis:6379/0"), decode_responses=True)
M2_URL = os.getenv("M2_URL", "http://profile:8000")
M3_URL = os.getenv("M3_URL", "http://orchestrator:8000")
RUBRIC_VERSION = os.getenv("RUBRIC_VERSION", "rubrics@v2")
ENGINE_VERSION = os.getenv("ENGINE_VERSION", "m11@v2")
PROMPT_VERSION = os.getenv("PROMPT_VERSION", "scoring@v1")
PROFILE_WEIGHTS_VERSION = os.getenv("PROFILE_WEIGHTS_VERSION", "decision-config@v1")
JWT_SECRET = os.getenv("JWT_SECRET", "unsafe-local-development-secret-change-this")
bearer = HTTPBearer(auto_error=True)
requests_total = Counter("gateway_requests_total", "Gateway request count", ["route"])
rate_limited = Counter("gateway_rate_limited_total", "Rate limited gateway requests")


async def resume_pending_runs() -> None:
    async for key in redis.scan_iter(match="run:*:request:validate"):
        raw_request = await redis.get(key)
        if raw_request is None:
            continue
        run_id = key.split(":")[1]
        raw_status = await redis.get(f"run:{run_id}:status")
        if raw_status is None or RunStatus.model_validate_json(raw_status).status != "running":
            continue
        req = RunOrchestrationRequest.model_validate_json(raw_request)
        asyncio.create_task(_orchestrate(req))

    async for key in redis.scan_iter(match="run:*:request:discover"):
        raw_request = await redis.get(key)
        if raw_request is None:
            continue
        run_id = key.split(":")[1]
        raw_status = await redis.get(f"run:{run_id}:status")
        if raw_status is None or RunStatus.model_validate_json(raw_status).status != "running":
            continue
        discover_req = DiscoveryOrchestrationRequest.model_validate_json(raw_request)
        asyncio.create_task(_orchestrate_discover(discover_req))


cache_hits = Gauge("retrieval_cache_hits", "M6 retrieval cache hits")
cache_misses = Gauge("retrieval_cache_misses", "M6 retrieval cache misses")


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", module="M1")


@app.get("/ready", response_model=HealthResponse)
async def ready() -> HealthResponse:
    try:
        await redis.ping()
        async with httpx.AsyncClient(timeout=2) as client:
            response = await client.get(f"{M2_URL}/ready")
            response.raise_for_status()
    except Exception as exc:
        raise HTTPException(503, "gateway dependencies are unavailable") from exc
    return HealthResponse(status="ready", module="M1")


async def user_id(credentials: HTTPAuthorizationCredentials = Depends(bearer)) -> str:
    try:
        data = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=["HS256"])
        return str(data["sub"])
    except (jwt.PyJWTError, KeyError) as exc:
        raise HTTPException(401, "invalid or expired token") from exc


async def limit(request: Request, name: str, maximum: int = 20) -> None:
    source_ip = request.headers.get("x-real-ip") or (
        request.client.host if request.client else "unknown"
    )
    key = f"rate:{name}:{source_ip}"
    count = await redis.incr(key)
    if count == 1:
        await redis.expire(key, 60)
    if count > maximum:
        rate_limited.inc()
        raise HTTPException(429, "rate limit exceeded")


async def _m2_post(path: str, payload: dict) -> dict:
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.post(f"{M2_URL}{path}", json=payload)
    if response.status_code >= 400:
        raise HTTPException(
            response.status_code, response.json().get("detail", "profile service error")
        )
    return response.json()


@app.post("/auth/register", response_model=AuthResponse, status_code=201)
async def register(payload: RegisterRequest, request: Request):
    await limit(request, "register", maximum=5)
    requests_total.labels("register").inc()
    return await _m2_post("/auth/register", payload.model_dump())


@app.post("/auth/login", response_model=AuthResponse)
async def login(payload: LoginRequest, request: Request):
    await limit(request, "login", maximum=10)
    requests_total.labels("login").inc()
    return await _m2_post("/auth/login", payload.model_dump())


@app.get("/profile", response_model=StudentProfile)
async def get_profile(uid: str = Depends(user_id)):
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(f"{M2_URL}/users/{uid}/profile")
    if response.status_code >= 400:
        raise HTTPException(
            response.status_code, response.json().get("detail", "profile service error")
        )
    return response.json()


@app.put("/profile", response_model=StudentProfile)
async def put_profile(payload: ProfileUpdate, uid: str = Depends(user_id)):
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.put(
            f"{M2_URL}/users/{uid}/profile", json=payload.model_dump(mode="json")
        )
    if response.status_code >= 400:
        raise HTTPException(
            response.status_code, response.json().get("detail", "profile service error")
        )
    return response.json()


async def _store_status(run_id: RunId, value: RunStatus, owner_id: str | None = None) -> None:
    await redis.set(f"run:{run_id}:status", value.model_dump_json(), ex=86400)
    if owner_id:
        await redis.set(f"run:{run_id}:owner", owner_id, ex=86400)


async def _require_owner(run_id: RunId, owner_id: str) -> None:
    owner = await redis.get(f"run:{run_id}:owner")
    if owner is None:
        raise HTTPException(404, "run not found")
    if owner != owner_id:
        raise HTTPException(403, "run belongs to another account")


def verdict_cache_key(idea: str, profile: StudentProfile) -> str:
    from libs.cache import VersionedCache

    digest = hashlib.sha256(
        json.dumps(
            {"idea": idea.strip(), "profile": profile.model_dump(mode="json")}, sort_keys=True
        ).encode()
    ).hexdigest()
    return VersionedCache.key(
        "verdict",
        digest,
        profile.profile_version,
        f"{RUBRIC_VERSION}:{PROMPT_VERSION}",
        f"{ENGINE_VERSION}:{PROFILE_WEIGHTS_VERSION}",
    )


async def _orchestrate(req: RunOrchestrationRequest) -> None:
    result = await _call_orchestrator(
        req.run_id, "/orchestrate/validate", req.model_dump(mode="json")
    )
    await _store_status(req.run_id, result)
    if result.status == "complete" and result.result is not None:
        key = verdict_cache_key(req.idea, req.profile)
        await redis.setex(f"{key}:value", 900, result.result.model_dump_json())


async def _orchestrate_discover(req: DiscoveryOrchestrationRequest) -> None:
    try:
        response = await _call_orchestrator_raw(
            "/orchestrate/discover", req.model_dump(mode="json")
        )
        discovery = DiscoveryOrchestrationResponse.model_validate(response)
        result = RunStatus(
            run_id=req.run_id,
            status=discovery.status,
            discovery=discovery,
            error=discovery.error,
        )
    except Exception as exc:
        result = RunStatus(
            run_id=req.run_id,
            status="failed",
            error=f"discovery orchestrator unavailable: {type(exc).__name__}",
        )
    await _store_status(req.run_id, result)


async def _call_orchestrator_raw(path: str, payload: dict) -> dict:
    last_error: Exception | None = None
    for attempt in range(4):
        try:
            async with httpx.AsyncClient(timeout=600) as client:
                response = await client.post(f"{M3_URL}{path}", json=payload)
            response.raise_for_status()
            return response.json()
        except (httpx.TransportError, httpx.HTTPStatusError) as exc:
            last_error = exc
            if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code < 500:
                raise
            if attempt < 3:
                await asyncio.sleep(min(2**attempt, 8))
    raise RuntimeError("orchestrator did not recover after bounded retries") from last_error


async def _call_orchestrator(run_id: str, path: str, payload: dict) -> RunStatus:
    try:
        response = await _call_orchestrator_raw(path, payload)
        return RunStatus.model_validate(response)
    except Exception as exc:
        return RunStatus(
            run_id=run_id,
            status="failed",
            error=f"orchestrator unavailable: {type(exc).__name__}",
        )


@app.post("/validate", response_model=RunResponse, status_code=202)
async def validate(payload: ValidateRequest, request: Request, uid: str = Depends(user_id)):
    await limit(request, "validate", maximum=10)
    async with httpx.AsyncClient(timeout=10) as client:
        profile_response = await client.get(f"{M2_URL}/users/{uid}/profile")
    if profile_response.status_code == 404:
        raise HTTPException(409, "save a profile before starting validation")
    profile_response.raise_for_status()
    profile = StudentProfile.model_validate(profile_response.json())
    run_id = f"run_{uuid.uuid4().hex[:16]}"
    cache_key = verdict_cache_key(payload.idea, profile)
    cached = await redis.get(f"{cache_key}:value")
    if cached:
        cache_hits.inc()
        cached_verdict = Verdict.model_validate_json(cached).model_copy(
            update={
                "run_id": run_id,
                "idea_id": "idea_" + hashlib.sha256(payload.idea.strip().encode()).hexdigest()[:12],
            }
        )
        await _store_status(
            run_id, RunStatus(run_id=run_id, status="complete", result=cached_verdict), uid
        )
        event = ProgressEvent(
            run_id=run_id,
            agent="verdict_cache",
            kind="run_complete",
            message="Returned a cached verdict using matching profile, rubric and engine versions.",
            tool="verdict_cache",
        )
        await redis.rpush(f"run:{run_id}:events", event.model_dump_json())
        await redis.expire(f"run:{run_id}:events", 86400)
        return RunResponse(run_id=run_id, status="complete")
    cache_misses.inc()
    await redis.incr("metrics:cache:misses")
    await _store_status(run_id, RunStatus(run_id=run_id, status="running"), uid)
    req = RunOrchestrationRequest(
        run_id=run_id,
        idea_id="idea_" + hashlib.sha256(payload.idea.strip().encode()).hexdigest()[:12],
        idea=payload.idea,
        profile=profile,
        event_callback=TypeAdapter(HttpUrl).validate_python(
            f"http://gateway:8000/internal/runs/{run_id}/events"
        ),
    )
    await redis.setex(f"run:{run_id}:request:validate", 86400, req.model_dump_json())
    asyncio.create_task(_orchestrate(req))
    return RunResponse(run_id=run_id, status="running")


@app.post("/discover", response_model=RunResponse, status_code=202)
async def discover(payload: DiscoverRequest, request: Request, uid: str = Depends(user_id)):
    await limit(request, "discover", maximum=5)
    run_id = f"run_{uuid.uuid4().hex[:16]}"
    await _store_status(run_id, RunStatus(run_id=run_id, status="running"), uid)
    req = DiscoveryOrchestrationRequest(run_id=run_id, user_id=uid, request=payload)
    await redis.setex(f"run:{run_id}:request:discover", 86400, req.model_dump_json())
    asyncio.create_task(_orchestrate_discover(req))
    return RunResponse(run_id=run_id, status="running")


@app.post("/internal/runs/{run_id}/events", response_model=ProgressEvent)
async def ingest_event(run_id: RunId, payload: ProgressEvent):
    if await redis.get(f"run:{run_id}:owner") is None:
        raise HTTPException(404, "run not found")
    if payload.run_id != run_id:
        raise HTTPException(422, "run id mismatch")
    await redis.rpush(f"run:{run_id}:events", payload.model_dump_json())
    await redis.expire(f"run:{run_id}:events", 86400)
    return payload


@app.get("/runs/{run_id}", response_model=RunStatus)
async def get_run(run_id: RunId, uid: str = Depends(user_id)):
    await _require_owner(run_id, uid)
    value = await redis.get(f"run:{run_id}:status")
    if value is None:
        raise HTTPException(404, "run not found")
    return RunStatus.model_validate_json(value)


@app.get("/runs/{run_id}/events")
async def run_events(run_id: RunId, uid: str = Depends(user_id)):
    await _require_owner(run_id, uid)
    if await redis.get(f"run:{run_id}:status") is None:
        raise HTTPException(404, "run not found")

    async def stream() -> AsyncIterator[str]:
        index = 0
        while True:
            events = await redis.lrange(f"run:{run_id}:events", index, -1)
            for event in events:
                yield f"data: {event}\n\n"
                index += 1
            status = await redis.get(f"run:{run_id}:status")
            if status and RunStatus.model_validate_json(status).status != "running":
                yield "event: end\ndata: {}\n\n"
                break
            await asyncio.sleep(0.4)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/runs/{run_id}/answer", response_model=GenericResponse)
async def answer(run_id: RunId, payload: AnswerRequest, uid: str = Depends(user_id)):
    await _require_owner(run_id, uid)
    await redis.set(f"run:{run_id}:answer", payload.answer, ex=86400)
    return GenericResponse(status="accepted")


@app.post("/runs/{run_id}/approve", response_model=GenericResponse)
async def approve(run_id: RunId, payload: ApprovalRequest, uid: str = Depends(user_id)):
    await _require_owner(run_id, uid)
    await redis.set(f"run:{run_id}:approval", payload.decision, ex=86400)
    return GenericResponse(status="accepted")


@app.get("/ideas", response_model=GenericResponse)
async def ideas(uid: str = Depends(user_id)):
    del uid
    raise HTTPException(501, "idea history is not implemented in Phase 1")


@app.get("/ideas/{idea_id}/versions", response_model=GenericResponse)
async def versions(idea_id: str, uid: str = Depends(user_id)):
    del idea_id, uid
    raise HTTPException(501, "idea version history is not implemented in Phase 1")


@app.get("/compare", response_model=GenericResponse)
async def compare(idea_ids: CompareRequest = Depends(), uid: str = Depends(user_id)):
    del idea_ids, uid
    raise HTTPException(501, "idea comparison is not implemented in Phase 1")


@app.post("/ideas/{idea_id}/challenge", response_model=GenericResponse)
async def challenge(idea_id: str, payload: ChallengeRequest, uid: str = Depends(user_id)):
    del idea_id, payload, uid
    raise HTTPException(501, "claim challenge is not implemented in Phase 1")


@app.post("/ideas/{idea_id}/whatif", response_model=GenericResponse)
async def whatif(idea_id: str, payload: WhatIfRequest, uid: str = Depends(user_id)):
    del idea_id, payload, uid
    raise HTTPException(501, "what-if versions are not implemented in Phase 1")


@app.get("/config.json", response_model=RuntimeConfig)
async def config() -> RuntimeConfig:
    return RuntimeConfig(apiBaseUrl=os.getenv("PUBLIC_API_BASE_URL", "/api"))


@app.get("/metrics")
async def metrics():
    try:
        cache_hits.set(float(await redis.get("metrics:cache:hits") or 0))
        cache_misses.set(float(await redis.get("metrics:cache:misses") or 0))
    except Exception:
        pass
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
