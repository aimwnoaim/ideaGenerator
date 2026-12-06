# Handoff

Overall estimate: about 70% complete. Prior phases were declared complete; final-phase acceptance is still open. Branch `feat/gateway-ui-complete` is pushed at `bac52c0`; no new PRs were opened, per instruction. Existing merge order remains #10, #12, `feat/orchestrator-partial-runs`, `feat/gateway-ui-complete`.

| Area | Status | PR | Verified by |
|---|---|---|---|
| M1/UI | Partial | Hold | Compose Discover/Validate E2E; 9 UI tests |
| M2 | Partial | Hold | Compose register/login/profile flow |
| M3 | Partial | Hold | Compose kill/resume, same verdict as control; tests |
| M4–M7 | Done | Prior phase | Phase 2 delivery; selective tests |
| M8 | Partial | Hold | 8 Linux tests on pushed agent branch; not integrated here |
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

1. Finish P3 UI behavior and E2E: `cd services/ui; npm run test:e2e`; cover U1, U4–U5, U7–U9 before marking complete.
2. Resume P4: start clean with `minikube delete; sh scripts/minikube_bootstrap.sh`. Export local `POSTGRES_PASSWORD`, `JWT_SECRET`, `GITHUB_TOKEN`, and `PRODUCT_HUNT_TOKEN`; create secrets using `kubectl create secret generic app-secrets -n idea-validator --from-literal="POSTGRES_PASSWORD=$POSTGRES_PASSWORD" --from-literal="DATABASE_URL=postgresql+psycopg://idea:$POSTGRES_PASSWORD@postgres:5432/idea_generator" --from-literal="JWT_SECRET=$JWT_SECRET" --from-literal="GITHUB_TOKEN=$GITHUB_TOKEN" --from-literal="PRODUCT_HUNT_TOKEN=$PRODUCT_HUNT_TOKEN"`; then run `sh scripts/deploy_minikube.sh`. Import cards with `kubectl port-forward -n idea-validator svc/kb 8006:8000` in one terminal and `python scripts/import_snapshot.py data/snapshots/cards.jsonl` in another. Run `sh scripts/import_models_minikube.sh`, `sh scripts/smoke_test.sh`, `sh scripts/netpol_test.sh`, and `sh scripts/rollout_demo.sh` after pods are ready.
3. Data/model acceptance: add `GITHUB_TOKEN` and `PRODUCT_HUNT_TOKEN` to the Kubernetes `app-secrets`; run `kubectl create job --from=cronjob/scout-github scout-github-manual -n idea-validator`, `kubectl create job --from=cronjob/scout-producthunt scout-producthunt-manual -n idea-validator`, then `kubectl create job --from=cronjob/ingestion ingestion-manual -n idea-validator`; export with `docker compose exec kb python scripts/export_snapshot.py --output /snapshots/cards.jsonl`. For fine-tuning, human-review at least 60 labels, then run `python jobs/finetune/train.py --data eval/finetune/drafts.jsonl` on Colab/Kaggle; human-label 40+ verdict cases and run `python -m jobs.evaluation.run --dataset eval/labelled/verdicts.jsonl --baseline eval/baselines/verdict-baseline.json --output eval/results/evaluation.json --accept-new-baseline` only after review.
4. Final proof: `kubectl wait --for=condition=Ready pods --all -n idea-validator --timeout=10m`, run the smoke/NetworkPolicy/rollout commands above, capture remaining screenshots, verify report numbers, complete and sign contribution table, obtain other-member PR approvals/merges, then submit through GCR.

Human-only: supply the two source tokens; run GPU training and hand-label sets; take screenshots; write/trim the report PDF; verify/sign contributions; approve and merge PRs; confirm marker access and submit. Current snapshot has 20 GitHub cards from one source; HN access was blocked and Product Hunt/GitHub credentials were unavailable. Full suites: Linux `pytest` 104 passed; UI Vitest 9 passed. Minikube is not fully running; no cluster smoke, policy, rollback, GHCR pull, or end-to-end Kubernetes claim is made.
