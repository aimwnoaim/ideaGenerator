#!/usr/bin/env sh
set -eu
namespace="${KUBE_NAMESPACE:-idea-validator}"
mkdir -p eval/results
output="eval/results/resources-$(date -u +%Y%m%dT%H%M%SZ).txt"
{
  kubectl top pods -n "$namespace"
  printf '\n'
  kubectl top nodes
} | tee "$output"
printf 'Resource snapshot: %s\n' "$output"
