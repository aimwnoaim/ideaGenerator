#!/usr/bin/env sh
set -eu
small_model="${1:-qwen2.5:3b}"
fallback_model="${2:-qwen2.5:7b}"
embedding_model="${3:-nomic-embed-text}"
docker compose exec scorer-model ollama pull "$small_model"
docker compose exec ollama ollama pull "$fallback_model"
docker compose exec ollama ollama pull "$embedding_model"
