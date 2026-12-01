"""Run the M3 pipeline on a human-labelled set and produce a confusion matrix."""

import argparse
import json
import os
from pathlib import Path

import httpx
from redis import Redis

ROOT = Path(__file__).resolve().parents[2]
LABELS = {
    "GO": "GO",
    "NO-GO": "NO-GO",
    "PIVOT": "PIVOT",
    "INSUFFICIENT_EVIDENCE": "INSUFFICIENT_EVIDENCE",
}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--labels", type=Path, default=ROOT / "eval/labelled/candidates.jsonl")
    p.add_argument("--out", type=Path, default=ROOT / "eval/results/labelled_confusion.json")
    p.add_argument("--before", action="store_true")
    a = p.parse_args()
    rows = [json.loads(x) for x in a.labels.read_text().splitlines() if x.strip()]
    rows = [r for r in rows if r.get("human_verdict") in LABELS]
    if len(rows) < 40:
        raise SystemExit(f"need >=40 human-labelled cases; got {len(rows)}")
    url = os.getenv("M3_URL", "http://localhost:8300") + "/orchestrate/validate"
    callback_template = os.getenv(
        "M1_EVENT_CALLBACK_TEMPLATE", "http://gateway:8000/internal/runs/{run_id}/events"
    )
    matrix = {actual: {pred: 0 for pred in LABELS} for actual in LABELS}
    details = []
    with httpx.Client(timeout=600) as client:
        for idx, row in enumerate(rows):
            profile = row["profile"]
            body = {
                "run_id": f"run_eval_{idx:04d}",
                "idea_id": row["idea_id"],
                "idea": row["idea"],
                "profile": {
                    "user_id": profile["profile_id"],
                    "skills": profile["skills"],
                    "hours_per_week": profile["hours_per_week"],
                    "weeks_available": profile["weeks_available"],
                    "team_size": profile["team_size"],
                    "compute": "laptop",
                    "goal": profile["goal"],
                    "interests": [],
                    "profile_version": 1,
                },
                "event_callback": callback_template.format(run_id=f"run_eval_{idx:04d}"),
            }
            redis = Redis.from_url(
                os.getenv("REDIS_URL", "redis://localhost:6379/0"), decode_responses=True
            )
            redis.set(f"run:{body['run_id']}:owner", "labelled-evaluation", ex=86400)
            response = client.post(url, json=body)
            response.raise_for_status()
            run = response.json()
            if not run.get("result"):
                raise SystemExit(f"pipeline failed for {row['idea_id']}: {run.get('error')}")
            pred = run["result"]["verdict"]
            actual = row["human_verdict"]
            matrix[actual][pred] += 1
            details.append(
                {
                    "idea_id": row["idea_id"],
                    "human": actual,
                    "model": pred,
                    "profile_id": profile["profile_id"],
                    "request": {
                        "idea_id": row["idea_id"],
                        "version": 1,
                        "run_id": body["run_id"],
                        "profile": body["profile"],
                        "scores": run["result"]["scores"],
                        "evidence": run["result"]["evidence"],
                        "estimated_hours": run["result"]["estimated_hours"],
                        "risk_blocker": run["result"]["risk_blocker"],
                        "duplicate_product": run["result"]["duplicate_product"],
                        "rubric_version": run["result"]["versions"]["rubrics"],
                    },
                }
            )
    go_bad = [x for x in details if x["human"] == "NO-GO" and x["model"] == "GO"]
    output = {
        "stage": "before" if a.before else "after",
        "count": len(details),
        "confusion_matrix": matrix,
        "go_where_humans_said_no_go": go_bad,
        "cases": details,
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(a.out)


if __name__ == "__main__":
    main()
