#!/usr/bin/env sh
set -eu
tag="${1:-$(git rev-parse HEAD)}"
if ! git diff --quiet || ! git diff --cached --quiet; then
  echo 'Commit or stash workspace changes before building commit-SHA images.' >&2
  exit 1
fi
modules="gateway profile orchestrator scouts tools kb analyst ideation validators scorer verdict critic agentops ui"
for module in $modules; do
  docker build -f "services/$module/Dockerfile" -t "ghcr.io/aimwnoaim/ideagenerator-$module:$tag" .
done
