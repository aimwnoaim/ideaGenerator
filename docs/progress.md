Merge order completed through PR #21: PR #10 -> PR #12 -> feat/orchestrator-partial-runs -> feat/gateway-ui-complete -> main. PR #26 carries the M8 grounding fix directly to main.
M3 Discover now retrieves niche evidence, calls M8 generation, validates candidates through M9/M11 using the saved profile, and reports empty/failure states; M8 calls local Ollama with fail-closed JSON parsing. Final local suites: Python 112 passed, 2 skipped; UI 11 passed; UI typecheck/build and targeted Ruff passed. Live cluster verification remains unavailable from the attached terminal. Scheduled ingestion handled 20 GitHub and 20 Product Hunt cards, all duplicates (0 added); manual retry fails, and card/source targets remain unmet.
M8 grounding fix is pushed on `fix/m8-evidence-grounding` at `97e5214`; issue #25 and draft PR #26 target `main`. Its GitHub Actions run succeeded. Local rerun: Python 113 passed, 2 skipped; UI 11 passed; UI typecheck/build and targeted Ruff passed. Mypy did not finish. Playwright could not launch because Chromium is absent from this Codex Windows environment. Live Minikube acceptance remains outstanding; latest user-provided ingestion evidence was 0 new cards (20 GitHub and 20 Product Hunt duplicates), and the manual retry failed.
Latest user-reported Playwright runs exposed an M9 HTTP 422 in both Validate and Discover: M7's `evidence_ids` provenance list was passed inside the scalar-only `computed_features` map. M3 now filters M7 output to scalar features in both paths and includes a regression assertion; downstream 4xx details are included in failed-run state for diagnosis. Rebuild and rerun the two Playwright flows to confirm the live fix. A submission draft pack now maps Project.pdf and Project_Guide.pdf requirements and provides report/demo/viva/contribution drafts; all uncollected runtime and human results remain explicitly pending.
P1 Compose Discover/Validate verified; P2 focused tests and live M3 kill/resume match-control verified; metrics dashboard added.
Final suites once: Linux pytest 104 passed; UI Vitest 9 passed. UI lint/build and targeted Ruff passed.
P4 started: fresh Calico Minikube, ingress, metrics-server; generated dashboard ConfigMap namespace fix verified. Workload rollout incomplete; raw output in docs/evidence/.
Remaining: P3 acceptance and P4 cluster proof; snapshot is 20 GitHub cards; GitHub/Product Hunt tokens absent, HN blocked.

## Historical Phase 1 progress (as recorded after its delivery)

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
- The configured `gh` CLI token was invalid. The feature branch was successfully pushed with Git transport; issue/PR metadata was created through the connected GitHub integration. PR #2 was subsequently merged. The conflict exercise and deliberate failing-check demos remain historical human screenshot/cleanup steps.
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

## Phase 2 and 3 progress (merged to main)

Historical implementation branch: `feat/data-rag-and-scoring`, based on the merged Phase 1 baseline. It was subsequently pushed and merged into `main` by PR #6 on 2026-12-04 at `bc2c7ef9a5bbac94ed193a920cffaba915dea886`. No Phase 1 commit was amended. Existing Phase 2/3 commits retain their original authorship; final-phase commits must use repo-local `aimwnoaim <aimtk20@gmail.com>` identity.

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
- At the time of this historical progress snapshot, GitHub access was unavailable. This work was later pushed and merged via PR #6; the current final phase has its own audit issue/PR workflow.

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

## Final phase branch status (2026-12-05)

| Area | Status | PR | What was verified | Still unverified |
|---|---|---|---|---|
| M3 Windows async recovery tests | done | #14 merged into #12; #12 merged into #10 branch | Linux Docker: 11 targeted tests and 100 full-suite tests passed, 0 skipped; all six Actions jobs passed | These changes remain in open PR #10, awaiting review |
| M3 live Compose recovery | done (Compose) | local `test/live-recovery`; no PR | Real Compose Postgres/Redis; restart recovery matched the GO control result; 10 JSONL traces and one index row; evidence under `docs/evidence/live-recovery/` | Upstream responses were recorded fixtures; minikube recovery unverified |
| M12 critic and guardrails | implemented locally | `feat/critic-guardrails`; no PR | Linux Docker: six behavior tests and one contract test passed; live Ollama control claim supported in 8.93s, contradiction and poisoned page rejected, injection counter rose 0→1 | M1 integration and broader labelled accuracy/injection study |
| M13 tracing, replay, evaluation and observability | implemented locally; runtime proof pending | `feat/agentops-complete`; no PR | Linux full suite 93 passed, 0 skipped; targeted M13 tests 14 passed; Ruff/mypy, schemas and Kustomize passed | Labelled set/baseline, live monitoring, nightly cluster Job and full-system replay |
| Approval estimate measurement | done locally | `chore/measure-approval-estimate`; no PR | Three local Ollama deep-search samples; measured 2,500.3 compute seconds and configurable estimate $0.083344; four tests passed | Validate estimate under representative workload and hardware |
| M1/UI, polish, submission and clean-cluster proof | in progress | `feat/gateway-ui-complete`; no PR | Linux gateway/critic tests 9 passed; UI typecheck, 7 component tests, production build; targeted Ruff/mypy; schema export (85), Compose config, Kustomize render | Playwright U1-U10, live cluster, full end-to-end stack, polish and submission package |

No new PRs have been opened, per the user's instruction. Existing PR #10 still awaits review; dependent M3 work remains ordered behind it.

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
- Verification after recovery edits: full Python suite passed (92 passed, 8 skipped); focused checkpoint tests passed (5 passed, 1 skipped); Ruff and mypy passed locally after a gateway type fix. Async recovery tests are skipped by this Windows runner and need Linux CI execution. No Redis or cluster runtime verification has been done. Multi-replica recovery coordination and partial reruns after changed profile/what-if inputs remain unimplemente
- For future changes, verify `git log -1 --format='%an <%ae> | %cn <%ce>'` before each push, open a reviewable PR, and merge only after the other member's approval and required checks. Do not push to `main`.

## Final phase: initial audit (2026-12-04)

- Current upstream main includes Phase 2/3 via merged PR #6 at `bc2c7ef9a5bbac94ed193a920cffaba915dea886`. The final-phase audit branch `chore/initial-audit` is based directly on that commit. Audit tracking issue: #7.
- Created `docs/audit/initial-audit.md` with environment, exact check results, code-confirmed defects, U1-U10 coverage, M1-M14 inventory, initial Guide/Project compliance tasks, and planned branch/merge order.
- Verified locally using `.venv`: Python 79 passed, 2 Windows-skipped; Ruff check and format passed; mypy passed on 34 files; UI lint, 4 component tests and production build passed; 75 schemas exported; six rubric definitions validated; Compose config parsed; Kustomize rendered.
- Not run: `docker compose up`, GHCR-pull deployment, smoke, NetworkPolicy, rollout/rollback, resource measurement, or any clean-Minikube end-to-end flow. Docker reports Linux-engine pipe permission denied; Minikube has no profile.
- Code-confirmed major gaps: M3 Discover and M8 idea generation are empty stubs; M1 five story routes return 501 and History/Compare are disabled; M12 checks ID membership only; M13 evaluation/Job/baseline are placeholders and full replay/dashboard is not verified. See audit IDs A-01 through A-13.
- Next: submit this audit PR linked to #7. Then implement orchestrator/M8, M12, M13, story APIs/UI in dependency order. Final clean-cluster audit is blocked until Docker Desktop's Linux engine and Minikube are usable.

Reproduction on this Windows checkout:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check libs services scripts tests jobs
.\.venv\Scripts\python.exe -m ruff format --check libs services scripts tests jobs
.\.venv\Scripts\python.exe -m mypy libs services
cd services/ui; npm run lint; npm test -- --run; npm run build
cd ../..
.\.venv\Scripts\python.exe scripts/export_schemas.py
.\.venv\Scripts\python.exe -m scripts.validate_rubrics
docker compose config --quiet
kubectl kustomize k8s/base
```

