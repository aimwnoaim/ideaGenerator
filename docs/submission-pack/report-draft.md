# Idea Generator with Go / No-Go

**CS4032 Software Construction and Development - semester project**  
**Authors:** [Member 1 name and roll number], [Member 2 name and roll number]  
**Repository:** https://github.com/aimwnoaim/ideaGenerator  
**Status:** Submission draft. Replace bracketed fields and pending measurements only after collection. This draft is intentionally transparent about unfinished acceptance evidence.

## 1. Summary and changes from the proposed architecture

The project implements a web application that helps students discover project ideas and validate their own proposals against public evidence and student-specific constraints. It contains a React/TypeScript client, an API gateway and profile service, a workflow orchestrator, source/tool, knowledge-base, analyst, ideation, validator/scorer, deterministic verdict, critic and AgenticOps services, plus ingestion, training, evaluation, Compose, CI, Jenkins and Kubernetes assets.

The core design follows the specification: retrieved evidence is preserved through scoring; M8 receives source-grounded context; M11 is the only verdict authority; and M5 mediates public-source access. [Describe any final architecture deviations here, with rationale and decision-record links.]

## 2. Architecture and modules

The full module map and requirement status are in `compliance-matrix.md`. M1/M2 handle interaction, identity, profile, persistence and run state. M3 coordinates bounded Discover/Validate workflows. M4 scouts use M5 for network access. M6 stores and retrieves source-attributed cards and chunks; M7 derives niches/features. M8 generates and debates candidates. M9 requests six rubric-based scores from M10. M11 applies the deterministic gates, weights and thresholds. M12 checks claims, M13 records traces and operational metrics, and M14 covers the build/release/deployment platform.

**Figure 1.** Insert a diagram of UI -> gateway -> orchestrator -> M4-M13, with Postgres/Redis, M5-only external egress, and M11 verdict ownership. The final report should include the architecture figure as an actual readable graphic, not this placeholder.

## 3. Verdict design

Six dimensions are scored from 0 to 5 with confidence and evidence IDs. Evidence, feasibility, risk and duplicate gates run before weighted scoring. The project starts with GO at 70, NO-GO below 50, and a 1.5 floor on the first five dimensions. Confidence below 0.5 leads to INSUFFICIENT EVIDENCE. Sensitivity recomputes 14 nearby cases; any changed verdict is shown as BORDERLINE. Supported challenges apply capped score/confidence reductions, and what-if changes rerun the engine with a new version.

**Worked example from Project.pdf, section 5.4:** Portfolio weights 15/15/15/25/10/20 and scores 3.5/2/3/4/3.5/4.5 yield weighted sum 352.5, or 70.5/100. With passing gates and no floor breach, the result is GO. The specified feasibility-weight sensitivity can move the result to PIVOT and mark it BORDERLINE. Raising Competition from 2 to 3 yields 73.5. Attach the actual API output and explain any difference from the worked example: **PENDING live capture**.

Six v2 rubric files and a deterministic M11 engine are present. Human-labelled before/after confusion matrices and calibration results are **PENDING**; no tuning-performance claim is made here.

## 4. Knowledge base and retrieval

The system includes Hacker News, GitHub and Product Hunt adapters, M5 fetch controls, deduplication, chunking, embeddings, Postgres vector/full-text retrieval, reciprocal-rank fusion, filters, source-linked citations, snapshots and drift reports.

| Measure | Result |
|---|---|
| Cards by source and total | **PENDING**; latest documented snapshot is below the 1,500-card target |
| Sources/platforms | **PENDING**; target is at least three sources |
| Repeat-ingestion new duplicates | **PENDING live measurement** |
| Retrieval metrics on 20 reviewed queries | **PENDING**; current baseline file is not a measured result |
| Reranking | Cross-encoder reranking remains unimplemented |

Include the actual query set, judged relevant card IDs and measured retrieval results before submission.

## 5. Fine-tuning and scorer comparison

Repository tooling builds a dataset, excludes labelled evaluation ideas, supports human review, trains LoRA/QLoRA, imports a model, and compares base/fine-tuned/fallback variants. Training data, checked examples, trained artifact, import and comparison are **PENDING**. Do not claim a fine-tuning gain. Required table:

| Model | Human-score MAE | Within 1 point | Valid JSON | Real evidence IDs | Latency/score | Cost/score |
|---|---:|---:|---:|---:|---:|---:|
| Base | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING |
| Fine-tuned | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING |
| Fallback | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING |

Add one reviewed example where fine-tuning did not help and explain the observed error: **PENDING**.

## 6. AgenticOps

M13 persists run-scoped trace records, supports replay/evaluation endpoints and exports operational metrics. The dashboard includes cost per verdict, agent latency, cache hits, fallbacks, approvals and blocked injection attempts. Insert actual values and replay equivalence from the final acceptance run: **PENDING**. Existing local tests and recorded checks are listed in `docs/progress.md`; they are not substitutes for live observations.

## 7. Platform and operations

GitHub Actions checks, image build/security workflow, Jenkins delivery stages, SHA-tagged images, Kustomize workloads, probes, stateful dependencies, cron/jobs, network policy, ingress, autoscaling and monitoring manifests are present. Fresh-cluster deployment, ready-pod evidence, fail-stops-before-deploy, rollback, enforcing CNI, and `kubectl top` measurements are **PENDING**.

| Workload | CPU request/limit | Memory request/limit | Measurement source |
|---|---|---|---|
| API/orchestrator/scorer/other pods | PENDING | PENDING | `kubectl top pods -n idea-validator` plus manifest values |

## 8. Limitations and next steps

Acceptance is incomplete until the target public corpus is collected, retrieval is judged, the scorer is trained and compared, human verdict labels are reviewed, deployment/security behaviors are demonstrated, Playwright passes, and screenshots/report/contribution signatures are finalized. Cross-encoder reranking and empirical model calibration are known gaps. The system is decision support, not a prediction of project success.

## 9. References and evidence

- Project specification: `Project.pdf`, sections 1-6.
- Setup/reference guide: `Project_Guide.pdf`, sections 2-12.
- Requirement map and reproduction commands: `compliance-matrix.md`.
- Recorded progress and limitations: `../progress.md` and `../HANDOFF.md`.
- Raw logs/screenshots: `../evidence/` (add only after capture).
