# M10 fine-tuning workflow

1. Export a public KB snapshot, then draft rows: `python jobs/finetune/build_dataset.py --snapshot eval/snapshots/cards.jsonl`. This requires the larger local Ollama model and at least 50 eligible ideas.
2. Open `eval/finetune/drafts.jsonl`, inspect and correct rows, set `checked: true`, and record `reviewer`. At least 60 checked rows are required and form the evaluation set; checked rows must never train the model. Keep labelled verdict idea IDs in `eval/labelled/excluded_idea_ids.txt`.
3. Validate checked rows: `python jobs/finetune/review_dataset.py eval/finetune/drafts.jsonl --reviewer <your-name>`.
4. On Colab/Kaggle, upload the repo and reviewed JSONL, install `jobs/finetune/requirements.txt`, then run `python jobs/finetune/train.py --data eval/finetune/drafts.jsonl`. Rank, learning rate, epochs, batch and quantization are in `config/finetune.yaml`.
5. Publish `artifacts/gguf/scorer-q4_k_m.gguf` as a versioned release asset. Do not commit weights. Import it to the cluster per `docs/progress.md` HUMAN STEPS.
6. With the local scorer and fallback models loaded, run `python jobs/finetune/compare.py --review eval/finetune/drafts.jsonl --base qwen2.5:3b --fine scorer-ft --fallback qwen2.5:7b`. The cost metric uses `GPU_USD_PER_HOUR`; configure the actual provider rate.

Candidate labels are model drafts, not human truth. No training run or comparison result is committed until real reviewed examples and model measurements exist.
