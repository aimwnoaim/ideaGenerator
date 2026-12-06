"""M5 is the only service permitted to make outbound HTTP requests."""

import hashlib
import json
import os
import re
import time
from urllib.parse import urlparse

import httpx
from fastapi import HTTPException
from libs.schemas.models import FetchRequest, GenericResponse
from redis import Redis
from services.module_api import create_module
from services.tools.sanitizer import sanitize_page

redis = Redis.from_url(os.getenv("REDIS_URL", "redis://redis:6379/0"), decode_responses=True)
USER_AGENT = os.getenv(
    "M5_USER_AGENT", "IdeaGeneratorResearchBot/1.0 (+https://github.com/aimwnoaim/ideaGenerator)"
)
DEFAULT_ALLOWLIST = {
    "hacker-news.firebaseio.com",
    "hn.algolia.com",
    "api.github.com",
    "api.producthunt.com",
    "oauth.reddit.com",
}
TRANSIENT = {408, 425, 429, 500, 502, 503, 504}


def allowed_hosts() -> set[str]:
    configured = os.getenv("M5_ALLOWED_DOMAINS")
    return (
        {host.strip().lower() for host in configured.split(",") if host.strip()}
        if configured
        else DEFAULT_ALLOWLIST
    )


def _robots_rule_matches(pattern: str, target: str) -> bool:
    if not pattern:
        return False
    end_anchor = pattern.endswith("$")
    raw = pattern[:-1] if end_anchor else pattern
    regex = "^" + ".*".join(re.escape(part) for part in raw.split("*"))
    if end_anchor:
        regex += "$"
    return re.match(regex, target) is not None


def _robots_allows(client: httpx.Client, url: str) -> bool:
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    cache_key = f"m5:robots:{parsed.netloc}"
    cached = redis.get(cache_key)
    if cached is None:
        with client.stream("GET", robots_url, headers={"User-Agent": USER_AGENT}) as response:
            if response.status_code == 404:
                rules = ""
            elif response.is_success:
                chunks: list[bytes] = []
                length = 0
                for chunk in response.iter_bytes():
                    length += len(chunk)
                    if length > 32_768:
                        return False
                    chunks.append(chunk)
                rules = b"".join(chunks).decode(response.encoding or "utf-8", errors="replace")
            else:
                return False
        redis.setex(cache_key, 3600, rules)
    else:
        rules = cached
    active = False
    path = parsed.path or "/"
    target = f"{path}?{parsed.query}" if parsed.query else path
    matching_rules: list[tuple[int, bool]] = []
    for raw in rules.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        name, value = (part.strip() for part in line.split(":", 1))
        if name.lower() == "user-agent":
            active = value == "*" or value.lower() in USER_AGENT.lower()
        elif active and name.lower() in {"allow", "disallow"} and _robots_rule_matches(value, target):
            matching_rules.append((len(value), name.lower() == "allow"))
    return max(matching_rules, default=(0, True), key=lambda rule: (rule[0], rule[1]))[1]


def _request(url: str, method: str = "GET", body: dict | None = None) -> tuple[int, str, str]:
    max_bytes = int(os.getenv("M5_MAX_RESPONSE_BYTES", "2000000"))
    timeout = float(os.getenv("M5_TIMEOUT_SECONDS", "12"))
    headers = {"User-Agent": USER_AGENT}
    parsed = urlparse(url)
    for host, secret in (
        ("api.github.com", "GITHUB_TOKEN"),
        ("api.producthunt.com", "PRODUCT_HUNT_TOKEN"),
        ("oauth.reddit.com", "REDDIT_TOKEN"),
    ):
        if parsed.hostname == host and os.getenv(secret):
            headers["Authorization"] = f"Bearer {os.environ[secret]}"
    with httpx.Client(follow_redirects=False, timeout=timeout, headers=headers) as client:
        if not _robots_allows(client, url):
            raise HTTPException(403, "robots.txt disallows this URL")
        for attempt in range(3):
            try:
                with client.stream(
                    method, url, json=body if method == "POST" else None
                ) as response:
                    if response.status_code in TRANSIENT and attempt < 2:
                        time.sleep(0.1 * (2**attempt))
                        continue
                    if response.is_redirect:
                        raise HTTPException(502, "redirects are not followed by M5")
                    if not response.is_success:
                        raise HTTPException(502, f"upstream returned HTTP {response.status_code}")
                    chunks = []
                    length = 0
                    for chunk in response.iter_bytes():
                        length += len(chunk)
                        if length > max_bytes:
                            raise HTTPException(
                                413, "upstream response exceeds configured size limit"
                            )
                        chunks.append(chunk)
                    response_text = b"".join(chunks).decode(
                        response.encoding or "utf-8", errors="replace"
                    )
                    return (
                        response.status_code,
                        response_text,
                        response.headers.get("content-type", ""),
                    )
            except httpx.TimeoutException as exc:
                if attempt == 2:
                    raise HTTPException(504, "upstream request timed out") from exc
                time.sleep(0.1 * (2**attempt))
                continue
    raise HTTPException(502, "upstream request failed")


def fetch(payload: FetchRequest) -> GenericResponse:
    url = str(payload.url)
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or host not in allowed_hosts():
        raise HTTPException(400, "domain is not in the HTTPS M5 allow-list")
    # API hosts are deliberately constrained to their public read-only endpoints.
    if host == "api.github.com" and not parsed.path.startswith(("/repos/", "/search/", "/orgs/")):
        raise HTTPException(400, "GitHub endpoint is outside the public read-only API allow-list")
    if payload.method == "POST":
        if host != "api.producthunt.com" or parsed.path != "/v2/api/graphql" or not payload.body:
            raise HTTPException(400, "POST is limited to Product Hunt's GraphQL read API")
        if "mutation" in str(payload.body.get("query", "")).lower():
            raise HTTPException(400, "M5 refuses mutating API operations")
    try:
        key = f"m5:requests:{host}"
        count = redis.incr(key)
        if count == 1:
            redis.expire(key, 60)
    except Exception as exc:
        raise HTTPException(503, "M5 rate-limit store is unavailable") from exc
    if count > int(os.getenv("M5_REQUESTS_PER_MINUTE", "30")):
        raise HTTPException(429, "M5 per-domain rate limit exceeded")

    request_key = json.dumps(
        {"url": url, "method": payload.method, "body": payload.body}, sort_keys=True
    )
    cache_key = "m5:response:" + hashlib.sha256(request_key.encode()).hexdigest()
    try:
        cached = redis.get(cache_key)
        if cached:
            result = json.loads(cached)
            result["cache_hit"] = True
            return GenericResponse(status="ok", data=result)
    except Exception as exc:
        raise HTTPException(503, "M5 response cache is unavailable") from exc

    status_code, body, content_type = _request(url, payload.method, payload.body)
    clean, findings = sanitize_page(body)
    result = {
        "url": url,
        "host": host,
        "upstream_status": status_code,
        "content_type": content_type,
        "text": clean,
        "untrusted": True,
        "sanitizer_findings": findings,
        "cache_hit": False,
    }
    try:
        redis.setex(cache_key, int(os.getenv("M5_CACHE_TTL_SECONDS", "900")), json.dumps(result))
    except Exception as exc:
        raise HTTPException(503, "M5 response cache is unavailable") from exc
    return GenericResponse(status="ok", data=result)


def ready_check() -> None:
    redis.ping()


app = create_module("M5", "M5 Controlled Tool Layer", {"/fetch": fetch}, ready_check=ready_check)
