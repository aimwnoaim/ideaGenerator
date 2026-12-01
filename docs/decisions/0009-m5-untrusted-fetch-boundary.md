# M5 is the only public network boundary

Status: Accepted for the Phase 2 implementation; verify enforcement on Minikube before promotion.

Context: Scouts, ingestion, scoring, and the other pods must not reach public hosts directly. Public source text can contain model-directed instructions.

Options: (1) let every source adapter fetch directly, (2) route all fetches through M5, (3) allow a proxy plus service-specific exceptions.

Decision: Only M5 performs outbound HTTP. M5 requires HTTPS and an explicit host allow-list; it applies robots rules, Redis per-domain limits, caching, bounded response reads, retries, and a sanitizer. Returned text is labelled `untrusted` and reports sanitizer findings. Product Hunt mutations are rejected.

Why: The spec requires one auditable egress point. The recorded M5 suite has 8 passing tests for allow-listing, rate limits, robots decisions, cache hits, poisoned text and read-only Product Hunt requests. NetworkPolicy enforcement still needs the named CNI acceptance run.

Cost and limits: Rate, size, timeout and cache TTL are configuration-driven starting values; no upstream throughput measurement or Minikube egress measurement is available yet. Large `robots.txt` responses fail closed.

AI use: Codex drafted the implementation and tests; the student must verify source API limits, credentials, and cluster policy behavior before using collected data.
