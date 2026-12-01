# Phase 1 progress

## Done in this feature branch

- Read both authoritative PDFs in full (6 pages and 8 pages). The copies used are in the user's Downloads folder; they were not committed to the repository.
- Added the Guide 4.1 layout, development config templates, issue/PR templates and project docs.
- Added shared Pydantic models plus JSON Schema export and contract samples.
- Added M2 authentication/profile repositories, profile versioning, Postgres migration, Redis versioned retrieval cache and counters.
- Added M1 API routes, M3 validate workflow, M4-M13 service skeletons, M13 JSONL trace persistence and M11 deterministic rules.
- Added M1 React/TypeScript UI source and component tests.
- Added Dockerfiles, local Compose, CI, GHCR publishing, Jenkins, Kubernetes templates and scripts.

## Verified

- `python scripts/export_schemas.py` — exported 52 Pydantic JSON Schemas; rerun left the generated `schemas/` unchanged.
- `python -m ruff check libs services scripts tests` — passed.
- `python -m ruff format --check libs services scripts tests` — passed.
- `python -m mypy libs services` — passed with no issues in 32 source files.
- `python -m pytest -q` — 33 passed, 1 skipped. The HTTPX async retry test is skipped on Windows because its MockTransport stalls under this host's asyncio runtime; it remains enabled on Linux CI.
- `cd services/ui && npm run lint` — passed.
- `cd services/ui && npm test` — 3 component tests passed.
- `cd services/ui && npm run build` — passed (Vite production bundle).
- `docker compose config --quiet` — passed; this validates Compose syntax only, not container startup.
- `kubectl kustomize k8s/base` — passed.
- `git diff --check` — passed.
- GitHub Actions run 8 on PR #2 (`54648bec31783f6ed7ab1929981f3f3a5666b0e9`) passed all six jobs: Python checks and module exercises, UI checks, verdict-engine, retrieval-quality, Kubernetes manifest validation, and build plus CRITICAL scan for every image. Earlier runs found scanner configuration and image vulnerabilities; the resulting fixes were verified by this full green run.
- `npm audit` could not reach registry.npmjs.org in this session; the initial install reported 6 advisories (2 critical, 1 high, 3 moderate). Recheck with network before merge.

## Known gaps / external acceptance

- Docker Desktop's Linux engine is unavailable in this session. Compose builds and browser flow, Minikube, NetworkPolicy, rollout/rollback and Jenkins cannot be verified locally yet. All image builds and CRITICAL scans passed in GitHub Actions run 8.
- The configured `gh` CLI token was invalid. The feature branch was successfully pushed with Git transport, and issue/PR metadata was created through the connected GitHub integration. PR #2 is open; conflict exercise PR #3 and deliberate failing-check PR #4 are also open for the specified human review/screenshots.
- `minikube status` reports no `minikube` profile. No CNI, ingress or resources are provisioned.
- Scorers default to recorded deterministic responses so offline tests run without model calls. Set `SCORER_MODE=ollama` after pulling configured open models to exercise Ollama. The fine-tuning dataset/training and full retrieval index remain later-phase work.
- User screenshots, second-member review/signatures, and GPU training are not performed by this branch.

## Reproduction

```sh
cp .env.example .env
docker compose up --build
```

For local checks run `python -m pytest -q`, `python -m ruff check libs services scripts tests`, `python -m ruff format --check libs services scripts tests`, `python -m mypy libs services`, and `cd services/ui && npm ci && npm run lint && npm test && npm run build`.

## HUMAN STEPS

- Enable protected `main` using the exact settings in `docs/github-settings.md` (PR-only, required checks, one review, no direct pushes).
- Ensure GHCR package visibility and configure `imagePullSecret` for the cluster.
- Configure Jenkins GHCR and kubeconfig credentials and create the polling job using `jenkins/README.md`.
- Resolve and screenshot the conflict exercise described in `docs/screenshots-checklist.md` after both branches are pushed.
- Run the real Compose and Minikube acceptance flow, NetworkPolicy test, rollout/rollback demo, and Jenkins green/failing builds when Docker and minikube are available.
- Capture the screenshots listed in `docs/screenshots-checklist.md`; have the other project member review the PR.
- Run GPU training on Colab/Kaggle only when M10 fine-tuning begins.

# Phase 2 and 3 progress (combined local branch)

Branch: `feat/data-rag-and-scoring`, based on the user's merged Phase 1 baseline `feat/phase-1-foundation`. The local `main` ref is stale and GitHub DNS/network access is unavailable, so remote merge state and PR creation could not be verified. No Phase 1 commits were amended. Phase work is authored as `momnakhan24 <i243119@isb.nu.edu.pk>`.

## Implemented locally

- M5 HTTPS allow-list, per-domain Redis rate limits, robots rules, User-Agent, bounded streaming/timeouts, retries, response cache, GitHub/Product Hunt optional Secret tokens, read-only Product Hunt requests, and HTML/Unicode/model-instruction sanitization with `untrusted` marker and findings.
- M4 Hacker News, GitHub REST and Product Hunt API scouts with M5-only access, per-source checkpoints, partial failure handling, and source CronJobs.
- M6i schema-validated card extraction with local Ollama and deterministic fallback, URL/name/embedding dedupe that retains independent source URLs and chunks, chunk IDs, embeddings, ingestion run reasons, and stale flags.
- M6 Postgres vector + FTS candidate retrieval, RRF, filters, evidence IDs/URLs, source/platform counts, card lookup, coverage/freshness, Redis versioned cache, and snapshot export/import scripts.
- M7 deterministic cosine clustering with member-hash IDs, optional local schema-validated naming, monthly statistics, trend slope/classification, complaint evidence gaps, feature computation, and niche endpoints.
- Drift report generation after ingestion and an M13 `/drift/latest` endpoint. Added the shared PVC, K8s ingestion CronJob, Jenkins NetworkPolicy check, and module wiring.
- M11 deterministic engine v2: independent URL/platform evidence gates, ordered feasibility/risk/duplicate gates, confidence and floor thresholds, evidence-backed capped challenge adjustments, all 14 sensitivity runs, explanatory gate reasons, weakest-score what-if search, and version-incrementing structured what-if requests.
- Added focused tests, shared schema exports, migrations, decision records 0009-0012, and AI usage notes.

## Verified on this workstation

- `python scripts/export_schemas.py` — 69 schemas exported after adding the new contracts.
- `python -m ruff check libs services scripts tests` — passed.
- `python -m ruff format --check libs services scripts tests` — passed.
- `python -m mypy libs services` — passed on 34 source files.
- `python -m pytest -q` — 67 passed, 1 skipped. The pre-existing asynchronous MockTransport test remains skipped on this Windows host.
- `docker compose config --quiet`, `kubectl kustomize k8s/base`, and `git diff --check` — passed.

## Known gaps / acceptance not yet met

- No real data has been fetched or indexed in this session. The >=1,500-card, >=3-source requirement, real idempotency run, hand-checked 20-query retrieval evaluation, measured retrieval comparison, and source/API compliance review remain outstanding.
- M6 currently does vector/FTS RRF but has no cross-encoder reranker. The retrieval CI check still verifies the placeholder baseline rather than a measured quality score.
- No local Docker engine, Minikube/CNI, Ollama model store, API tokens, or live Postgres deployment was available, so service/container integration, migrations against Postgres, measured resource requests, and internet egress tests have not run.
- M9/M10 scoring and validation pipelines, rubric completion, fine-tuning dataset/training, human-labelled verdict set, full `/validate` UI, and acceptance screens are not completed yet. The project spec requires human labels, GPU training, API tokens and a second-member review.
- The branch has 3 commits through the Part A work plus an uncommitted M11 change set and is not pushed or opened as a PR because GitHub access is unavailable.

## Reproduction after required local services are available

```sh
docker compose up -d postgres redis ollama migrate tools scouts kb analyst
./scripts/pull_models.sh
docker compose exec kb python -m jobs.ingestion.run
docker compose exec kb python scripts/export_snapshot.py --output /snapshots/cards.jsonl
python -m ruff check libs services scripts tests
python -m mypy libs services
python -m pytest -q
docker compose config --quiet
kubectl kustomize k8s/base
```

Do not mark Phase 2/3 complete until the measured/live-data checks above are completed and the human-only steps in the project prompt are recorded.
