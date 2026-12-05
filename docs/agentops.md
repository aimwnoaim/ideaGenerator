# AgenticOps operations

## Metrics and dashboard

Prometheus scrapes `/metrics` from M13 AgentOps, M12 Critic, and M1 Gateway every 15 seconds. Grafana provisions the dashboard in `k8s/base/dashboards/idea-validator.json`. The M13 metrics are computed from its persisted JSONL traces when scraped:

- `idea_cost_per_verdict_usd`: mean traced cost summed per run with a terminal M11 decision.
- `idea_agent_latency_ms{agent,quantile}`: nearest-rank p50 and p95 of observed trace latencies, in milliseconds.
- `idea_cache_hit_ratio`: cache hits divided by traces classified as KB/search lookups.
- `idea_model_fallbacks_total` and `idea_approvals_total`: matching trace event counts.
- `critic_blocked_injections_total`: M12's in-memory counter, exposed directly by M12.

These are trace-derived operational aggregates, not durable historical counters. Prometheus persists its own scrape history on its pod volume, which is currently ephemeral. Access the UI locally with:

```sh
kubectl -n idea-validator port-forward svc/grafana 3000:3000
```

Open `http://127.0.0.1:3000/d/idea-validator-agentops`. The dashboard is configured for anonymous Viewer access and the Service is ClusterIP only; use it on a trusted local cluster.

## Verdict distribution drift

`GET /drift/latest` reads the newest ingestion drift report. When at least two ingestion report timestamps and completed verdict traces exist on both sides of the newest ingestion timestamp, it includes the before/after verdict counts and percentage-point changes. The before window starts at the preceding ingestion timestamp; the after window starts at the newest ingestion timestamp. If either window has no decisions, the report leaves these distribution fields empty rather than inventing a shift.

## Labelled evaluation

`python -m jobs.evaluation.run` requires `eval/labelled/verdicts.jsonl` and a reviewed `eval/baselines/verdict-baseline.json`. Since neither human-reviewed artifact is currently present, the command exits nonzero. Once labels are reviewed, create a baseline explicitly with `--accept-new-baseline`, review its confusion matrix, then commit the reviewed dataset and baseline together. The scheduled Kubernetes Job uses the exact same runner and intentionally fails until those files are provided.
