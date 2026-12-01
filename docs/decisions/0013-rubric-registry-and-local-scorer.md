# Versioned rubrics and isolated local scorer

Status: Accepted. Human label calibration and fine-tuned model evaluation remain pending.

Context: Every six-dimension score must be reproducible, tied to a rubric version, and traceable to supplied KB evidence. The fine-tuned 1-3B scorer must remain separate from the larger fallback model.

Options: (1) keep prose in scorer prompts, (2) store unvalidated prompt text, (3) define all six versioned rubrics as Pydantic-validated YAML and keep prompt templates in a versioned registry.

Decision: Each rubric is `v2`, defines exactly six 0-5 anchors and one worked example at every level, lists deterministic/model feature inputs, and declares its output fields. The scorer loads the dimension file and rejects a mismatched version. `SCORER_MODE=base` is the deployment default and marks the 3B score model as not fine-tuned; `recorded` is the offline test mode, and `finetuned` selects the configured GGUF-derived Ollama model. The 3B/1.5B scorer is isolated on `scorer-model`; fallback requests use the larger Ollama service. M10 retries the preferred model once, then falls back once and records the switch to M13. It rejects outputs without real evidence IDs.

Why: Contract validation makes rubric drift visible, while independent model storage supports later GGUF import without mixing fallback weights. Measurements from code and local checks: 6 rubric files, 6 anchors and 6 example levels in each, 4 logical validator groups, 6 parallel dimension requests, and 3 total model attempts (2 preferred, 1 fallback). The suite exercises timeout retry/fallback and rubric contract validation; live latency and accuracy are not yet measurable because no local Ollama models are present.

Cost and limits: The CPU/GPU requests and PVC sizes are provisional, not measured `kubectl top` values. The model import needs a human-published GGUF and a model pull. Heuristic risk and competitor naming requires stronger calibrated M9 judgments; no dataset is human-checked yet.

AI use: Codex drafted the registry, scripts and integration tests. Rubric anchors/examples are calibration scaffolding, not human-validated labels.
