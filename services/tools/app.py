import os
from urllib.parse import urlparse

from fastapi import HTTPException
from libs.schemas.models import FetchRequest, GenericResponse
from redis import Redis
from services.module_api import create_module

ALLOWLIST = {
    "hacker-news.firebaseio.com",
    "api.github.com",
    "oauth.reddit.com",
    "api.producthunt.com",
}
redis = Redis.from_url(os.getenv("REDIS_URL", "redis://redis:6379/0"), decode_responses=True)


def fetch(payload: FetchRequest) -> GenericResponse:
    host = (urlparse(str(payload.url)).hostname or "").lower()
    if host not in ALLOWLIST:
        raise HTTPException(400, "domain is not in the M5 allow-list")
    try:
        key = f"m5:requests:{host}"
        count = redis.incr(key)
        if count == 1:
            redis.expire(key, 60)
    except Exception as exc:
        raise HTTPException(503, "M5 rate-limit store is unavailable") from exc
    if count > int(os.getenv("M5_REQUESTS_PER_MINUTE", "30")):
        raise HTTPException(429, "M5 source rate limit exceeded")
    return GenericResponse(
        status="stub",
        data={
            "url": str(payload.url),
            "host": host,
            "message": "connector scheduled; no fetch in phase 1",
        },
    )


def ready_check() -> None:
    redis.ping()


app = create_module("M5", "M5 Controlled Tool Layer", {"/fetch": fetch}, ready_check=ready_check)
