#!/usr/bin/env bash
# Build the container image of the factory and put it into the local cluster.
# Usage: scripts/factory-image.sh name    print the image name for the files as they are now
#        scripts/factory-image.sh load    build it and import it into the cluster, unless it is there
# The tag is a hash of the files that go into the image. A change gives a new name, so Terraform
# replaces the pod, and the same files always give the same name.
set -euo pipefail

# shellcheck source=scripts/lib/common.sh
source "$(dirname "$0")/lib/common.sh"
require_cmd git

cd "$REPO_ROOT/factory"
inputs="$(git ls-files --cached --others --exclude-standard -- Dockerfile .dockerignore pyproject.toml uv.lock src)"
hash="$(while IFS= read -r file; do
  if [[ -f "$file" ]]; then printf '%s %s\n' "$file" "$(git hash-object "$file")"; fi
done <<<"$inputs" | git hash-object --stdin)"
image="ai-software-factory:${hash:0:12}"

case "${1:-}" in
  name)
    echo "$image"
    ;;
  load)
    require_cmd docker k3d
    node="k3d-$CLUSTER_NAME-server-0"
    if docker exec "$node" crictl inspecti -q "docker.io/library/$image" >/dev/null 2>&1; then
      info "image $image is in the cluster"
      exit 0
    fi
    if ! docker image inspect "$image" >/dev/null 2>&1; then
      info "building image $image (the first time downloads about 1 GB)"
      docker build --quiet --tag "$image" . >/dev/null
    fi
    info "importing image $image into the cluster"
    k3d image import "$image" --cluster "$CLUSTER_NAME" >/dev/null
    ;;
  *) die "usage: scripts/factory-image.sh <name|load>" ;;
esac
