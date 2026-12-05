# Initial final-phase audit

Date: 2026-12-04
Branch: `chore/initial-audit`
Base: `origin/main` at `bc2c7ef9a5bbac94ed193a920cffaba915dea886`
Issue: [#7](https://github.com/aimwnoaim/ideaGenerator/issues/7)

## Scope and limits

The audit checkout was clean before branch creation. The repository's previous progress record says the 6-page `Project.pdf` and 8-page `Project_Guide.pdf` were read in full. Both PDFs are tracked on `main`; they are not present in this checkout's working tree. This audit also uses the complete final-phase requirements supplied in the task. A requirement-by-requirement compliance matrix must still cite exact PDF/Guide sections and evidence paths before submission.

This machine has Docker Compose v5.5.1 and kubectl v1.36.1, but the Docker Linux engine returns `permission denied` on `npipe:////./pipe/dockerDesktopLinuxEngine`, and `minikube status` reports no `minikube` profile. Therefore no Compose container, GHCR pull, clean-cluster deployment, smoke test, NetworkPolicy enforcement test, rollout/rollback demo, resource measurement, or UI-to-cluster flow was run. Those are blocked by the runtime environment, not recorded as passing.

## Reproduction and observed results

| Check | Command | Result |
|---|---|---|
| Clean baseline | `git status --short --branch`; `git rev-parse HEAD origin/main` | Clean before branch creation; both refs were `bc2c7ef9a5bbac94ed193a920cffaba915dea886`. |
| Python tests | `\.venv\Scripts\python.exe -m pytest -q` | 79 passed, 2 skipped, 24.58 s. The two async HTTP tests are skipped on Windows by their explicit platform guard. |
| Ruff | `\.venv\Scripts\python.exe -m ruff check libs services scripts tests jobs` | Passed. |
| Formatting | `\.venv\Scripts\python.exe -m ruff format --check libs services scripts tests jobs` | Passed; 74 files already formatted. |
| Mypy | `\.venv\Scripts\python.exe -m mypy libs services` | Passed; 34 source files. |
| UI type/lint | `cd services/ui; npm run lint` | Passed. |
| UI components | `cd services/ui; npm test -- --run` | Passed; 4 files and 4 tests. |
| UI build | `cd services/ui; npm run build` | Passed; Vite production bundle generated. |
| Pydantic schema export | `\.venv\Scripts\python.exe scripts/export_schemas.py` | Passed; 75 schemas exported. |
| Rubric validation | `\.venv\Scripts\python.exe -m scripts.validate_rubrics` | Passed; six v2 rubric files, each with six anchors and six examples. |
| Compose syntax | `docker compose config --quiet` | Passed (configuration parse only). |
| Kubernetes render | `kubectl kustomize k8s/base` | Passed; rendered manifest saved outside the repository. |
| Compose/cluster runtime | `docker compose up --build`; Minikube deployment and acceptance scripts | Not run: Docker engine unavailable; no Minikube profile exists. |
| Audit marker search | `rg -n -i 'TODO|FIXME|placeholder|stub|return 501|Not Implemented' services libs scripts jobs k8s tests eval` | Confirmed shipped feature gaps listed below. Test mocks are fixtures, not shipped runtime behavior. |

An initial attempt to run checks with the system Python failed during collection because that interpreter lacks the repository dependencies. The repository `.venv` was then used, and the Python suite and static checks above completed successfully. Use `.venv\Scripts\python.exe` for local reproduction on this machine.

## Defect and requirement ledger

Severity: **Blocker** prevents a required acceptance run; **High** is a missing core behavior or user story; **Medium** is a required operational, security, quality, or submission item. Items are not complete until their fix branch/PR and evidence are recorded.

| ID | Severity | Area / unmet requirement and evidence | Reproduction or verification | Planned fix branch |
|---|---|---|---|---|
| A-01 | Blocker | Fresh-cluster acceptance is unverified: Compose runtime, GHCR SHA image pulls, all pods ready, smoke, NetworkPolicy, rollout/rollback, HPA, and `kubectl top` resource measurements. | `docker version` reports Docker Desktop pipe permission denied; `minikube status` reports no profile. | `chore/final-verification` after Docker/Minikube runtime is available |
| A-02 | High | M3 Discover is a fixed empty response: `services/orchestrator/app.py` returns `status="stub"`; gateway `/discover` also stores and returns `status="stub"`. No Discover state machine, debate rounds, defeated-idea filtering, validation/ranking, or verdict cards exists. | Inspect `services/orchestrator/app.py` `discover` and `services/gateway/app.py` `discover`. | `feat/orchestrator-state-machines` |
| A-03 | High | M8 is only a schema-wrapped empty generator: `services/ideation/app.py` returns no ideas. Missing Ideator, Gap Analyst and Skeptic prompts/agents, profile conditioning, debate, evidence-backed rejection, retry/fallback and response validation behaviors. | Inspect `services/ideation/app.py::generate`. | `feat/idea-generator-agents` |
| A-04 | High | M12 only checks whether cited evidence IDs are present; it does not verify claim support semantically, sanitize/reject malicious or off-topic inputs, defend fetched-content prompt injection, count blocked attempts, or enforce deep-search approval policy. | Inspect `services/critic/app.py::check`; run poisoned-source cases after implementation. | `feat/critic-guardrails` |
| A-05 | High | M13 has JSONL/index trace and drift read paths, and a replay module exists, but full replay from recorded tool results, replay-equivalence proof, complete agent/tool/model instrumentation, real evaluation/baseline regression gate, nightly evaluation, full dashboard, and verdict-distribution drift evidence are absent or unverified. | Inspect `services/agentops/`, `jobs/evaluation/`, `scripts/check_eval.sh`, `k8s/jobs/evaluation.yaml`, and `eval/retrieval/baseline.json`. | `feat/agentops-complete` |
| A-06 | High | M1/UI still expose Phase 1 501 routes for ideas/history, versions, comparison, challenge and what-if. Discover is stubbed; UI History and Compare controls are disabled. U2, U7, U8 and U9 are therefore incomplete; U1, U3-U6 and U10 need full end-to-end proof and missing behaviors listed below. | Search `services/gateway/app.py` for HTTP 501; inspect `services/ui/src/App.tsx`. | `feat/ui-discover`, `feat/ui-validate`, `feat/ui-verdict-card`, `feat/ui-whatif-challenge`, `feat/ui-history-compare`, `feat/ui-live-progress` |
| A-07 | High | M3 persistence/resume, per-step timeouts/retries, parallel scoring, partial re-run, budget STOP/question, result-changing clarification sensitivity, deep-search approval wait/decline/timeout, and pod-restart recovery are not demonstrated as a complete workflow. | Required recorded-response and restart acceptance tests are not present/run as end-to-end evidence. | `feat/orchestrator-state-machines` |
| A-08 | High | Evaluation remains placeholder: `scripts/check_eval.sh` says placeholder, the Kubernetes evaluation Job prints a placeholder, and the retrieval baseline is explicitly `status: placeholder`. | Inspect the named files. | `feat/agentops-complete` |
| A-09 | Medium | Required final submission artifacts are missing: compliance matrix, walkthrough/viva notes, 10-minute demo script, <=10-page report draft, contribution table from actual history, final screenshot checklist with commands/captions, and `docs/evidence/` results. | Search `docs/` for the artifacts; none exist in the baseline. | `docs/submission-pack`, then `chore/final-verification` |
| A-10 | Medium | Project progress notes contain stale Phase 1 state and state Phase 2/3 is local/unpushed, although Phase 2/3 is now merged to main by PR #6. | Compare `docs/progress.md` with current `origin/main` (`bc2c7ef`). | `chore/initial-audit` (record corrected baseline) |
| A-11 | Medium | A repository-wide exact map for M1-M14, U1-U10, Project section 5 rules, Project section 6 deliverables, Guide sections 2-12, and the Guide common-mistakes list has not yet been written. The distinct M14 requirement is the platform boundary: protected GitHub workflow, CI, Jenkins, per-module images, and Kubernetes operations. | Compare full PDF/Guide text to code and add evidence pointers in `docs/compliance-matrix.md`. | `chore/final-verification` |
| A-12 | Medium | No clean-install run from README has been performed; no verified Compose-to-UI-to-SSE flow, fresh-cluster GHCR deployment, external-ejection proof, or operational measurements exist. | Blocked by A-01; repeat after runtime is available. | `chore/final-verification` |
| A-13 | Medium | Security and quality requirements still need final audit evidence: dependency audit, secret-history scan, security-header/input-size review, read-only filesystems where feasible, consistent client error responses, external-call timeout/retry review, accessibility states, and measured endpoint/agent p50/p95/cost. | No end-to-end audit artifacts or measured profile are committed. | `chore/security-hardening`, `fix/error-handling`, `feat/ui-polish`, `perf/latency-and-cost` |
| A-14 | High | M6 uses vector+FTS reciprocal-rank fusion but has no cross-encoder reranking despite Project M6 requiring hybrid search with reranking. Retrieval quality has not been measured on the required 20 hand-written queries against a measured baseline. | Inspect `services/kb/app.py`; `eval/retrieval/baseline.json` is explicitly a placeholder. | `feat/kb-reranking-and-evaluation` |
| A-15 | Medium | M4 scouts cover Hacker News, GitHub and Product Hunt; the Project/Guide also name Reddit as a public API source. The three-source minimum is represented in code, but source policy/terms verification and actual collection are not. | Inspect `services/scouts/app.py`; confirm API policy and credentials before enabling any extra source. | `feat/scout-source-coverage` if Reddit is retained; otherwise document the compliant source set in a decision record |

## Story coverage at audit start

| Story | Audit status | Evidence / work needed |
|---|---|---|
| U1 Profile edits affect recommendations | Partial/unproven | Profile version and cache invalidation exist; add Discover-level behavior proof with two profiles. |
| U2 Discover ranked ideas with verdict/reason | Missing | M3/M8 return an empty stub; implement and add Playwright coverage. |
| U3 Live running agent/tool/spend stream | Partial | SSE route and progress component exist; prove real M3 events end-to-end. |
| U4 Deep-search approval with cost | Missing/unproven | Implement cost-bearing approval wait/decline/timeout. |
| U5 Own idea validation and only result-changing questions | Partial/unproven | Validate exists; add intake/sensitivity checks and recorded-run tests. |
| U6 Full verdict card, six evidence-linked scores, weights, confidence, stability and flip guidance | Partial | Component exists; connect all states and verify against real orchestrated runs. |
| U7 Apply one change and compute version 2 through M11 | Partial/API gap | M11 engine supports what-if, but gateway route returns 501 and UI flow is absent. |
| U8 Challenge claim and apply supported objection | Partial/API gap | M11 adjustment logic exists; gateway returns 501; M12 support check is ID-only. |
| U9 History, versions and two-idea comparison | Missing | Gateway routes return 501 and UI navigation is disabled. |
| U10 INSUFFICIENT EVIDENCE and missing-evidence explanation | Partial | Card has missing-evidence reasons; acceptance case and full screen proof remain outstanding. |

## Module/specification comparison

| Module | Audit finding |
|---|---|
| M1 Gateway/UI | Auth/profile, SSE and verdict card exist; Discover is stubbed; five history/version/compare/challenge/what-if handlers return 501; complete U1-U10 workflows are not present/proven. |
| M2 Profile/session/cache | Phase 1 implementation and versioned cache tests exist; system acceptance and cache hit/miss metrics on live Redis are unverified. |
| M3 Orchestrator | Validate path exists but Discover is a fixed empty stub; budget, approval, persistence/resume, partial re-run and restart acceptance are outstanding. |
| M4 Scouts | Adapters and tests exist; real feeds, idempotent scheduled operation, API limits and cluster behavior are unverified. |
| M5 Tools | Allow-list/sanitizer implementation and tests exist; network policy enforcement and poisoned live page proof are outstanding. |
| M6/M6i Knowledge base/ingestion | PostgreSQL vector+FTS and ingestion code exist; required real corpus size, >=3 sources, repeat-ingestion, retrieval quality and snapshot import are unverified. |
| M7 Analyst | Deterministic niche/gap logic exists; labelled cluster quality, persistence and measured trend accuracy are outstanding. |
| M8 Idea generation | Empty response only; core agents and evidence/profile-aware idea workflow are missing. |
| M9 Validators | Scoring orchestration and tests exist; live evidence validation and acceptance runs are unverified. |
| M10/M10t Scorer/fine-tuning | Rubrics, scorer workflow and training tools exist; human-checked dataset, actual training, GGUF import and comparative measurements remain human/data dependent. |
| M11 Verdict | Deterministic gates, challenge arithmetic and what-if logic exist with unit tests; labeled calibration and full UI/workflow coverage are outstanding. |
| M12 Critic | Evidence-ID membership check only; support reasoning and safety rails are missing. |
| M13 AgenticOps | Trace/drift endpoints and replay skeleton exist; complete replay, eval regression pipeline and dashboard remain incomplete. |
| M14 Platform | Platform/release responsibilities are represented by Actions, Jenkins, per-module images and Kubernetes manifests; runtime deployment, rollback, protection rules and full submission acceptance are unverified. |

Guide sections 2-3 have generated Pydantic schemas and route-level contracts, but the final requirement matrix must connect every endpoint and format to a running validation test. Sections 4-12, Project section 5 rules, section 6 deliverables, and common mistakes are itemized below. Any item without evidence remains open. Do not treat a filename, placeholder baseline, mock test fixture, or source-code inspection as runtime acceptance evidence.

## Exact specification gaps noted in the initial diff

### Project description, sections 1-4

- The product must support Discover and Validate, public-source ideas/niches, profile-specific recommendations, evidence-linked cards, and full deployment. The Validate/M11 path exists in code and tests; Discover/M8 is empty and whole-system deploy proof is blocked (A-01 through A-07).
- Project section 2 U1-U10 is tracked in the story table above. Four UI component tests do not prove all ten acceptance conditions; Playwright Discover/Validate flows and end-to-end approval, challenge, what-if, history and comparison are missing.
- Modules M1-M14 are enumerated in the module table above. M14 is the platform and release boundary, not a separate HTTP service.

### Project description, section 5 (verdict rules)

- Six dimensions (0-5), confidence (0-1), dimension evidence IDs, goal weights, four ordered hard gates, weighted 0-100 score, `T_go=70`, `T_no=50`, first-five-dimension floor `1.5`, confidence formula and `<0.5` abstention, challenge reduction `-0.5` per supported objection capped at `-1.0` with confidence `-0.1`, 14 sensitivity cases and BORDERLINE display, and what-if rerun/versioning are implemented in M11 source/unit tests according to Phase 3 progress and the passing suite.
- Still unmet: run the exact portfolio worked example through the production API/UI and preserve output evidence; verify the ConfigMap is the production source of thresholds/weights; evaluate and tune with a human-labelled held-out set and report before/after confusion matrices. No human-labelled evaluation result exists.

### Project description, section 6 (submission)

- Present: repository, services, Dockerfiles, Actions, Jenkins/Kubernetes scaffolding, rubrics/evaluation tooling, AI log and more than three decision records.
- Missing: <=10-page report draft with required sections and real metrics; architecture figure; real scorer comparison and a non-helpful fine-tuning case; before/after confusion matrices; data counts/retrieval results; AgenticOps results; measured Kubernetes requests/limits; final screenshots; signed contribution table matching Git history; final reviewer approval and GCR submission. Track A-01, A-09, A-12 and HUMAN STEPS. Do not invent metrics or signatures.

### Project Guide sections 2-12

| Guide section | Audit result |
|---|---|
| 2 Data formats | Shared Pydantic source and 75 exported schemas exist; contract tests pass. Verify every public/internal request and response is schema-validated, including inter-service outputs. PostgreSQL entities/vector/FTS and source traceability need live migration/import evidence. |
| 3 Interfaces | Required M1 routes and M5/M6/M10/M11/M12/M13 endpoints exist by name; five M1 history/version/compare/challenge/what-if routes still return 501. Discover is empty. Full status/result SSE and question/approval semantics need end-to-end coverage. |
| 4 Repository, Git, local setup | Layout, README, env example, Docker pattern, feature workflow and conflict exercise exist. Verify branch protection/required checks/review in GitHub; clean README-only startup is blocked by A-01. |
| 5 Data collection and ethics | M5 applies allow-list, HTTPS, robots, rate limits, cache, bounded fetch and sanitization; source links are retained. Verify source terms and live failure/backoff. Real snapshots, >=1,500 cards and offline snapshot-based startup are outstanding. |
| 6 Fine-tuning | Dataset/review/train/merge/compare scripts exist; no >=300 examples, >=60 hand-checked examples, trained 1-3B model, measured base/fine-tuned/fallback table or “did not help” case is available. The fixed decision uses a larger open Ollama fallback rather than the Guide's hosted fallback wording. |
| 7 AgenticOps | Trace/drift code and replay skeleton exist. Complete trace coverage, replay from stored tool outputs, enforced token/page/step/cost budgets in M3+M5, labelled evaluation Job/nightly baseline comparison, verdict-distribution shift, dashboard, and four required recorded-response behavior cases need explicit tests/results (A-05, A-07, A-08). |
| 8 CI/CD | PR Actions passed on merged Phase 2/3; SHA image publishing has a successful main workflow. Jenkins execution, fail-stops-before-deploy proof, rollback and nightly evaluation are unverified. Branch protection needs repository-owner confirmation. |
| 9 Kubernetes | Kustomize renders. Clean Minikube deploy, stateful volumes, probes, ingress, HPA load check, measured resources, enforcing CNI, M5-only egress, UI-to-API policy, rollout/undo and GHCR pull are not runtime verified (A-01, A-12). |
| 10 Verdict tuning | Tuning and labelled-evaluation scripts exist. Independent human labels, confusion matrices, held-out tuning evidence, false-GO analysis and ConfigMap deployment are absent. Keep defaults until real labels exist. |
| 11 Templates | Decision records and AI-use log exist; add accurate records as designs are chosen. Contribution table and signatures are missing. |
| 12 Common mistakes | Cache keys include decision versions, M11 alone emits verdicts, browser uses the gateway, and M5 is the public egress boundary. Remaining risks include workflow budget/resume behavior in M3, evidence-led ideation and duplicate rejection in M8, incomplete claim safety in M12, unmeasured retrieval/reranking, and no end-to-end Kubernetes proof. |

### Guide common-mistakes checklist

- [ ] Bound every debate, retry, tool call and run budget; stop and ask before exceeding budget.
- [x] Include profile and rubric/engine versions in cache keys (unit tests exist).
- [x] Keep the verdict in deterministic M11 code (unit tests exist).
- [ ] Require M8 claims and ideas to reference valid evidence; filter unsupported claims and same-user clones.
- [ ] Verify the browser never calls scouts/models directly and no container hard-codes localhost; test deployed runtime configuration.
- [ ] Measure retrieval on hand-written cases, preserve card IDs through chunks, and add reranking.
- [ ] Reject renamed product copies and ideas exceeding the student's available hours.
- [ ] Demonstrate the complete thin system on Kubernetes before calling deployment complete.

## Planned branch / merge order

1. `chore/initial-audit` (this record; issue #7).
2. Audit blockers not handled by focused feature branches, with regression tests in separate `fix/<area>-<short-desc>` branches.
3. `feat/orchestrator-state-machines` and `feat/idea-generator-agents` (merge in dependency order; Discover requires M8).
4. `feat/critic-guardrails`.
5. `feat/agentops-complete`.
6. UI branches: discover, validate, verdict-card, what-if/challenge, history/compare and live-progress; merge after their API dependencies.
7. Polish branches for quality, errors, security, UI, performance, Kubernetes, developer experience, and test coverage.
8. `docs/submission-pack`.
9. `chore/final-verification` after Docker/Minikube are available and all earlier PRs are merged.

Update each ledger row with its implementation commit, PR, tests, and runtime evidence. Keep human-only labels, model training, screenshots, reviews/signatures, repository settings, and GCR submission explicitly under HUMAN STEPS.
