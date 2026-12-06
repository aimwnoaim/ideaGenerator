# Submission pack

This folder collects the written submission materials required by `Project.pdf` section 6 and `Project_Guide.pdf` sections 10-11. It is a working pack, not a claim that runtime or human acceptance is complete.

## Contents

- [Compliance matrix](compliance-matrix.md): requirement-to-code/evidence map and open acceptance gates.
- [Report draft](report-draft.md): report outline and verified facts, kept within the ten-page report limit when typeset (screenshots excluded).
- [Ten-minute demo script](demo-script.md): live walkthrough order, commands, and evidence captions.
- [Walkthrough and viva notes](viva-notes.md): architecture and likely defense questions.
- [Contribution table](contribution-table.md): draft based on repository history; both members must verify hours, ownership, and sign.
- [Local verification record](../evidence/submission/local-verification-2026-12-06.md): checks completed here and the Docker runtime blocker.

## Automated final checks

From the repository root in PowerShell, run `.\scripts\finish_submission.ps1`. It runs Python, Ruff, Mypy, schema/rubric, UI, Compose-configuration, and Kubernetes-render checks; builds and waits for Compose; pulls the scorer, ideation, fallback, embedding and critic Ollama models; installs Playwright Chromium; and runs the Validate/Discover E2E flows. Model downloads need several gigabytes of disk/network capacity. Use `-SkipE2E` for offline checks. It writes a transcript under `docs/evidence/submission/` and leaves Compose running for inspection. It never invents model or dataset artifacts.

## Submission blockers

1. Repair external runtime access and complete Docker/Compose and Minikube acceptance; preserve raw outputs under `docs/evidence/`.
2. Obtain at least 1,500 permitted cards across at least three sources and verify a repeat ingest is idempotent.
3. Hand-review the required training and verdict labels, train/evaluate the scorer, and report measured comparisons and confusion matrices.
4. Run the Playwright flows and remaining screenshots with a healthy real stack.
5. Have both members verify and sign the contribution table, obtain the required peer review, enable branch protection, and confirm GCR access/submission.

No metric, reviewer approval, signature, screenshot, or human label in the pack is fabricated. Replace `PENDING` only with collected evidence.
