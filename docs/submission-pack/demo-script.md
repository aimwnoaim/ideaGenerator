# Ten-minute demonstration script

Use only a healthy, real deployment. Save the terminal output and screenshots named below. If the environment is unavailable, present the architecture and recorded test evidence as such; do not simulate live results.

| Time | Demonstration | Evidence/caption |
|---|---|---|
| 0:00-0:45 | State the problem, student profile and the limits of decision support. Show the architecture. | `01-architecture.png`: service map, M5 as the only internet boundary, M11 as verdict authority. |
| 0:45-1:30 | Show repository layout, `.env.example`, a PR and green required checks. | `02-pr-ci.png`: PR checks and review state. |
| 1:30-2:00 | Show the deliberate same-line conflict, resolution commit and checks. | `03-conflict.png`: conflict resolution PR. |
| 2:00-3:00 | Log in, save a profile and change a profile constraint. | `04-profile.png`: saved skills, hours, team and goal. |
| 3:00-4:00 | Run Discover. Show retrieved citations, profile-aware candidates, rejected objection (if present), ranking and verdict. | `05-discover.png`: live ranked idea with evidence and verdict. |
| 4:00-5:00 | Run Validate and watch SSE progress and spend. | `06-validate-progress.png`: agents/tools and current spend. |
| 5:00-6:00 | Explain six dimension scores, evidence links, gates, weights, confidence and stability. Show a thin-evidence abstention. | `07-verdict.png`, `08-insufficient-evidence.png`. |
| 6:00-7:00 | Challenge a claim and apply one what-if; compare idea history/version 2. | `09-challenge-whatif.png`: accepted/rejected challenge and recalculated version. |
| 7:00-8:00 | Show traces, cost/latency/fallback metrics, drift and retrieval evaluation. | `10-agentops.png`: real dashboard and measured retrieval output. |
| 8:00-9:00 | Show corpus counts, idempotent second ingestion and scorer comparison. Explain one case where fine-tuning did not help. | `11-data-model-results.png`: real counts and measured table. |
| 9:00-10:00 | Show all pods ready, NetworkPolicy denial/allow, resource measurements, rollout/undo, CI and Jenkins. Close with limits. | `12-deployment.png`, `13-policy-rollback.png`, `14-pipeline.png`. |

## Startup commands

```powershell
Copy-Item .env.example .env  # fill local credentials without committing .env
docker compose up --build -d
docker compose ps
```

Run the Playwright acceptance suite only after services and models are ready:

```powershell
Push-Location services/ui
npx playwright install chromium
npm run test:e2e
Pop-Location
```

Kubernetes proof commands are in `docs/HANDOFF.md` and `docs/screenshots-checklist.md`. The command transcripts and screenshots must be generated during the demonstration.
