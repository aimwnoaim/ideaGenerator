#!/usr/bin/env sh
set -eu
namespace="${KUBE_NAMESPACE:-idea-validator}"
deployment="${ROLLOUT_DEPLOYMENT:-gateway}"
container="${ROLLOUT_CONTAINER:-gateway}"
good_image="$(kubectl get deployment "$deployment" -n "$namespace" -o "jsonpath={.spec.template.spec.containers[?(@.name=='$container')].image}")"
kubectl set image "deployment/$deployment" "$container=ghcr.io/aimwnoaim/ideagenerator-gateway:bad-demo" -n "$namespace"
if kubectl rollout status "deployment/$deployment" -n "$namespace" --timeout=45s; then
  echo 'Bad image unexpectedly rolled out.' >&2; exit 1
fi
kubectl rollout undo "deployment/$deployment" -n "$namespace"
kubectl rollout status "deployment/$deployment" -n "$namespace" --timeout=180s
restored="$(kubectl get deployment "$deployment" -n "$namespace" -o "jsonpath={.spec.template.spec.containers[?(@.name=='$container')].image}")"
test "$restored" = "$good_image"
echo "PASS: failed rollout was rolled back to $restored"
