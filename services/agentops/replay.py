"""Minimal replay CLI: display recorded tool/model outputs without live calls."""

import json
import sys
from pathlib import Path


def replay(run_id: str, trace_dir: Path | None = None) -> int:
    directory = trace_dir or Path("traces")
    path = directory / f"{run_id}.jsonl"
    if not path.exists():
        print(f"Trace not found: {path}", file=sys.stderr)
        return 1
    for line in path.read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        print(
            json.dumps(
                {
                    "step_id": record["step_id"],
                    "agent": record["agent"],
                    "kind": record["kind"],
                    "recorded_output": record["output"],
                }
            )
        )
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m services.agentops.replay RUN_ID")
    raise SystemExit(replay(sys.argv[1]))
