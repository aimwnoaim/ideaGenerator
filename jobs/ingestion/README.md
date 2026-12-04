# M6i ingestion and snapshots

M4 scouts call the M5 fetch endpoint only. M6i receives those sanitized API results, validates extracted cards with the shared `IdeaCard` contract, deduplicates by canonical URL/name/embedding, creates card-linked chunks, embeds through local Ollama, and writes cards, chunks, and run/drop-reason rows in Postgres.

## Local run

```sh
docker compose up -d postgres redis ollama migrate tools scouts kb analyst
./scripts/pull_models.sh
docker compose exec kb python -m jobs.ingestion.run
```

The Ollama command pulls the configured small extraction/scoring model, fallback model, and embedding model. The ingestion script records a drift report in `eval/results/`. Re-running the scouts and ingestion is idempotent by canonical source URL; duplicates are counted in the run record.

Hacker News and unauthenticated GitHub search work without credentials but have strict upstream limits. For three-source collection, provide an official Product Hunt API token to M5 as `PRODUCT_HUNT_TOKEN`; never use page scraping. The `scout-producthunt` CronJob reports failure if the official API is unavailable.

## Snapshot export/import

```sh
docker compose exec kb python scripts/export_snapshot.py --output /snapshots/cards.jsonl
docker compose exec kb python scripts/import_snapshot.py /snapshots/cards.jsonl --kb-url http://localhost:8000
```

Snapshots contain public card fields and source URLs only. Do not put keys, private data, or model weights in the snapshot. Keep large snapshots in Git LFS or attach them to a release; publish the exact `docker compose exec ... import_snapshot.py` command with the asset URL so a fresh cluster can reproduce the import without querying sites. The repository intentionally has no fabricated 1,500-card snapshot.

## Kubernetes job

The `ingestion` CronJob runs hourly after the three source scouts, calls `/refresh` on M7, and writes a JSON drift report to the `eval-results` PVC. For a manual run:

```sh
kubectl create job --from=cronjob/ingestion ingestion-manual -n idea-validator
kubectl logs -f job/ingestion-manual -n idea-validator
```

Configure `GITHUB_TOKEN` and `PRODUCT_HUNT_TOKEN` in the `app-secrets` Secret. See `docs/progress.md` for the remaining live-data acceptance work.
