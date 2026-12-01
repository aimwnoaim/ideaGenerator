"""Source scouts use only M5 and persist checkpoints in Redis."""

import json
import os

import httpx
from fastapi import HTTPException
from libs.schemas.models import ScoutRequest, ScoutResponse
from redis import Redis
from services.module_api import create_module

M5_URL = os.getenv("M5_URL", "http://tools:8000").rstrip("/")
SOURCES = {"hackernews", "github", "producthunt"}
redis = Redis.from_url(os.getenv("REDIS_URL", "redis://redis:6379/0"), decode_responses=True)


def _fetch(url: str, method: str = "GET", body: dict | None = None) -> dict:
    response = httpx.post(
        f"{M5_URL}/fetch",
        json={"url": url, "method": method, "body": body},
        timeout=30,
    )
    response.raise_for_status()
    result = response.json()
    if result.get("status") != "ok" or result.get("data", {}).get("untrusted") is not True:
        raise ValueError("M5 returned a result that is not marked as untrusted data")
    return result["data"]


def _json(data: dict):
    return json.loads(data["text"])


def _hackernews() -> tuple[list[dict], str]:
    ids = _json(_fetch("https://hacker-news.firebaseio.com/v0/topstories.json"))[:20]
    checkpoint_key = "scout:checkpoint:hackernews"
    old = set(json.loads(redis.get(checkpoint_key) or "[]"))
    rows: list[dict] = []
    seen: list[int] = []
    for item_id in ids:
        seen.append(item_id)
        if item_id in old:
            continue
        item = _json(_fetch(f"https://hacker-news.firebaseio.com/v0/item/{item_id}.json"))
        if item.get("type") not in {"story", "show"} or not item.get("title"):
            continue
        rows.append(
            {
                "name": item["title"],
                "summary": item.get("text", item["title"]),
                "url": item.get("url") or f"https://news.ycombinator.com/item?id={item_id}",
                "source": "hackernews",
                "external_id": str(item_id),
                "published_at": item.get("time"),
            }
        )
    redis.setex(checkpoint_key, 30 * 86400, json.dumps(seen))
    return rows, str(max(ids, default=0))


def _github() -> tuple[list[dict], str]:
    data = _fetch(
        "https://api.github.com/search/repositories?q=topic%3Astartup+OR+topic%3Asaas&sort=updated&per_page=20"
    )
    payload = _json(data)
    rows = [
        {
            "name": item["full_name"],
            "summary": item.get("description") or item["full_name"],
            "url": item["html_url"],
            "source": "github",
            "external_id": str(item["id"]),
            "published_at": item.get("created_at"),
        }
        for item in payload.get("items", [])
        if item.get("html_url")
    ]
    return rows, payload.get("items", [{}])[0].get("updated_at", "")


def _producthunt() -> tuple[list[dict], str]:
    query = "query { posts(first: 20, order: VOTES) { edges { node { id name tagline website createdAt } } } }"
    data = _fetch(
        "https://api.producthunt.com/v2/api/graphql",
        method="POST",
        body={"query": query},
    )
    edges = _json(data).get("data", {}).get("posts", {}).get("edges", [])
    rows = [
        {
            "name": node["name"],
            "summary": node.get("tagline") or node["name"],
            "url": node.get("website") or f"https://www.producthunt.com/posts/{node['id']}",
            "source": "producthunt",
            "external_id": str(node["id"]),
            "published_at": node.get("createdAt"),
        }
        for edge in edges
        if (node := edge.get("node", {})).get("name")
    ]
    return rows, rows[0]["external_id"] if rows else ""


CONNECTORS = {"hackernews": _hackernews, "github": _github, "producthunt": _producthunt}


def scout(payload: ScoutRequest) -> ScoutResponse:
    selected = [payload.source] if payload.source else sorted(SOURCES)
    if any(source not in SOURCES for source in selected):
        raise HTTPException(400, "unsupported scout source")
    items: list[dict] = []
    failures: dict[str, str] = {}
    checkpoints: list[str] = []
    for source in selected:
        try:
            rows, checkpoint = CONNECTORS[source]()
            items.extend(rows)
            checkpoints.append(f"{source}:{checkpoint}")
        except (httpx.HTTPError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            failures[source] = type(exc).__name__
    status = "partial" if failures and items else "failed" if failures else "ok"
    return ScoutResponse(
        status=status,
        sources=selected,
        scheduled=False,
        fetched=len(items),
        failures=failures,
        checkpoint=";".join(checkpoints) or None,
        items=items,
    )


def ready_check() -> None:
    redis.ping()


app = create_module("M4", "M4 Source Scouts", {"/scout": scout}, ready_check=ready_check)
