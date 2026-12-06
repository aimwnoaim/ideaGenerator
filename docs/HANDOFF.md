# Handoff

Final acceptance is open. Current branch: `fix/m8-evidence-grounding`; workspace includes a local M9 feature-contract fix and submission pack. The published PR #26 head was `007062f` before these local edits; publish/merge status must be reconciled before release. PR #26 targets `main` and remains a draft pending second-member review. Do not self-approve or bypass required review.

| Area | Status | Evidence / remaining gate |
|---|---|---|
| M3 Discover + M8 generation | Implemented; M9 feature-contract regression fixed locally | New regression test added; run targeted/full suites and live Playwright E2E; live model-grounding proof pending |
| M1/M2 and U1–U10 | Implemented with partial acceptance proof | UI Vitest 11 passed; Playwright not run because Chromium is missing in this Codex Windows environment |
| M4–M7, M9–M11 | Implemented | Prior phase tests; current full suite last passed 113 Python, 2 skipped |
| M12/M13 | Minimum behavior implemented | Focused tests and local Compose checks recorded; live cluster monitoring/replay proof pending |
| Data target | Not met | Latest ingestion added 0; 20 GitHub + 20 Product Hunt were duplicates; HN is blocked by robots policy |
| Minikube acceptance | Incomplete | User-reported import Job completed and Ollama Ready; ingestion retry failed; cluster access from this attached terminal is unavailable |
| M14 / report / submission | Human acceptance remains | Verify exact Guide rubric, human labels/training, screenshots, contributions, peer approval and submission |

## Remaining

1. Confirm PR #26 checks against `main`, obtain a second-member review, then merge only when GitHub permits under branch protection.
2. Install Playwright Chromium in a normal Windows terminal with `cd "C:\Users\HP\Downloads\SCD Project\ideaGenerator\services\ui"; npx playwright install chromium`, then run `npm run test:e2e` with Compose services healthy. Save real output/evidence.
3. Restore Minikube/Docker connectivity, inspect the failed ingestion Job logs and fix its cause; rerun scouts/ingestion only after dependencies are healthy. Query Postgres for total cards by source. The 1,500-card/three-source target is currently unmet.
4. Complete Kubernetes proof: all pods ready, snapshot/model import, smoke flow, NetworkPolicy, rollout/rollback, UI Discover/Validate and recovery; save raw output in `docs/evidence/`.
5. Complete human-only rubric work: required GPU training and human labels, report/screenshots, contribution signatures, peer approvals, and GCR submission. Never fabricate these artifacts.

The latest reported live Validate and Discover E2E runs failed because M3 passed M7's list-valued `evidence_ids` field as an M9 computed feature; M9 accepts only scalar values and returned HTTP 422. M3 now filters computed features to supported scalar values in both workflows and tests the regression. `_post` now includes bounded downstream 4xx response details in failed-run state. Re-run Python/UI checks and Playwright after rebuilding Compose images. Last pre-fix local baseline: Python 113 passed, 2 skipped; UI Vitest 11 passed; UI typecheck/build and targeted Ruff passed. Docker/Minikube access, data target, labels/training and human submission steps remain outstanding. See `docs/submission-pack/`.
