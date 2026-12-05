# Derive AgenticOps dashboard metrics from persisted traces

Status: Accepted.

Context: The submission dashboard must expose per-verdict cost, agent latency, cache hit rate, model fallbacks, approvals, and blocked injections. The app already persists agent and tool activity as JSONL under a run ID, while M12 owns the blocked-injection counter.

Options: (1) add a metrics backend and new persistent state, (2) derive M13 aggregates from the existing trace files and scrape M12 directly, or (3) show only process metrics that do not describe project behavior.

Decision: M13 computes its behavioral aggregates from the existing trace volume at scrape time. Prometheus scrapes M13, M12, and the Gateway, and Grafana provisions the committed dashboard. Blocked injections remain sourced from M12's counter. Agent p50/p95 use nearest-rank quantiles over persisted observations; verdict distribution drift compares completed M11 decisions in the windows bounded by the latest two ingestion reports.

Measured impact: Linux repository suite passed 93 tests with one warning. Two new M13 tests cover cost/latency/cache/fallback aggregation and a 50 percentage-point GO/NO_GO distribution shift. `kubectl kustomize k8s/base` rendered successfully. No live Prometheus, Grafana, or cluster scrape was available, so runtime dashboard behavior remains unverified.

AI use: Codex drafted the metrics endpoint, test fixtures, dashboard and manifests. The operational comparison window and metric definitions are explicit in code and should be checked against real traces after deployment.
