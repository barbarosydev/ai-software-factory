#!/usr/bin/env bash
# Run the Python application tests in factory/ with the locked dependencies.
# Usage: scripts/test.sh [pytest arguments]      (task test)
set -euo pipefail

# shellcheck source=scripts/lib/common.sh
source "$(dirname "$0")/lib/common.sh"
require_cmd uv

uv run --directory "$REPO_ROOT/factory" --locked pytest -q "$@"
