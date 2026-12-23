#!/usr/bin/env bash
# Start the application: build one website from a prompt, work on GitHub issues, or measure the agents.
# Usage: scripts/factory.sh build "<prompt>" [--slug <folder-name>]      (task build -- "<prompt>")
#        scripts/factory.sh run                                          (task run)
#        scripts/factory.sh eval builds|reviews [--only <name>]          (task eval -- builds)
# WEBSITES_REPO  checkout of ai-factory-websites with the browser checks (default: next to this repo)
# BUILDS_DIR     where the sites are written (default: builds/ in this checkout)
# GITHUB_APP_ENV file with the ids of the GitHub App, for run (default: ~/.config/ai-factory/env)
# Exit code of build: 0 when the site passed the checks, 1 when the build failed,
# 2 when the request was rejected or needs an answer first.
set -euo pipefail

# shellcheck source=scripts/lib/common.sh
source "$(dirname "$0")/lib/common.sh"
require_cmd uv kubectl base64

websites_repo="${WEBSITES_REPO:-$STACK_HOME/../ai-factory-websites}"
[[ -d "$websites_repo/sites" ]] || die "no checkout of ai-factory-websites at $websites_repo: clone it there or set WEBSITES_REPO"
# That repo pins the Node version its checks run on.
if command -v mise >/dev/null 2>&1; then
  eval "$(mise env -s bash -C "$websites_repo" 2>/dev/null || true)" # not installed there: use node from PATH
fi
require_cmd npx
[[ -d "$websites_repo/node_modules/@playwright/test" ]] \
  || die "the browser checks are not installed: run npm ci && npx playwright install chromium in $websites_repo"
[[ -f "$KUBECONFIG" ]] || die "no project kubeconfig at $KUBECONFIG yet: run task up"

# agent_key ROUTE: the LiteLLM key of a route, for the environment of this process only. Never printed.
agent_key() {
  local key
  key="$(kc get secret "litellm-$1-key" -n ai-platform -o jsonpath='{.data.api_key}' | base64 -d)"
  [[ -n "$key" ]] || die "secret litellm-$1-key is empty or missing: run task doctor"
  printf '%s' "$key"
}

FACTORY_PM_AGENT_KEY="$(agent_key pm-agent)"
FACTORY_DEV_AGENT_KEY="$(agent_key dev-agent)"
FACTORY_REVIEW_AGENT_KEY="$(agent_key review-agent)"
FACTORY_WEBSITES_REPO="$(cd "$websites_repo" && pwd)"
FACTORY_BUILDS_DIR="${BUILDS_DIR:-$REPO_ROOT/builds}"
export FACTORY_PM_AGENT_KEY FACTORY_DEV_AGENT_KEY FACTORY_REVIEW_AGENT_KEY
export FACTORY_WEBSITES_REPO FACTORY_BUILDS_DIR
export PYDANTIC_AI_NO_BANNER=1 PYDANTIC_AI_NO_VERSION_CHECK=1

if [[ "${1:-}" == "run" ]]; then
  require_cmd security
  app_env="${GITHUB_APP_ENV:-$HOME/.config/ai-factory/env}"
  # shellcheck source=/dev/null
  [[ -f "$app_env" ]] && source "$app_env"
  help="see docs/github-app.md"
  FACTORY_GITHUB_APP_ID="${GITHUB_APP_ID:?not set in $app_env: $help}"
  FACTORY_GITHUB_INSTALLATION_ID="${GITHUB_INSTALLATION_ID:?not set in $app_env: $help}"
  FACTORY_GITHUB_PRIVATE_KEY="$(security find-generic-password -s ai-factory-github-app-pem -w | base64 -d)" \
    || die "no private key ai-factory-github-app-pem in the Keychain: $help"
  export FACTORY_GITHUB_APP_ID FACTORY_GITHUB_INSTALLATION_ID FACTORY_GITHUB_PRIVATE_KEY
fi

if [[ "${1:-}" == "eval" ]]; then
  exec uv run --directory "$REPO_ROOT/factory" --locked python -m evals "${@:2}"
fi
exec uv run --project "$REPO_ROOT/factory" --locked python -m factory.cli "$@"
