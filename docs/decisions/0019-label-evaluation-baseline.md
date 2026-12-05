# Fail the evaluation gate on unreviewed labels or metric regression

Status: Accepted. The evaluator, schema, and Kubernetes/Jenkins paths are implemented; no human-labelled dataset or committed baseline is available yet.

Context: M13 must run the actual deterministic M11 engine over human-labelled cases, report agreement and a confusion matrix, and fail when behavior regresses. A synthetic or model-generated label set would produce misleading evidence.

Options: (1) check in a fabricated/small baseline so nightly CI is green, (2) skip evaluation when data is missing, (3) require reviewed labels and an explicit baseline acceptance, then fail closed on missing/changed datasets or metric regressions.

Decision: Each JSONL row is a `LabeledVerdictCase` with a unique case ID, a human expected verdict, and an M11 request. The evaluator calls M11 (or the same deterministic engine in a local run), computes the four-class confusion matrix and accuracy, and compares it to a Pydantic baseline tied to the exact dataset SHA-256. It fails if accuracy falls or any class recall falls. Creating/replacing a baseline requires the explicit `--accept-new-baseline` flag. The Kubernetes Job and nightly Jenkins stage run this same evaluator; behavior tests remain separate and run on every CI suite.

Measured impact: Twelve Linux tests across evaluation, replay, and scorer behavior passed. Four evaluation-specific tests cover baseline creation, accuracy regression, per-class recall regression and dataset-hash mismatch. Ruff and mypy pass. There is no human-labelled data yet, so no real agreement/confusion result is available and `scripts/check_eval.sh` intentionally exits nonzero until the reviewed dataset and baseline are supplied.

AI use: Codex drafted the evaluator and deployment wiring. Humans must review the label set, confusion matrix, and baseline before accepting it; no test-generated cases are written to the shipped dataset.
