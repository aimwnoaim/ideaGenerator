# Handoff

Final-phase acceptance remains open. Current checkout is `fix/github-scout-query`; Discover/M8 implementation is uncommitted. Existing merge order remains #10, #12, `feat/orchestrator-partial-runs`, `feat/gateway-ui-complete`.

| Area | Status | PR | Verified by |
|---|---|---|---|
| M1/UI | Partial | Hold | Full local Python/UI suites; Compose Discover/Validate E2E predates current changes |
| M2 | Partial | Hold | Compose register/login/profile flow |
| M3 | Partial | Hold | Discover implementation; focused tests; live Compose/Kubernetes rerun pending |
| M4–M7 | Done | Prior phase | Phase 2 delivery; selective tests |
| M8 | Partial | Hold | Integrated local Ollama generator; recorded-response tests; live model call pending |
| M9–M11 | Done | Prior phase | Phase 3 delivery; 30 focused verdict/eval tests |
| M12 | Partial | Hold | 13 focused critic/replay/metrics tests |
| M13 | Partial | Hold | Compose traces; replay/eval tests; metrics endpoint and UI test |
| M14 | Not done | — | Not mapped or acceptance-verified in this pass |
| U1 | Partial | Hold | Profile save verified; recommendation change not proven |
| U2 | Done | Hold | Compose Discover E2E |
| U3 | Partial | Hold | Compose live progress/SSE flow |
| U4–U5 | Partial | Hold | Service tests; full UI approval/question path unverified |
| U6 | Done | Hold | Compose verdict card: six scores and evidence links |
| U7–U9 | Partial | Hold | Routes/components exist; end-to-end acceptance unverified |
| U10 | Done | Hold | Discover E2E showed insufficient-evidence state |
| P4 Kubernetes | Partial | Hold | Fresh Calico cluster; deployment incomplete; raw output in `docs/evidence/` |

## Remaining, in order

1. Run `cd services/ui; npm run test:e2e`; cover U1, U4–U5, U7–U9 before marking UI acceptance complete.
2. Recover Minikube workloads and Grafana, then save status/log evidence. Ingest scheduled Job completed with 0 new cards; manual Job failed, so capture `kubectl logs -n idea-validator job/ingestion-manual --all-containers=true --tail=150` while logs remain and diagnose. Verify Postgres card counts/source distribution before claiming targets.
3. Complete remaining P4 proof: models and snapshot import, smoke, NetworkPolicy, rollout/rollback, UI Discover/Validate, recovery, and raw evidence under `docs/evidence/`.
3. Data/model acceptance: add `GITHUB_TOKEN` and `PRODUCT_HUNT_TOKEN` to the Kubernetes `app-secrets`; run `kubectl create job --from=cronjob/scout-github scout-github-manual -n idea-validator`, `kubectl create job --from=cronjob/scout-producthunt scout-producthunt-manual -n idea-validator`, then `kubectl create job --from=cronjob/ingestion ingestion-manual -n idea-validator`; export with `docker compose exec kb python scripts/export_snapshot.py --output /snapshots/cards.jsonl`. For fine-tuning, human-review at least 60 labels, then run `python jobs/finetune/train.py --data eval/finetune/drafts.jsonl` on Colab/Kaggle; human-label 40+ verdict cases and run `python -m jobs.evaluation.run --dataset eval/labelled/verdicts.jsonl --baseline eval/baselines/verdict-baseline.json --output eval/results/evaluation.json --accept-new-baseline` only after review.
4. Final proof: `kubectl wait --for=condition=Ready pods --all -n idea-validator --timeout=10m`, run the smoke/NetworkPolicy/rollout commands above, capture remaining screenshots, verify report numbers, complete and sign contribution table, obtain other-member PR approvals/merges, then submit through GCR.

Human-only: supply source credentials without sharing values; run GPU training and hand-label sets; take screenshots; write/trim the report PDF; verify/sign contributions; obtain peer approvals, merge PRs, confirm marker access, and submit. Latest pasted live evidence: scheduled ingestion handled 20 GitHub and 20 Product Hunt cards, all duplicates; manual retry fails; HN remains robots-blocked; minimum card/source target is unmet. Local final suites: Python 112 passed, 2 skipped; UI Vitest 11 passed; typecheck/build passed. This attached terminal could not access Minikube or GitHub CLI write auth, so no live cluster acceptance or PR creation is claimed.
