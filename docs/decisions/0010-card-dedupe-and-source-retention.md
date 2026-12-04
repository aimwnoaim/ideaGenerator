# Deduplicate products while retaining independent source evidence

Status: Accepted; numeric similarity thresholds require calibration against the real snapshot.

Context: M11 needs independent source URLs and platforms. Dropping every similar product loses evidence; retaining duplicate product cards inflates competitor counts.

Options: (1) drop URL, name, and embedding matches, (2) keep every source as a separate card, (3) keep one product card and attach each distinct source URL and source-specific chunk to it.

Decision: Use option 3. An exact canonical URL is idempotently dropped. A similar name or embedding attaches a new `card_sources` record and new card-linked chunk to the existing card; ingestion counts the card as deduplicated and records the reason. Every new chunk keeps the target card ID in its evidence ID.

Why: This preserves source independence without multiplying product cards. The implementation uses a 0.94 name similarity ratio and 0.06 cosine-distance threshold as initial values. No real corpus is available to measure their precision or recall yet, so those numbers are not presented as calibrated results.

Verification: Unit coverage currently checks canonical URL normalization and chunk IDs. Postgres idempotency, false-merge rates, and source counts must be measured after importing a real multi-source snapshot.

AI use: Codex drafted this policy and implementation; human review of source merges is still required during data QA.
