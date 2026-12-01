"""Prepare an unlabelled human verdict template from public card snapshots."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--snapshot", type=Path, required=True)
    p.add_argument("--out", type=Path, default=ROOT / "eval/labelled/candidates.jsonl")
    p.add_argument("--count", type=int, default=40)
    a = p.parse_args()
    cards = [
        json.loads(x) for x in a.snapshot.read_text(encoding="utf-8").splitlines() if x.strip()
    ]
    cards = list({c["id"]: c for c in cards}.values())[: a.count]
    if len(cards) < 40:
        raise SystemExit(f"need at least 40 distinct public ideas; got {len(cards)}")
    rows = []
    for i, c in enumerate(cards):
        profiles = [
            {
                "profile_id": f"profile_{i}_team",
                "hours_per_week": 20,
                "weeks_available": 10,
                "team_size": 4,
                "goal": "course_project",
                "skills": [],
            }
        ]
        if i < 10:
            profiles.append(
                {
                    "profile_id": f"profile_{i}_solo",
                    "hours_per_week": 5,
                    "weeks_available": 4,
                    "team_size": 1,
                    "goal": "course_project",
                    "skills": [],
                }
            )
        for prof in profiles:
            rows.append(
                {
                    "idea_id": c["id"],
                    "idea": f"{c['name']}: {c['summary']}",
                    "source_evidence": {"source": c["source"], "url": c["url"]},
                    "profile": prof,
                    "case_type": None,
                    "human_verdict": None,
                    "labelled_by": None,
                    "resolution_note": None,
                }
            )
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8"
    )
    (ROOT / "eval/labelled/excluded_idea_ids.txt").write_text(
        "# Every idea_id in candidates.jsonl is excluded from fine-tuning data.\n"
        + "\n".join(c["id"] for c in cards)
        + "\n",
        encoding="utf-8",
    )
    print(
        f"wrote {len(rows)} UNLABELLED cases covering {len(cards)} ideas; 10 ideas are repeated with solo and team profiles"
    )


if __name__ == "__main__":
    main()
