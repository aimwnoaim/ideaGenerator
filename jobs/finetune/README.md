# M10 fine-tuning

Phase 1 does not claim to provide trained weights or a labelled dataset. Add the 300 examples and 60 hand-checked labels in a later phase. Keep the split by idea and exclude the evaluation set from training. On Colab or Kaggle, train an open 1B-3B model with LoRA/QLoRA, merge and export GGUF, then serve it behind the scorer interface. Do not commit model weights; publish a release asset or registry artifact and record measured CPU/GPU resource use.

The local scoring service supports `SCORER_MODE=ollama`, `SCORER_MODEL` for the small scorer, and `OLLAMA_FALLBACK_MODEL` for an open 7B model behind the same Ollama service. Neither path uses a paid API.
