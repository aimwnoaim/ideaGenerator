#!/usr/bin/env sh
set -eu
IMAGE_TAG="$(git rev-parse HEAD)" python scripts/render_k8s.py
kubectl wait --for=jsonpath='{.status.phase}'=Running pod -l app=ollama -n idea-validator --timeout=300s
kubectl apply -f .tmp/k8s/jobs/model-import.yaml
kubectl wait --for=condition=complete job/ollama-model-import -n idea-validator --timeout=2h
