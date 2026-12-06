# M13 labelled-set evaluation

`python -m jobs.evaluation.run` runs the deterministic M11 verdict engine against a human-labelled JSONL dataset, writes an accuracy/confusion-matrix report, and compares it with a reviewed baseline. Set `M11_URL` or pass `--m11-url` to call the running M11 service; without it, the same deterministic `services.verdict.engine.evaluate` function runs in-process.

## Dataset and baseline

The dataset path defaults to `eval/labelled/verdicts.jsonl`. Each line is one `LabeledVerdictCase` from `libs/schemas`, containing a unique `case_id`, a human-assigned `expected_verdict`, and a complete M11 `VerdictRequest`. Do not add generated or model-predicted labels as human labels. No labelled dataset is checked in until a human has reviewed it.

After the labelled set is reviewed and frozen, create the initial baseline:

```sh
python -m jobs.evaluation.run \
  --dataset eval/labelled/verdicts.jsonl \
  --baseline eval/baselines/verdict-baseline.json \
  --output eval/results/evaluation.json \
  --accept-new-baseline
```

Review the output and commit the baseline only after the labels and measured confusion matrix are verified. Normal runs omit `--accept-new-baseline`; they fail if the baseline is missing, if the dataset hash changed, if overall accuracy regressed, or if recall for any verdict class fell. When adding/relabeling cases, review a new baseline explicitly. The baseline contract verifies its sample count and accuracy against confusion-matrix totals. Reports include the dataset SHA-256 and all four verdict classes in the confusion matrix.

## Behavior checks

`scripts/check_eval.sh` runs M11 unit tests and recorded-response checks for invalid scorer JSON, tool timeout/retry, empty evidence/source and poisoned input, followed by the labelled-set evaluation command. It returns nonzero when labels/baseline are absent; this is intentional so nightly runs cannot claim an evaluation pass without reviewed data.

The Kubernetes job in `k8s/jobs/evaluation.yaml` uses the SHA-tagged M13 image, calls the in-cluster Verdict service, and prints the full report to its logs. Jenkins deletes/recreates and waits for this job on its nightly timer. Local runs write the report to `eval/results/evaluation.json` by default.
