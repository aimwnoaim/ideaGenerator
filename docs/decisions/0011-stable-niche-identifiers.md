# Derive stable niche identifiers from cluster membership

Status: Accepted for deterministic reruns; cluster quality and naming quality remain to be evaluated.

Context: Niche IDs must remain stable when the same cards are reclustered after ingestion.

Options: (1) assign new sequence IDs each refresh, (2) key niches by their generated name, (3) hash the sorted member card IDs and retain the name in a separate column.

Decision: Use SHA-1 over the sorted card ID set as a stable external ID with a database unique index. Upsert the same cluster and preserve its existing name. For a new cluster, use the configured local Ollama naming model with the shared `NicheName` schema, then use deterministic term counts as a fallback.

Why: Database sequence IDs alone do not identify a cluster across refreshes, and names can change as a model changes. A unit test confirms the same member set yields the same external ID regardless of input order. No real cluster stability or topic coherence measurement is available yet.

Cost and limits: A changed member set creates a new ID; human labels should be reviewed after real ingestion. Trend classes and complaint-gap thresholds are initial code defaults and need evaluation against labelled niches.

AI use: Codex drafted the clustering/naming code and tests; all generated names are treated as untrusted model output and schema-validated.
