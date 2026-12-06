# Submission compliance matrix

Status reflects source and recorded checks in this repository as of 2026-12-06. `Implemented` means code or local tests exist; it does not mean live acceptance passed. Required live/human evidence is listed explicitly.

## Project description

| Requirement | Implementation pointer | Current evidence | Remaining acceptance |
|---|---|---|---|
| Overview and ethical source collection (Project 1, pp. 1-2) | `services/scouts/`, `services/tools/`, `docs/decisions/0009-m5-untrusted-fetch-boundary.md` | Unit tests cover source mapping, allow-list and sanitization | Verify source terms/credentials and collect compliant corpus |
| U1 sign up, profile, profile changes affect recommendations (p. 2) | `services/gateway/`, `services/profile/`, `services/ui/src/ProfileForm.tsx` | UI component and profile version tests | Playwright profile-change comparison |
| U2 Discover ranked verdict-backed ideas (p. 2) | `services/orchestrator/app.py::discover`, `services/ideation/app.py`, `services/ui/src/DiscoveryResults.tsx` | `tests/test_discovery_orchestrator.py`, recorded UI E2E definition | Live Discover E2E and evidence capture |
| U3 live agent/tool/spend progress (p. 2) | `services/gateway/app.py`, `services/orchestrator/app.py`, `services/ui/src/ProgressPanel.tsx` | Component tests and Compose recovery evidence | E2E stream proof in running stack |
| U4 approval before expensive deep search (p. 2) | `services/gateway/`, `services/orchestrator/` | Local workflow and contract tests | Verify approve/decline/timeout and threshold in live flow |
| U5 Validate with meaningful questions only (p. 2) | Gateway Validate and M3 Validate workflow | Python and UI tests | Live E2E through all modules; question sensitivity proof |
| U6 verdict card fields (p. 2) | `services/ui/src/VerdictCard.tsx`, M11 contracts | Component tests | Screenshot of live evidence-linked card |
| U7 what-if version 2 (p. 2) | Gateway idea/version routes and M11 `/whatif` | `tests/test_verdict_tuning.py`, `tests/test_gateway_ideas.py` | Live UI proof and screenshot |
| U8 challenge claim (p. 2) | Gateway challenge route, M12 critic, M11 accepted objections | Critic and verdict tests | Live challenge proof and screenshot |
| U9 history, versions, compare (p. 2) | `services/gateway/app.py`, UI history/compare panels | Gateway/UI tests | Live UI proof and screenshot |
| U10 insufficient evidence explanation (p. 2) | M11 gates and verdict card | Verdict/UI tests | Live thin-evidence case and screenshot |
| M1-M14 modular architecture (Project 3-4, pp. 2-4) | `services/`, `libs/schemas/`, `k8s/` | Separate service Dockerfiles, schema export, tests | Fresh Kubernetes rollout and health proof |
| M3 budget, retries and traced workflow (pp. 3-4) | `services/orchestrator/`, `config/budgets.json` | Orchestrator behavior tests and recovery evidence | Complete live restart/budget acceptance |
| M4-M5 three-source scouting and controlled egress (p. 3) | `services/scouts/`, `services/tools/`, `k8s/base/networkpolicy.yaml` | Recorded fixtures and policy manifests | 1,500 cards/3 sources; enforcing CNI proof |
| M6 hybrid RAG, reranking and quality (pp. 3-4) | `services/kb/`, `eval/retrieval/` | Local retrieval tests | Cross-encoder reranking is not implemented; hand-review 20 queries and report measured results |
| M6i 1,500 cards and idempotent ingest (p. 4) | `jobs/ingestion/`, `services/kb/` | Snapshot and ingestion tooling | Target unmet in latest progress; gather data and prove second run |
| M7 niches, trends and gaps (p. 4) | `services/analyst/` | Analyst unit tests | Validate on representative live corpus |
| M8 bounded debate and evidence-linked ideas (p. 4) | `services/ideation/`, `prompts/ideation/v1.yaml` | Ideation/contract tests | Live Ollama and Critic grounding run |
| M9 parallel evidence-backed scoring (p. 4) | `services/validators/`, `services/scorer/` | Validator/scorer tests | Live inference and full E2E |
| M10 fine-tuned 1B-3B scorer, 300 examples/60 checked (p. 4) | `jobs/finetune/` | Dataset, review, train, compare scripts | Human-reviewed set, actual training/import, measured comparison absent |
| M11 deterministic verdict rules (pp. 4-6) | `services/verdict/`, `config/decision.json` | Verdict tests and six validated rubric files | Live worked-example evidence and labelled calibration |
| M12 claim/safety guardrails (p. 4) | `services/critic/`, `services/tools/sanitizer.py` | Critic/injection tests | Broader labelled support study and live poisoned-page proof |
| M13 AgenticOps (p. 4; Guide 7) | `services/agentops/`, `jobs/evaluation/`, `k8s/base/monitoring.yaml` | Trace/replay/metrics tests and recorded evidence | Live dashboard, full replay equivalence, labelled evaluation/nightly proof |
| M14 delivery platform (p. 4; Guide 8-9) | `.github/workflows/`, `Jenkinsfile`, `k8s/` | CI checks and Kustomize render noted in progress | Protected settings, green/failing Jenkins, cluster, rollback, resource measurements |
| Verdict rules and worked example (Project 5, pp. 4-6) | `services/verdict/engine.py`, `config/decision.json` | Unit tests cover gates, thresholds and sensitivity | Capture the specified Portfolio example through API/UI |
| Submission report/screenshots/contributions (Project 6, p. 6) | This pack; `docs/screenshots-checklist.md`; `docs/ai-usage-log.md` | Draft materials present | Final PDF, real screenshots, signatures, reviewers and GCR submission pending |

## Project Guide

| Guide section | Implementation/evidence | Status |
|---|---|---|
| 2 Data formats | `libs/schemas/models.py`, `schemas/`, `tests/test_contracts.py` | Schemas generated; inter-service E2E still needed |
| 3 Interfaces | Service routes in `services/`; schemas and tests | Verify complete API contract against the live deployment |
| 4 Repository and setup | `README.md`, Compose, Dockerfiles, workflow templates | Clean-room startup remains unverified |
| 5 Data/ethics | M5 allow-list, robots, rate limits, sanitization, source attribution | Real source and volume acceptance pending |
| 6 Fine-tuning | `jobs/finetune/README.md` and scripts | Required data/training/results pending |
| 7 AgenticOps | `docs/agentops.md`, traces, evaluation and dashboard code | Runtime evidence pending |
| 8 CI/CD | GitHub Actions and Jenkinsfile | Actions evidence is recorded; Jenkins delivery and branch protection pending |
| 9 Kubernetes | Kustomize manifests and deployment scripts | Manifest render exists; live acceptance pending |
| 10 Verdict tuning | `jobs/finetune/evaluate_labelled.py`, `tune_verdict.py` | Human labels/confusion matrices pending |
| 11 Templates | `docs/decisions/`, AI log, this contribution draft | Both contributors must verify and sign |
| 12 Common mistakes | Versioned cache, deterministic M11, M5 boundary, cited evidence | Remaining gaps listed above; do not claim complete |

## Reproduction commands

Run from repository root in PowerShell:

```powershell
.\scripts\finish_submission.ps1
```

The script runs the following checks individually and saves a transcript:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check libs services scripts tests jobs
.\.venv\Scripts\python.exe -m ruff format --check libs services scripts tests jobs
.\.venv\Scripts\python.exe -m mypy libs services
Push-Location services/ui
npm run lint
npm test -- --run
npm run build
npm run test:e2e
Pop-Location
docker compose config --quiet
kubectl kustomize k8s/base
```

E2E requires the Compose stack, model assets, a reachable Docker engine, and Playwright Chromium. Save actual command output and screenshots in `docs/evidence/`.
