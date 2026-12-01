"""Import a JSONL public-card snapshot into M6 without querying the internet."""

import argparse
import json
import urllib.request
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--kb-url", default="http://localhost:8006")
    args = parser.parse_args()
    records = [
        json.loads(line) for line in args.snapshot.read_text(encoding="utf-8").splitlines() if line
    ]
    for start in range(0, len(records), 500):
        batch = records[start : start + 500]
        sources = {item["source"] for item in batch}
        if len(sources) != 1:
            for source in sorted(sources):
                group = [item for item in batch if item["source"] == source]
                _send(args.kb_url, source, group)
        else:
            _send(args.kb_url, next(iter(sources)), batch)


def _send(base_url: str, source: str, records: list[dict]) -> None:
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}/ingest",
        data=json.dumps({"source": source, "items": records}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=300) as response:
        print(response.read().decode())


if __name__ == "__main__":
    main()
