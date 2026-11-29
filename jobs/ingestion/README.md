# M6 ingestion job

Phase 1 seeds a small synthetic public-card snapshot with `python scripts/seed_dev.py`. Later ingestion adapters must call official source APIs through M5, retain source URLs and timestamps, deduplicate by URL, store a run record, chunk content, embed via Ollama, and retry idempotently. The suspended CronJob in `k8s/base/cronjobs.yaml` is a deployment placeholder, not an ingestion implementation.
