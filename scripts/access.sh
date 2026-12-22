#!/usr/bin/env bash
# Show Web UIs, API endpoints, secret names, and copy-to-clipboard / curl helpers.
# Never prints secret values to stdout (Layer 4); --copy pipes directly to pbcopy.
#
# Usage:
#   scripts/access.sh                        (task access)
#   scripts/access.sh --copy <target>        (task access -- --copy master|pm-agent|dev-agent|review-agent)
#   scripts/access.sh --open [litellm|temporal|phoenix|all]
set -euo pipefail

# shellcheck source=scripts/lib/common.sh
source "$(dirname "$0")/lib/common.sh"

copy_target=""
open_target=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --copy)
      [[ $# -ge 2 ]] || die "usage: task access -- --copy <master|pm-agent|dev-agent|review-agent>"
      copy_target="$2"
      shift 2
      ;;
    --open)
      if [[ $# -ge 2 && "$2" != --* ]]; then
        open_target="$2"
        shift 2
      else
        open_target="all"
        shift
      fi
      ;;
    *)
      die "unknown argument: $1 (usage: task access [-- --copy <target> | --open [litellm|temporal|phoenix|all]])"
      ;;
  esac
done

if [[ -n "$open_target" ]]; then
  require_cmd open
  case "$open_target" in
    litellm) open "http://litellm.localhost:8080/ui" ;;
    temporal) open "http://temporal.localhost:8080/namespaces/default/workflows" ;;
    phoenix) open "http://phoenix.localhost:8080" ;;
    all)
      open "http://phoenix.localhost:8080"
      open "http://temporal.localhost:8080/namespaces/default/workflows"
      open "http://litellm.localhost:8080/ui"
      ;;
    *)
      die "unknown open target '$open_target': choose litellm, temporal, phoenix, or all"
      ;;
  esac
  info "opened $open_target UI in default browser"
  exit 0
fi

if [[ -n "$copy_target" ]]; then
  require_cmd kubectl pbcopy base64
  [[ -f "$KUBECONFIG" ]] || die "project kubeconfig not found at $KUBECONFIG: run task up first"

  case "$copy_target" in
    master)
      secret_name="litellm-masterkey"
      secret_key="masterkey"
      ;;
    pm-agent | dev-agent | review-agent)
      secret_name="litellm-${copy_target}-key"
      secret_key="api_key"
      ;;
    *)
      die "unknown copy target '$copy_target': choose master, pm-agent, dev-agent or review-agent"
      ;;
  esac

  val="$(kc get secret "$secret_name" -n ai-platform -o "jsonpath={.data.${secret_key}}" 2>/dev/null || true)"
  [[ -n "$val" ]] || die "secret $secret_name ($secret_key) not found in namespace ai-platform: run task up first"
  printf '%s' "$val" | base64 -d | pbcopy
  info "copied $secret_name ($secret_key) to the macOS clipboard (value not printed)"
  exit 0
fi

cat <<'EOF'
== Web UIs & Endpoints
  LiteLLM Admin UI:      http://litellm.localhost:8080/ui (Usage: /ui/usage/ | Logs: /ui/logs/)
    Username:            admin
    Password:            stored in Secret litellm-masterkey (key: masterkey)
  LiteLLM Swagger UI:    http://litellm.localhost:8080/
  LiteLLM OpenAI API:    http://litellm.localhost:8080/v1
  Temporal Web UI:       http://temporal.localhost:8080/namespaces/default/workflows
    Authentication:      none (open in local sandbox)
  Temporal Web UI API:   http://temporal.localhost:8080/api/v1/namespaces/default/workflows
  Temporal gRPC (Mac):   localhost:7233 (no TLS / no auth in local sandbox)
  Arize Phoenix UI:      http://phoenix.localhost:8080
    Authentication:      none (loopback-only local sandbox; 7-day retention policy)
  Arize Phoenix OTLP:    http://phoenix.localhost:8080/v1/traces (HTTP/protobuf)
  Ollama (host):         http://127.0.0.1:11434

== Open UIs in Browser
  task access -- --open all          # Opens Phoenix, Temporal, and LiteLLM UIs
  task access -- --open phoenix      # or temporal, litellm

== Kubernetes Secrets (namespace: ai-platform)
  Secret Name                        Key        Purpose
  ---------------------------------  ---------  ---------------------------------------------
  litellm-masterkey                  masterkey  LiteLLM Admin UI password & master API key
  litellm-pm-agent-key               api_key    Virtual key scoped to model route: pm-agent
  litellm-dev-agent-key              api_key    Virtual key scoped to model route: dev-agent
  litellm-review-agent-key           api_key    Virtual key scoped to model route: review-agent
  ai-postgres-litellm-credentials    password   PostgreSQL user 'litellm' (database: litellm)
  ai-postgres-temporal-credentials   password   PostgreSQL user 'temporal' (temporal DBs)
  ai-postgres-phoenix-credentials    password   PostgreSQL user 'phoenix' (database: phoenix)

== Copy a Key to Clipboard (nothing printed to terminal)
  task access -- --copy master       # Admin UI password / master key
  task access -- --copy pm-agent     # pm-agent virtual key (gemma4:12b)
  task access -- --copy dev-agent    # dev-agent virtual key (gemma4:e4b)
  task access -- --copy review-agent # review-agent virtual key (gemma4:e4b)

== Call LiteLLM API from your Mac
  task access -- --copy pm-agent
  curl -sS --noproxy '*' http://litellm.localhost:8080/v1/chat/completions \
    -H "Authorization: Bearer $(pbpaste)" \
    -H "Content-Type: application/json" \
    -d '{"model":"pm-agent","messages":[{"role":"user","content":"Hello!"}],"max_tokens":128}' \
    | jq -r '.choices[0].message.content'

== Use Temporal CLI & Web UI from your Mac
  temporal operator cluster health --address localhost:7233
  temporal operator namespace describe --namespace default --address localhost:7233
  temporal workflow list --address localhost:7233 --namespace default
EOF
