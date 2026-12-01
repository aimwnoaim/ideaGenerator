import hashlib
import json
import os
from datetime import UTC, datetime

from libs.cache import VersionedCache
from libs.schemas.models import EvidenceItem, HttpUrl, SearchRequest, SearchResponse
from pydantic import TypeAdapter
from redis import Redis
from services.module_api import create_module

URL = TypeAdapter(HttpUrl).validate_python
SAMPLES = [
    EvidenceItem(
        evidence_id="card_hn_01#c0",
        card_id="card_hn_01",
        quote="Phase 1 fixture: users report repeated workflow pain.",
        source="fixture_hackernews",
        url=URL("https://example.com/phase1/hackernews/1"),
        retrieved_at=datetime.now(UTC),
    ),
    EvidenceItem(
        evidence_id="card_gh_02#c0",
        card_id="card_gh_02",
        quote="Phase 1 fixture: an issue describes a missing capability.",
        source="fixture_github",
        url=URL("https://example.com/phase1/github/2"),
        retrieved_at=datetime.now(UTC),
    ),
    EvidenceItem(
        evidence_id="card_ph_03#c0",
        card_id="card_ph_03",
        quote="Phase 1 fixture: a launched product targets this customer group.",
        source="fixture_producthunt",
        url=URL("https://example.com/phase1/producthunt/3"),
        retrieved_at=datetime.now(UTC),
    ),
]


cache_client = Redis.from_url(os.getenv("REDIS_URL", "redis://redis:6379/0"), decode_responses=True)
cache = VersionedCache(cache_client, ttl_seconds=900)


def search(payload: SearchRequest) -> SearchResponse:
    query_key = hashlib.sha256(
        json.dumps(payload.model_dump(mode="json"), sort_keys=True).encode()
    ).hexdigest()
    key = cache.key(
        "retrieval",
        query_key,
        payload.profile_version,
        payload.rubric_version,
        payload.engine_version,
    )
    try:
        cached = cache.get(key)
        if cached:
            return SearchResponse(evidence=json.loads(cached), cache_hit=True)
        evidence = SAMPLES[: payload.limit]
        cache.set(key, json.dumps([item.model_dump(mode="json") for item in evidence]))
    except Exception:
        evidence = SAMPLES[: payload.limit]
    return SearchResponse(evidence=evidence, cache_hit=False)


def ready_check() -> None:
    cache_client.ping()


app = create_module("M6", "M6 Knowledge Base", {"/search": search}, ready_check=ready_check)
