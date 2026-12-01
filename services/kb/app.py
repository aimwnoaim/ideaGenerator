"""M6: Postgres hybrid retrieval with RRF, citations, and Redis response caching."""

import hashlib
import json
import os
from datetime import UTC, datetime

from fastapi import HTTPException
from libs.cache import VersionedCache
from libs.schemas.models import (
    CardLookupRequest,
    CompetitorCandidate,
    CompetitorLookupRequest,
    CompetitorLookupResponse,
    CoverageRequest,
    CoverageResponse,
    CoverageRow,
    EvidenceItem,
    IdeaCard,
    IngestRequest,
    IngestResponse,
    KnowledgeStatsResponse,
    SearchRequest,
    SearchResponse,
    SourceCountsRequest,
    SourceCountsResponse,
)
from redis import Redis
from services.kb.ingestion import _embedding_literal, embed, ingest
from services.module_api import create_module
from sqlalchemy import create_engine, text

cache_client = Redis.from_url(os.getenv("REDIS_URL", "redis://redis:6379/0"), decode_responses=True)
cache = VersionedCache(cache_client, ttl_seconds=900)


def reciprocal_rank_fusion(
    vector_rows: list[dict], keyword_rows: list[dict], limit: int, k: int = 60
):
    fused: dict[str, tuple[float, dict]] = {}
    for rows in (vector_rows, keyword_rows):
        for rank, row in enumerate(rows, start=1):
            chunk_id = row["chunk_id"]
            previous = fused.get(chunk_id)
            score = previous[0] if previous is not None else 0.0
            fused[chunk_id] = (score + 1 / (k + rank), row)
    return sorted(fused.values(), key=lambda item: item[0], reverse=True)[:limit]


def _engine():
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is required for M6")
    return create_engine(database_url, pool_pre_ping=True)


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
    except Exception as exc:
        raise HTTPException(503, "retrieval cache is unavailable") from exc
    if cached:
        return SearchResponse(evidence=json.loads(cached), cache_hit=True)

    engine = _engine()
    try:
        vector = embed(payload.query)
        filters = ["c.stale = false"]
        params: dict = {
            "vector": _embedding_literal(vector),
            "query": payload.query,
            "limit": payload.limit * 8,
        }
        if payload.source:
            filters.append("s.platform = :source")
            params["source"] = payload.source
        if payload.niche:
            filters.append("n.name ILIKE :niche")
            params["niche"] = f"%{payload.niche}%"
        if payload.published_after:
            filters.append("ch.published_at >= :published_after")
            params["published_after"] = payload.published_after
        where = " AND ".join(filters)
        with engine.connect() as conn:
            vector_rows = (
                conn.execute(
                    text(
                        "SELECT ch.chunk_id,ch.card_id,ch.content,s.platform,s.url,s.fetched_at, "
                        "ch.embedding <=> CAST(:vector AS vector) AS distance "
                        "FROM chunks ch JOIN cards c ON c.id=ch.card_id "
                        "JOIN card_sources s ON s.card_id=c.id LEFT JOIN niches n ON n.id=c.niche_id "
                        f"WHERE {where} AND ch.embedding IS NOT NULL "
                        "ORDER BY distance LIMIT :limit"
                    ),
                    params,
                )
                .mappings()
                .all()
            )
            keyword_rows = (
                conn.execute(
                    text(
                        "SELECT ch.chunk_id,ch.card_id,ch.content,s.platform,s.url,s.fetched_at, "
                        "ts_rank_cd(to_tsvector('english', ch.content), websearch_to_tsquery('english', :query)) AS rank "
                        "FROM chunks ch JOIN cards c ON c.id=ch.card_id "
                        "JOIN card_sources s ON s.card_id=c.id LEFT JOIN niches n ON n.id=c.niche_id "
                        f"WHERE {where} AND to_tsvector('english', ch.content) @@ websearch_to_tsquery('english', :query) "
                        "ORDER BY rank DESC LIMIT :limit"
                    ),
                    params,
                )
                .mappings()
                .all()
            )
        ranked = reciprocal_rank_fusion(vector_rows, keyword_rows, payload.limit)
        evidence = [
            EvidenceItem(
                evidence_id=row["chunk_id"],
                card_id=row["card_id"],
                quote=row["content"],
                source=row["platform"],
                url=row["url"],
                retrieved_at=datetime.now(UTC),
            )
            for _, row in ranked
        ]
        cache.set(key, json.dumps([item.model_dump(mode="json") for item in evidence]))
        return SearchResponse(evidence=evidence, cache_hit=False)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(503, f"knowledge-base query failed: {type(exc).__name__}") from exc
    finally:
        engine.dispose()


def ingest_route(payload: IngestRequest) -> IngestResponse:
    try:
        return ingest(payload)
    except Exception as exc:
        raise HTTPException(503, f"ingestion failed: {type(exc).__name__}") from exc


def card_by_id(payload: CardLookupRequest) -> IdeaCard:
    card_id = payload.card_id
    engine = _engine()
    try:
        with engine.connect() as conn:
            row = (
                conn.execute(
                    text(
                        "SELECT c.id,c.name,c.one_liner,c.problem,c.customer,c.metadata,c.stale FROM cards c WHERE c.id=:id"
                    ),
                    {"id": card_id},
                )
                .mappings()
                .first()
            )
            if not row:
                raise HTTPException(404, "card not found")
            return IdeaCard.model_validate(row["metadata"])
    finally:
        engine.dispose()


def competitors(payload: CompetitorLookupRequest) -> CompetitorLookupResponse:
    """Return named, cited product cards retrieved for same-user competitor review."""
    matches = search(SearchRequest(query=payload.idea, limit=payload.limit)).evidence
    candidates = []
    seen: set[str] = set()
    for item in matches:
        if item.card_id in seen:
            continue
        seen.add(item.card_id)
        try:
            card = card_by_id(CardLookupRequest(card_id=item.card_id))
        except HTTPException as exc:
            if exc.status_code == 404:
                continue
            raise
        candidates.append(
            CompetitorCandidate(
                card_id=card.id, name=card.name, customer=card.customer, evidence=item
            )
        )
    return CompetitorLookupResponse(candidates=candidates)


def source_counts(payload: SourceCountsRequest) -> SourceCountsResponse:
    query = payload.query
    engine = _engine()
    try:
        with engine.connect() as conn:
            rows = (
                conn.execute(
                    text(
                        "SELECT s.platform,count(DISTINCT c.id) AS cards "
                        "FROM cards c JOIN card_sources s ON s.card_id=c.id "
                        "WHERE to_tsvector('english', c.name || ' ' || c.one_liner) @@ websearch_to_tsquery('english', :query) "
                        "GROUP BY s.platform ORDER BY s.platform"
                    ),
                    {"query": query},
                )
                .mappings()
                .all()
            )
            independent_sources = conn.execute(
                text(
                    "SELECT count(DISTINCT s.url) FROM cards c JOIN card_sources s ON s.card_id=c.id "
                    "WHERE to_tsvector('english', c.name || ' ' || c.one_liner) "
                    "@@ websearch_to_tsquery('english', :query)"
                ),
                {"query": query},
            ).scalar_one()
        return SourceCountsResponse(
            query=query,
            platform_counts={row["platform"]: row["cards"] for row in rows},
            n_sources=independent_sources,
            n_platforms=len(rows),
        )
    finally:
        engine.dispose()


def coverage(payload: CoverageRequest | None = None) -> CoverageResponse:
    engine = _engine()
    try:
        with engine.connect() as conn:
            rows = (
                conn.execute(
                    text(
                        "SELECT n.id,n.name,count(DISTINCT c.id) AS cards, "
                        "max(s.fetched_at) AS freshest, count(*) FILTER (WHERE c.stale) AS stale "
                        "FROM niches n LEFT JOIN cards c ON c.niche_id=n.id "
                        "LEFT JOIN card_sources s ON s.card_id=c.id GROUP BY n.id,n.name ORDER BY n.name"
                    )
                )
                .mappings()
                .all()
            )
        return CoverageResponse(niches=[CoverageRow.model_validate(dict(row)) for row in rows])
    finally:
        engine.dispose()


def stats(_payload: dict | None = None) -> KnowledgeStatsResponse:
    engine = _engine()
    try:
        with engine.connect() as conn:
            row = (
                conn.execute(
                    text(
                        "SELECT (SELECT count(*) FROM cards) cards, "
                        "(SELECT count(*) FROM cards WHERE stale) stale_cards, "
                        "(SELECT count(*) FROM card_sources) sources, "
                        "(SELECT count(DISTINCT platform) FROM card_sources) platforms, "
                        "(SELECT count(*) FROM niches WHERE size>0) niches, "
                        "(SELECT max(fetched_at) FROM card_sources) freshness_utc"
                    )
                )
                .mappings()
                .one()
            )
        return KnowledgeStatsResponse(**dict(row))
    finally:
        engine.dispose()


def ready_check() -> None:
    cache_client.ping()
    engine = _engine()
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    finally:
        engine.dispose()


app = create_module(
    "M6",
    "M6 Hybrid Knowledge Base",
    {
        "/search": search,
        "/ingest": ingest_route,
        "/card": card_by_id,
        "/competitors": competitors,
        "/source-counts": source_counts,
        "/coverage": coverage,
        "/stats": stats,
    },
    ready_check=ready_check,
)
