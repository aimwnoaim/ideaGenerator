# Version verdict caches by every decision input

Status: Accepted. The cache is implemented; hit-rate measurements require a running Redis deployment.

Context: Repeated validations can reuse a prior result only while its underlying profile and decision logic are unchanged. Rubric, prompt, engine and profile-weight changes must invalidate it.

Options: (1) cache by idea text only, (2) disable result caching, (3) hash the normalized idea and complete profile, then append explicit profile, rubric, prompt, engine and weight-config versions.

Decision: M1 hashes the normalized idea plus serialized profile and composes the key with `profile_version`, `rubrics@v2`, `scoring@v1`, `m11@v2` and `decision-config@v1`. M1 stores only successful verdicts for 15 minutes. A cache hit creates an owned run with a fresh run id and matching completion event, then maps the cached verdict to that run. Unit tests verify that profile, rubric, prompt, engine and profile-weight changes produce distinct keys.

Fine-tuning and human-label workflow: training candidates are generated from a public snapshot, partitioned by a stable idea hash into 80/20 draft train/validation splits, and excluded by idea ID when an idea enters the labelled verdict set. Human-checked scorer rows are held out of training and become the comparison evaluation set. Verdict tuning searches only after >=40 human-labelled cases exist, reserves ideas for a held-out set, and rejects candidates that lower held-out accuracy. Structural measurements: six score dimensions per idea, six rubric levels per dimension, 40 minimum labelled cases, and 60 minimum human-checked scorer rows. No runtime metrics or labelling outcomes exist yet.

Cost and limits: Version changes must also be reflected in the Kubernetes ConfigMap after tuning. The current risk and competitor feature extraction is heuristic pending human calibration. Cache hit/miss counters, profile effects and tuning matrices require live Redis, model and labelled-set runs.

AI use: Codex drafted the cache, data and tuning code. Human reviewers must create and resolve the labels; the scripts stop if the required labels are missing.
