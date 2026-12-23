#!/usr/bin/env bash
# Smoke test for the factory: its Deployment runs, and its worker asks Temporal for work.
#
# Usage: infra/smoke/factory.sh [--json]      (task doctor -- --only factory)
# Exit code: 0 when no check failed.
set -euo pipefail

# shellcheck source=scripts/lib/common.sh
source "$(dirname "$0")/../../scripts/lib/common.sh"
require_cmd kubectl temporal jq

for arg in "$@"; do
  case "$arg" in
    --json) JSON_OUTPUT=1 ;;
    *) echo "unknown argument: $arg" >&2; exit 2 ;;
  esac
done

NS="ai-platform"
GRPC_ADDR="localhost:7233"
QUEUE="ai-software-factory" # ISSUES_QUEUE in factory/src/factory/worker.py

if ! kc get deployment factory -n "$NS" >/dev/null 2>&1; then
  check_warn "factory deployment" "not installed: set up the GitHub App (docs/github-app.md), then task apply"
  finish_checks
  exit
fi

available="$(kc get deployment factory -n "$NS" -o jsonpath='{.status.availableReplicas}' 2>/dev/null || true)" # empty: not available
if [[ "${available:-0}" -ge 1 ]]; then
  check_pass "factory deployment" "Ready in $NS"
else
  check_fail "factory deployment" "not Ready: task logs -- factory"
fi

pollers="$(temporal task-queue describe --address "$GRPC_ADDR" --task-queue "$QUEUE" -o json 2>/dev/null \
  | jq -r '[.pollers[]?.taskQueueType] | unique | join(",")' || true)" # no answer: reported below
if [[ "$pollers" == "activity,workflow" ]]; then
  check_pass "factory worker" "asks Temporal for work on the queue $QUEUE"
else
  check_fail "factory worker" "nobody works on the queue $QUEUE: task logs -- factory"
fi

finish_checks
