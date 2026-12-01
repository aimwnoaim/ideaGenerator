#!/usr/bin/env sh
set -eu
tag="$(git rev-parse HEAD)"
./scripts/build_images.sh "$tag"
for module in gateway profile orchestrator scouts tools kb analyst ideation validators scorer verdict critic agentops ui; do
  minikube image load "ghcr.io/aimwnoaim/ideagenerator-$module:$tag"
done
IMAGE_TAG="$tag" python scripts/render_k8s.py
kubectl apply -k .tmp/k8s
kubectl rollout status deployment/gateway -n idea-validator --timeout=300s
