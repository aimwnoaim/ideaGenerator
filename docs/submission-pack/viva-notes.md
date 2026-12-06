# Walkthrough and viva notes

## Short walkthrough

Idea Generator with Go / No-Go helps a student explore public product evidence, generate project candidates that fit a student profile, and inspect a deterministic verdict. Discover searches the knowledge base, generates evidence-grounded candidates, and validates/ranks them. Validate applies the same evidence-first scoring path to a student idea. The UI receives live run events through the gateway. Source text remains untrusted data and reaches outside systems only through M5. Models return rubric-bound scores; M11 alone decides GO, PIVOT, NO-GO, or INSUFFICIENT EVIDENCE.

## Likely questions

**Why is the verdict deterministic?**  The model is not allowed to decide GO/NO-GO. M11 applies versioned thresholds, profile weights, gates, confidence, sensitivity and what-if arithmetic to the six evidence-cited dimension scores. This keeps the decision explainable and repeatable.

**How does the system avoid unsupported claims?**  Evidence IDs are validated at the API boundary, excerpts/URLs are carried into generation and scoring, the critic checks proposed objections, and the verdict card links to source evidence. The remaining limitation is that semantic support quality still needs a larger human-reviewed study.

**Why can the system abstain?**  If evidence coverage or confidence is insufficient, M11 returns INSUFFICIENT EVIDENCE and explains the missing condition. An abstention is safer than filling gaps with model guesses.

**How is user fit measured?**  The profile supplies goal weights, skills, available hours, team size and compute. M9 supplies computed effort/features and evidence-backed judgments; M11 applies the profile-dependent feasibility and scoring rules.

**What is the data architecture?**  Official/public source adapters use M5; M6 stores source-attributed cards/chunks and hybrid retrieval; M7 derives niches, trends and gaps. Postgres stores application and knowledge data, Redis stores versioned cache/run state, and traces are indexed by run.

**How are retries and cost controlled?**  M3 has bounded retries and per-run step/page/token/cost guards, with M13 traces and metrics. A 2026-12-06 regression showed M7 provenance metadata was being passed as a non-scalar M9 feature; the scalar feature boundary has now been fixed and has a regression test. Record the final E2E result after the live stack runs.

**How was retrieval/model quality validated?**  Unit and contract tests cover deterministic and recorded model behavior. The required final evidence is not yet available: 20 hand-reviewed retrieval queries, the target corpus, 60 checked scorer examples, actual trained-model comparison, and at least 40 human verdict labels. Do not state a quality improvement before those measurements exist.

**What is not complete?**  As currently documented: real 1,500-card/three-source data target; live cluster acceptance and policy enforcement; Playwright acceptance; GPU training and measured comparison; labelled before/after confusion matrices; final screenshots; verified signed contributions and GCR submission.

## Presentation rule

Distinguish source implementation, automated local tests, CI evidence, live deployment evidence, and human-reviewed outcomes. Do not present one category as another.
