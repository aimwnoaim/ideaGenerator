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
- `cd services/ui && npm run lint` â€” passed.
- `cd services/ui && npm test` â€” 3 component tests passed.
- `cd services/ui && npm run build` â€” passed (Vite production bundle).
- `docker compose config --quiet` â€” passed; this validates Compose syntax only, not container startup.
- `kubectl kustomize k8s/base` â€” passed.
- `git diff --check` â€” passed.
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

Branch: `feat/data-rag-and-scoring`, based on the user's merged Phase 1 baseline `feat/phase-1-foundation`. The local `main` ref was stale; fetching `origin/main` failed because GitHub DNS/network access was unavailable. No Phase 1 commit was amended. Local Git author and committer are configured as `momnakhan24 <i243119@isb.nu.edu.pk>`. Four Phase 2 commits existed before the current Phase 3 changes; this branch is still local and has no PR.

## Implemented

- M5 HTTPS allow-list, per-domain Redis rate limits, robots rules, User-Agent, bounded streaming/timeouts, retries, response cache, optional GitHub/Product Hunt tokens, read-only Product Hunt requests, and sanitization of HTML, zero-width/unicode tricks and model-directed phrases with findings and an `untrusted` marker. Injection corpus: `eval/injection/poisoned-page.txt`.
- M4 Hacker News, GitHub REST and Product Hunt API scouts with M5-only access, Redis checkpoints, failure/empty handling and source CronJobs.
- M6i schema-validated extraction with local Ollama and deterministic fallback, URL/name/embedding dedupe, card-linked chunks, embeddings, ingestion reasons, stale flags, and snapshot export/import.
- M6 Postgres vector+FTS candidate retrieval, RRF, filters, evidence IDs/URLs, source/platform counts, card lookup, named competitor candidates, coverage/freshness and Redis versioned retrieval cache. Drift reports are generated after ingestion and exposed at M13 `/drift/latest`.
- M7 deterministic cosine clustering with member-hash IDs, validated local naming with a deterministic fallback, monthly statistics, trend slope/classification, evidence-linked complaint gaps and deterministic feature computation.
- M11 deterministic engine v2: evidence/feasibility/risk/duplicate gates, profile-hour gate, dimension floors, confidence threshold, supported capped challenge adjustments, 14 sensitivity runs, weakest-score what-if search, version-incremented what-if requests and explanations.
- Six rubric v2 files with six anchors and six worked examples each; shared Pydantic rubric contract and JSON Schema exports; versioned prompt registry. M10 validates rubric versions and output citations, retries the preferred local scorer once, falls back once to the larger local model and writes a fallback trace to M13. `base` mode identifies its scorer as not fine-tuned.
- M9 makes six parallel dimension-score calls across four validator groups, passes M7 deterministic features and a feasibility hours gap, and uses M6 named competitor candidates. M3 wires retrieved evidence through M9, M11 and the verdict response. Verdicts contain evidence links and are cached with idea, profile, rubric, engine and profile-weight versions.
- UI verdict card shows gate states/reasons, six dimension scores and evidence links, weights, confidence, sensitivity/BORDERLINE, what-would-make-GO and insufficient-evidence explanations.
- Fine-tuning scaffolding: public-snapshot JSONL builder, idea-level 80/20 split, labelled-idea exclusion file, human review CLI, PEFT/QLoRA script and notebook, adapter merge/GGUF export, base/fine-tuned/fallback comparison, unlabelled human verdict-set candidate tool, full-pipeline evaluation runner and idea-held-out tuning guard. These scripts do not create human labels or claim trained-model performance.
- K8s/Compose model-service separation, scorer PVC and manual import Job, ConfigMap switches, snapshot/drift storage, ingestion/scout schedules and M5-only external egress policy.

## Verified locally

- `python scripts/export_schemas.py` — 75 Pydantic JSON Schemas exported.
- `python -m pytest -q` — 79 passed, 2 skipped. The M9 parallel HTTP test and pre-existing async MockTransport test are skipped on this Windows host because its asyncio runtime stalls; the M9 test remains active on Linux.
- `python -m ruff check libs services scripts tests jobs` — passed.
- `python -m ruff format --check libs services scripts tests jobs` — passed.
- `python -m mypy libs services` — passed on 34 source files.
- `python -m compileall -q jobs/finetune` — passed.
- `npm run lint` and `npm run build` in `services/ui` — passed.
- `npm test -- --run` in `services/ui` — 4 component tests passed, including the verdict card with insufficient-evidence reasons and evidence links.
- `docker compose config --quiet`, `kubectl kustomize k8s/base`, and `git diff --check` — passed.
- No Docker/Minikube cluster test, remote Git push, PR check, live model inference or model import was run.

## Acceptance gaps and limits

- The cluster still needs >=1,500 real cards from >=3 sources and an idempotent second ingestion. No live data was fetched or indexed in this session.
- M6 has vector+FTS RRF but no cross-encoder reranker. Retrieval expected IDs are not hand-verified, and the committed CI score is not a measured baseline.
- The injection, source-failure, empty-source, M11 gates and score/citation behaviors have local tests, but M5 internet-only access, API terms, M4/M5 live calls, M7 outputs on real clusters and M9-to-M11 live end-to-end runs are unverified.
- M9's initial risk and competitor choice heuristics need calibration against real evidence; retrieved competitor candidates are not yet human-confirmed same-user competitors.
- Fine-tuning draft JSONL, 60 checked labels, training loss, merged GGUF, model comparison metrics, and 40+ human verdict labels have not been generated. `eval/results/finetune_comparison.*` and before/after confusion matrices intentionally remain absent rather than fabricated.
- Docker Desktop and Minikube/CNI are unavailable; pod health, `kubectl top` measurements, NetworkPolicy enforcement, Jenkins smoke tests, scorer import, API tokens and screenshots remain unverified.
- GitHub access was unavailable, so this work is not pushed, no issues/PRs have been opened, and no required review or merge has occurred.

## Reproduction

```powershell
python scripts/export_schemas.py
python -m scripts.validate_rubrics
python -m pytest -q
python -m ruff check libs services scripts tests jobs
python -m ruff format --check libs services scripts tests jobs
python -m mypy libs services
cd services/ui; npm run lint; npm test; npm run build
cd ../..
docker compose config --quiet
kubectl kustomize k8s/base
```

For live collection after required services/tokens exist, follow `README.md`'s Compose setup, `scripts/pull_models.sh`, `docker compose exec kb python -m jobs.ingestion.run`, then export and verify the snapshot.

## HUMAN STEPS

- Set source credentials as Kubernetes Secrets (never commit tokens):
  ```powershell
  $dbUrl = "postgresql+psycopg://idea:$($env:POSTGRES_PASSWORD)@postgres:5432/idea_generator"
  kubectl -n idea-validator create secret generic app-secrets --from-literal="POSTGRES_PASSWORD=$env:POSTGRES_PASSWORD" --from-literal="DATABASE_URL=$dbUrl" --from-literal="JWT_SECRET=$env:JWT_SECRET" --from-literal="GITHUB_TOKEN=$env:GITHUB_TOKEN" --from-literal="PRODUCT_HUNT_TOKEN=$env:PRODUCT_HUNT_TOKEN" --from-literal="REDDIT_TOKEN=$env:REDDIT_TOKEN" --dry-run=client -o yaml | kubectl apply -f -
  ```
- Install Cilium/Calico with NetworkPolicy enforcement, deploy Minikube, run `scripts/netpol_test.sh`, the Jenkins smoke test and `kubectl top pods -n idea-validator`; record actual numbers.
- Ingest at least 1,500 real cards from three sources, rerun ingestion and record zero duplicates. Human-check >=20 retrieval expected IDs, run `pytest eval/retrieval`, and record measured comparison/results.
- Export a snapshot and prepare scorer drafts: `python jobs/finetune/prepare_labelled_set.py --snapshot eval/snapshots/cards.jsonl`; then `python jobs/finetune/build_dataset.py --snapshot eval/snapshots/cards.jsonl`. Hand-check retrieval queries, correct and mark >=60 draft rows with `checked=true` and `reviewer`, then validate using `python jobs/finetune/review_dataset.py eval/finetune/drafts.jsonl --reviewer <reviewer-name>`.
- Run GPU training on Colab/Kaggle with `jobs/finetune/train.ipynb` or `python jobs/finetune/train.py --data eval/finetune/drafts.jsonl`; review validation loss and publish `artifacts/gguf/scorer-q4_k_m.gguf` as a versioned release asset. Keep weights out of Git.
- NetworkPolicy blocks model pods from the public internet. Download approved open GGUF weights outside the cluster, then copy them to the shared model-assets PVC and import them with the Ollama Jobs:
  ```powershell
  kubectl -n idea-validator cp <qwen-3b.gguf> pod/scorer-model-0:/assets/scorer-q4_k_m.gguf
  kubectl -n idea-validator cp jobs/finetune/Modelfile.template pod/scorer-model-0:/assets/scorer.Modelfile
  kubectl apply -f k8s/jobs/scorer-model-import.yaml
  kubectl -n idea-validator logs job/scorer-model-import
  kubectl -n idea-validator cp <qwen-7b.gguf> pod/ollama-0:/assets/fallback-qwen2.5-7b.gguf
  kubectl -n idea-validator cp jobs/finetune/Modelfile.fallback.template pod/ollama-0:/assets/fallback.Modelfile
  kubectl apply -f k8s/jobs/ollama-fallback-import.yaml
  kubectl -n idea-validator cp <nomic-embedding.gguf> pod/ollama-0:/assets/nomic-embed-text.gguf
  kubectl -n idea-validator cp jobs/finetune/Modelfile.embedding.template pod/ollama-0:/assets/embeddings.Modelfile
  kubectl apply -f k8s/jobs/ollama-embedding-import.yaml
  ```
  After GPU training, delete and recreate the scorer import Job with `OLLAMA_SMALL_MODEL=scorer-ft`, and copy the trained GGUF to `/assets/scorer-q4_k_m.gguf`; then set `SCORER_MODE=finetuned` and `OLLAMA_SMALL_MODEL=scorer-ft` in `app-config`, and restart the scorer.
  ```powershell
  kubectl -n idea-validator rollout restart deployment/scorer
  ```
- Run `python jobs/finetune/compare.py --review eval/finetune/drafts.jsonl --base qwen2.5:3b --fine scorer-ft --fallback qwen2.5:7b` after setting `GPU_USD_PER_HOUR` to the actual compute rate. Review the generated table and candidate misses.
- Prepare >=40 human-labelled verdict cases with 10+ ideas repeated under different profiles: `python jobs/finetune/prepare_labelled_set.py --snapshot eval/snapshots/cards.jsonl`; humans fill `human_verdict`, `case_type`, `labelled_by` and resolution notes.
- Port-forward `svc/orchestrator` to `localhost:8300` and Redis to `localhost:6379`, set `M3_URL=http://localhost:8300` and `REDIS_URL=redis://localhost:6379/0`, run `python jobs/finetune/evaluate_labelled.py --before --out eval/results/before_confusion.json`, then `python jobs/finetune/tune_verdict.py --evaluation eval/results/before_confusion.json --apply`, update the `decision-config` ConfigMap from `config/decision.json`, update `PROFILE_WEIGHTS_VERSION` in `app-config` to match the new config version, restart the verdict and gateway deployments and rerun evaluation to `eval/results/after_confusion.json`. Inspect the held-out guard and GO-on-human-NO-GO cases.
- Capture retrieval comparison, drift report, scorer comparison, verdict and insufficient-evidence screenshots using `docs/screenshots-checklist.md`. A second project member must review/approve the PR.
- Push only after connectivity returns; verify `git log -1 --format='%an <%ae> | %cn <%ce>'`, open reviewable PR(s), and merge only after the other member's approval and required checks. Do not push to `main`.

### M8 branch: `feat/idea-generator-agents` (issue #9)

- Added distinct M8 Ideator, Gap Analyst and Skeptic response contracts and versioned prompts in `prompts/ideation/v1.yaml`.
- M8 now requires gap and evidence payloads, validates every generated citation against supplied IDs, excludes `user_id` from model context, calls the M12 critic for Skeptic objections, drops supported defeated claims, rejects same-customer exact feature clones and ideas above profile hours, and runs at most three bounded rounds.
- Ollama calls use a small open model, retry once, then try the larger open Ollama fallback. Schema-invalid JSON also triggers retry/fallback. Model calls, M12 calls, and round decisions write M13 trace records when a run id is supplied.
- New schemas exported: 84 total. M8 tests use recorded responses for profile differentiation, supported objection removal, renamed clone rejection, hours rejection, fabricated citation rejection, network retry/fallback and invalid-JSON retry/fallback.
- Checks on this branch: 87 Python tests passed and 2 Windows-only async tests skipped; Ruff check/format passed; mypy passed on 34 files; UI check is unchanged from the audit branch; 9 M8/contract tests passed; 84 schemas exported with no generation drift after commit; Compose config and Kustomize render passed. PR Actions run `47357352784` passed all six jobs.
- GitHub Actions run `47357352784` completed successfully: all six jobs (retrieval quality, Python, Verdict engine, manifest validation, UI, container build/scan) passed.
- Remaining M8 limit: behavior is covered with deterministic recorded responses, but no Ollama model is installed here to measure idea quality or duplicate-detection accuracy on real KB data.

### M3 branch: `feat/orchestrator-state-machines` (issue #11; depends on PR #10)

- Began M3 with a strict workflow state enum and transition graph for intake, evidence, Discover ideation/debate, scoring, verdict, challenge, user waits, budget stop, completion and failure.
- Added a serializable per-flow ledger and cumulative enforcement for steps, retrieved pages, tokens and USD spend. Validate checkpoints are written to Redis after transitions and budget updates; the unrelated hard-coded Hacker News sample fetch is removed.
- Replaced M3 Discover's stub with niche ranking, evidence-grounded M7 gaps and M6 retrieval, M8 generation/debate, and M9-M11 verdict evaluation. The gateway schedules Discover asynchronously and returns idea/verdict cards from `GET /runs/{id}`.
- Added `DiscoveredIdea` contracts and exported schema; added a recorded-response Discover integration test. Local Windows asyncio setup hangs while creating its event-loop socketpair, so the async test is skipped locally and must be verified by Linux PR CI.
- Validate now searches M6 first and asks M4 only when fewer than 3 evidence items are available. Before search, it publishes the configurable local-compute estimate, waits for approve/decline/timeout via `/approve`, then scouts and ingests within the page budget. Decline/timeout prevent any scout call.
- The default estimate is `$0.12`, with a `$0.10` approval threshold in `config/budgets.json`. This is a configurable starting estimate, not a measured hardware cost; recalibrate it on the target deployment hardware.
- Added tests for approval consumption, timeout, decline-before-scout and approved scout ingestion. All five M3 async integration tests are skipped on this Windows runner because asyncio event-loop setup hangs; Linux CI must exercise them.
- Added Redis checkpoint recovery for validation stages, approval decisions, scout results, ingestion, features, scorer plans, and verdicts. Gateway startup schedules persisted running requests again, and M3 returns persisted terminal results without recomputing completed stages. Added a recorded-response recovery test.
- PR #12 remains a draft targeting `feat/idea-generator-agents` and depends on PR #10. CI run `47363128870` on `c4c49fe` passed all six jobs; the latest pushed commit's Actions run `47366027615` was still in progress at last check. Recovery changes are uncommitted and must be run through CI after push.
- Verification after recovery edits: full Python suite passed (92 passed, 8 skipped); focused checkpoint tests passed (5 passed, 1 skipped); Ruff and mypy passed locally after a gateway type fix. Async recovery tests are skipped by this Windows runner and need Linux CI execution. No Redis or cluster runtime verification has been done. Multi-replica recovery coordination and partial reruns after changed profile/what-if inputs remain unimplemented.


| M3 partial reruns and sensitivity gate | implemented locally | `feat/orchestrator-partial-runs`; based on existing `origin/feat/idea-generator-agents` stack; no PR | Linux orchestrator, recovery, approval and Discover tests: 15 passed, 0 skipped; Ruff/mypy and 86 schema export passed | Gateway wiring for rerun, live Redis/Postgres integration, end-to-end no-op question flow and cluster recovery |


## Required merge order for dependent work

The current M3 work is at the three-branch dependency limit: PR #10 (M8/base stack) → PR #12 (M3 state machines, already present in the stack branch) → `feat/orchestrator-partial-runs`. Keep subsequent work on independent `feat/gateway-ui-complete` or other main-based branches; do not add a fourth dependent branch. After implementation is complete, the other member must review and merge PR #10 first, then rebase/review/merge PR #12, then rebase/review/merge M3 partial reruns. The gateway/M12/M13 work remains its own main-based branch and should be reviewed/merged after its final checks; then rebase M3 partial reruns on the integrated gateway head. Finally rebase and merge `test/live-recovery` after M3. Do not self-approve or bypass required checks.
