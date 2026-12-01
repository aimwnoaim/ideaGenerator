"""Human review CLI: opens a review JSONL and validates checked labels on save."""

import argparse
import json
from pathlib import Path

from pydantic import BaseModel, Field


class Label(BaseModel):
    score: int = Field(ge=0, le=5)
    confidence: float = Field(ge=0, le=1)
    reason: str = Field(min_length=1)


parser = argparse.ArgumentParser()
parser.add_argument("input", type=Path)
parser.add_argument("--reviewer", required=True)
parser.add_argument("--minimum-checked", type=int, default=60)
args = parser.parse_args()
rows = [
    json.loads(line) for line in args.input.read_text(encoding="utf-8").splitlines() if line.strip()
]
checked = sum(bool(row.get("checked")) for row in rows)
if checked < args.minimum_checked:
    raise SystemExit(
        f"only {checked} rows are checked; review at least {args.minimum_checked} rows, then set checked=true, reviewer, and correct label"
    )
for row in rows:
    if row.get("checked"):
        Label.model_validate(row["label"])
        row["reviewer"] = row.get("reviewer") or args.reviewer
if len({row["idea_id"] for row in rows if row["checked"]}) < 1:
    raise SystemExit("checked rows must retain idea ids for leakage checks")
args.input.write_text(
    "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8"
)
print(f"validated {checked} checked rows; do not include unchecked rows in evaluation")
