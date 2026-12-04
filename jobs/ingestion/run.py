"""Fetch each configured source through M4/M5 and submit its raw cards to M6i."""

import json
import os
import urllib.request
from datetime import UTC, datetime
from pathlib import Path


def post(url: str, body: dict, timeout: int = 180) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read())


def main() -> None:
    scouts = os.getenv("M4_URL", "http://scouts:8000").rstrip("/")
    kb = os.getenv("M6_URL", "http://kb:8000").rstrip("/")
    analyst = os.getenv("M7_URL", "http://analyst:8000").rstrip("/")
    sources = os.getenv("INGEST_SOURCES", "hackernews,github,producthunt").split(",")
    before = post(f"{kb}/stats", {})
    failures: dict[str, str] = {}
    successful_sources = 0
    for source in sources:
        source = source.strip()
        result = post(f"{scouts}/scout", {"source": source})
        if result["status"] == "failed":
            failures[source] = str(result.get("failures", "source failed"))
            continue
        response = post(f"{kb}/ingest", {"source": source, "items": result.get("items", [])})
        print(json.dumps(response, sort_keys=True))
        successful_sources += 1
    if not successful_sources:
        raise RuntimeError(f"all sources failed: {failures}")
    clustering = post(f"{analyst}/refresh", {})
    after = post(f"{kb}/stats", {})
    niche_list = post(f"{analyst}/niches", {})
    report = {
        "created_at": datetime.now(UTC).isoformat(),
        "before": before,
        "after": after,
        "card_count_change": after["cards"] - before["cards"],
        "clustering": clustering,
        "niche_coverage": niche_list.get("niches", []),
        "source_failures": failures,
    }
    result_dir = Path(os.getenv("EVAL_RESULTS_DIR", "eval/results"))
    result_dir.mkdir(parents=True, exist_ok=True)
    filename = result_dir / f"drift_{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}.json"
    filename.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {"drift_report": str(filename), "card_count_change": report["card_count_change"]}
        )
    )


if __name__ == "__main__":
    main()
