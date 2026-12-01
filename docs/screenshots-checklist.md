# Submission screenshot checklist

- [ ] Protected `main` showing the PR-only rule, required checks and one-member review.
- [ ] Feature PR with all required checks passing.
- [ ] Deliberate conflict PR: `conflict/demo-a` and `conflict/demo-b` edit the same sentence in `docs/conflict-demo.md`; show conflict, resolution and passing checks.
- [ ] Green and deliberately failing GitHub Actions runs.
- [ ] Green and deliberately failing Jenkins runs; show failed delivery deploys nothing.
- [ ] Minikube `kubectl get pods -n idea-validator` with all pods Running.
- [ ] Rollout failure followed by `kubectl rollout undo` and a healthy gateway.
- [ ] NetworkPolicy denial from non-M5 and successful external request from M5.
- [ ] UI profile and verdict card with gates, all six cited scores, confidence, weights, sensitivity/BORDERLINE and what-would-make-GO.
- [ ] Insufficient-evidence card showing the missing evidence reason; later-phase Discover, challenge and what-if UI after those features land.
- [ ] M13 trace, cost/cache dashboard and drift report.
- [ ] Retrieval comparison, drift report and measured base/fine-tuned/fallback scorer comparison.

Capture screenshots only after each referenced human-controlled service or later-phase feature exists; do not use mock screenshots as acceptance evidence.
