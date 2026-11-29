#!/usr/bin/env sh
set -eu
namespace="${KUBE_NAMESPACE:-idea-validator}"
external_url="${NETPOL_TEST_URL:-https://example.com}"
cleanup() { kubectl delete pod netpol-non-m5 netpol-m5 -n "$namespace" --ignore-not-found=true --wait=false >/dev/null 2>&1 || true; }
trap cleanup EXIT
kubectl run netpol-non-m5 -n "$namespace" --image=curlimages/curl:8.12.1 --restart=Never \
  --labels=app=non-m5 --command -- sleep 1800 >/dev/null
kubectl run netpol-m5 -n "$namespace" --image=curlimages/curl:8.12.1 --restart=Never \
  --labels=app=m5 --command -- sleep 1800 >/dev/null
kubectl wait --for=condition=Ready pod/netpol-non-m5 pod/netpol-m5 -n "$namespace" --timeout=90s
if kubectl exec -n "$namespace" netpol-non-m5 -- curl -fsS --connect-timeout 4 "$external_url" >/dev/null; then
  echo 'FAIL: non-M5 pod reached the public network' >&2; exit 1
fi
kubectl exec -n "$namespace" netpol-m5 -- curl -fsS --connect-timeout 10 "$external_url" >/dev/null
echo 'PASS: external egress is blocked for non-M5 and allowed for M5.'
