#!/usr/bin/env sh
set -eu
tag="${1:-$(git rev-parse HEAD)}"
if [ "${SKIP_BUILD:-0}" != "1" ]; then
  ./scripts/build_images.sh "$tag"
fi
modules="gateway profile orchestrator scouts tools kb analyst ideation validators scorer verdict critic agentops ui"
for module in $modules; do
  docker push "ghcr.io/aimwnoaim/ideagenerator-$module:$tag"
done
