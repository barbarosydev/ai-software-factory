#!/usr/bin/env bash
# shellcheck disable=SC2016  # test commands stay unexpanded on purpose
# Tests for the Claude Code hooks in .claude/hooks/. Each case feeds the hook the
# same JSON that Claude Code sends and checks the exit code: 2 = blocked, 0 = allowed.
# Usage: scripts/tests/hooks/run.sh      (task ci runs it through scripts/lint.sh)
# Needs: python3 (kube-guard.py is Python), jq, git. Python helper tests live in scripts/tests/python/. Changes nothing outside a temporary directory.
set -euo pipefail

# shellcheck source=scripts/lib/common.sh
source "$(dirname "$0")/../../lib/common.sh"
require_cmd jq git python3
# Under pre-commit, git exports GIT_DIR and GIT_INDEX_FILE. With those set, the
# `git init` below would re-initialise the real repository (and mark it bare) instead
# of the temporary one, so drop every repository-local git variable first.
# shellcheck disable=SC2046
unset $(git rev-parse --local-env-vars)
HOOKS="$REPO_ROOT/.claude/hooks"
failed=0

# expect HOOK EXIT_CODE PROJECT_DIR COMMAND
expect() {
  local hook="$1" want="$2" dir="$3" cmd="$4" got=0
  jq -cn --arg c "$cmd" '{tool_input: {command: $c}}' \
    | CLAUDE_PROJECT_DIR="$dir" "$HOOKS/$hook" >/dev/null 2>&1 || got=$?
  if [[ "$got" == "$want" ]]; then
    printf '%sPASS%s  %-16s %s\n' "$C_GREEN" "$C_RESET" "$hook" "$cmd"
  else
    printf '%sFAIL%s  %-16s %s (exit %s, want %s)\n' "$C_RED" "$C_RESET" "$hook" "$cmd" "$got" "$want"
    failed=1
  fi
}

# --- kube-guard.py: project kubeconfig only, no state or secret reads ----------
k=kube-guard.py
expect $k 0 "$REPO_ROOT" 'task kube -- get pods -A'
expect $k 0 "$REPO_ROOT" 'kubectl --kubeconfig .kube/config get pods'
expect $k 0 "$REPO_ROOT" 'git status && terraform -chdir=infra/terraform/environments/local plan'
expect $k 0 "$REPO_ROOT" 'echo "$(date)"'
expect $k 2 "$REPO_ROOT" 'kubectl get pods'
expect $k 2 "$REPO_ROOT" 'echo hi && kubectl get ns'
expect $k 2 "$REPO_ROOT" 'kubectl --kubeconfig ~/.kube/config get ns'
expect $k 2 "$REPO_ROOT" 'kubectl --kubeconfig .kube/config --context other-cluster get ns'
expect $k 2 "$REPO_ROOT" 'helm list -A'
expect $k 2 "$REPO_ROOT" 'kubectx'
expect $k 2 "$REPO_ROOT" 'kubectl --kubeconfig .kube/config config use-context other'
expect $k 2 "$REPO_ROOT" 'KUBE_CONFIG_PATH=~/.kube/config terraform plan'
expect $k 2 "$REPO_ROOT" 'terraform -chdir=infra/terraform/environments/local state list'
expect $k 2 "$REPO_ROOT" 'task kube -- get secret db -o yaml'
expect $k 2 "$REPO_ROOT" 'task kube -- get -n ai-platform secret db -o yaml'
expect $k 2 "$REPO_ROOT" 'task kube -- get secret/db --template={{.data}}'
expect $k 2 "$REPO_ROOT" 'cat infra/terraform/environments/local/terraform.tfstate'
expect $k 2 "$REPO_ROOT" 'python3 -c "open(\"infra/terraform/environments/local/terraform.tfstate\")"'
expect $k 2 "$REPO_ROOT" 'grep token .env'
expect $k 0 "$REPO_ROOT" 'cat .env.example'
expect $k 0 "$REPO_ROOT" 'temporal operator cluster health --address localhost:7233'
expect $k 0 "$REPO_ROOT" 'temporal workflow list --address temporal.localhost:7233'
expect $k 2 "$REPO_ROOT" 'temporal server start-dev'
expect $k 2 "$REPO_ROOT" 'temporal workflow list --address prod.tmprl.cloud:7233'
expect $k 2 "$REPO_ROOT" 'TEMPORAL_ADDRESS=prod.tmprl.cloud:7233 temporal workflow list'
# Nested commands
expect $k 2 "$REPO_ROOT" 'bash -c "kubectl get pods"'
expect $k 2 "$REPO_ROOT" 'eval kubectl get ns'
expect $k 2 "$REPO_ROOT" 'echo $(kubectl get ns)'
expect $k 2 "$REPO_ROOT" 'echo `cat .kube/config`'

# --- branch-guard.sh: no commit or push on main ---------------------------------
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
git -C "$tmp" init -q -b main
git -C "$tmp" -c user.name=t -c user.email=t@example.invalid commit -q --allow-empty -m init
b=branch-guard.sh
expect $b 2 "$tmp" 'git commit -m "change"'
expect $b 2 "$tmp" 'git push'
expect $b 0 "$tmp" 'git status -sb'
expect $b 0 "$tmp" 'git switch -c feature'
git -C "$tmp" switch -q -c feature
expect $b 0 "$tmp" 'git commit -m "change"'
expect $b 0 "$tmp" 'git push -u origin feature'
expect $b 2 "$tmp" 'git push origin main'
expect $b 2 "$tmp" 'git push origin HEAD:main'

# A worktree session: the project directory is on main, the command runs in a
# worktree on its own branch (and the reverse). The hook follows the command's cwd.
# expect_cwd EXIT_CODE PROJECT_DIR CWD COMMAND
expect_cwd() {
  local want="$1" dir="$2" cwd="$3" cmd="$4" got=0
  jq -cn --arg c "$cmd" --arg d "$cwd" '{cwd: $d, tool_input: {command: $c}}' \
    | CLAUDE_PROJECT_DIR="$dir" "$HOOKS/$b" >/dev/null 2>&1 || got=$?
  if [[ "$got" == "$want" ]]; then
    printf '%sPASS%s  %-16s %s (cwd %s)\n' "$C_GREEN" "$C_RESET" "$b" "$cmd" "$(basename "$cwd")"
  else
    printf '%sFAIL%s  %-16s %s (cwd %s, exit %s, want %s)\n' "$C_RED" "$C_RESET" "$b" "$cmd" "$(basename "$cwd")" "$got" "$want"
    failed=1
  fi
}
git -C "$tmp" switch -q main
git -C "$tmp" worktree add -q "$tmp/wt-feature" -b wt-feature
expect_cwd 0 "$tmp" "$tmp/wt-feature" 'git commit -m "change"'
expect_cwd 0 "$tmp" "$tmp/wt-feature" 'git push -u origin wt-feature'
expect_cwd 2 "$tmp" "$tmp/wt-feature" 'git push origin main'
expect_cwd 2 "$tmp/wt-feature" "$tmp" 'git commit -m "change"'
expect_cwd 2 "$tmp" "$tmp/does-not-exist" 'git commit -m "change"'

# --- agent-guard.sh: the read-only agents cannot change anything ---------------
# expect_agent EXIT_CODE AGENT_TYPE COMMAND   (AGENT_TYPE "" = main conversation)
a="agent-guard.sh"
expect_agent() {
  local want="$1" agent="$2" cmd="$3" got=0
  jq -cn --arg c "$cmd" --arg a "$agent" '{tool_input: {command: $c}} + (if $a == "" then {} else {agent_type: $a} end)' \
    | CLAUDE_PROJECT_DIR="$REPO_ROOT" "$HOOKS/$a" >/dev/null 2>&1 || got=$?
  if [[ "$got" == "$want" ]]; then
    printf '%sPASS%s  %-16s %s: %s\n' "$C_GREEN" "$C_RESET" "$a" "${agent:-main}" "$cmd"
  else
    printf '%sFAIL%s  %-16s %s: %s (exit %s, want %s)\n' "$C_RED" "$C_RESET" "$a" "${agent:-main}" "$cmd" "$got" "$want"
    failed=1
  fi
}
expect_agent 0 "" 'task apply'
expect_agent 0 general-purpose 'git commit -m "change"'
expect_agent 0 platform-verifier 'task ci'
expect_agent 0 platform-verifier 'task plan'
expect_agent 0 platform-verifier 'task doctor -- --json'
expect_agent 0 platform-verifier 'git status -sb && git diff --stat'
expect_agent 0 k8s-troubleshooter 'task kube -- get pods -A'
expect_agent 0 k8s-troubleshooter 'task kube -- logs deploy/litellm -n ai-platform --tail=50'
expect_agent 0 terraform-reviewer 'terraform -chdir=infra/terraform/environments/local validate'
expect_agent 0 version-security-auditor 'docker buildx imagetools inspect busybox:1.37.0'
expect_agent 2 platform-verifier 'task apply'
expect_agent 2 platform-verifier 'task up'
expect_agent 2 platform-verifier 'task clean:all -- --keep-models'
expect_agent 2 platform-verifier 'git commit -m "change"'
expect_agent 2 platform-verifier 'git status && git push'
expect_agent 2 platform-verifier 'gh pr merge 12 --merge'
expect_agent 2 k8s-troubleshooter 'task kube -- delete pod litellm-0 -n ai-platform'
expect_agent 2 k8s-troubleshooter 'task kube -- -n ai-platform rollout restart deploy/litellm'
expect_agent 2 k8s-troubleshooter 'task kube -- exec -n ai-platform litellm-0 -- env'
expect_agent 2 terraform-reviewer 'terraform -chdir=infra/terraform/environments/local apply -auto-approve'
expect_agent 2 terraform-reviewer 'sed -i "" s/a/b/ infra/terraform/environments/local/main.tf'
expect_agent 2 version-security-auditor 'rm -rf infra/terraform/environments/local/.terraform'
expect_agent 2 version-security-auditor 'ollama pull gemma4:27b'

# --- session-context.sh and common.sh in a git worktree -------------------------
# The session hook reports the worktree's own branch, and the scripts resolve one
# stack home (the main worktree) for the kubeconfig and Terraform state.
wt_check() {
  local name="$1" got="$2" want="$3"
  if [[ "$got" == "$want" ]]; then
    printf '%sPASS%s  %-16s %s\n' "$C_GREEN" "$C_RESET" worktree "$name"
  else
    printf '%sFAIL%s  %-16s %s (got %s, want %s)\n' "$C_RED" "$C_RESET" worktree "$name" "$got" "$want"
    failed=1
  fi
}
repo="$tmp/stack"
mkdir -p "$repo/scripts/lib" "$repo/infra/terraform/environments/local"
cp "$REPO_ROOT/scripts/lib/common.sh" "$repo/scripts/lib/common.sh"
: >"$repo/infra/terraform/environments/local/.keep"
git -C "$repo" init -q -b main
git -C "$repo" add -A
git -C "$repo" -c user.name=t -c user.email=t@example.invalid commit -q -m init
git -C "$repo" worktree add -q "$repo-wt" -b feature
repo="$(cd "$repo" && pwd -P)"
wt="$(cd "$repo-wt" && pwd -P)"
ctx="$(jq -cn --arg d "$wt" '{cwd: $d}' | CLAUDE_PROJECT_DIR="$repo" "$HOOKS/session-context.sh")"
wt_check "session-context reports the worktree branch" "$(grep -c 'branch feature' <<<"$ctx")" 1
wt_check "session-context names the stack home" "$(grep -c "live stack owned by $repo" <<<"$ctx")" 1
wt_check "session-context in the main checkout" \
  "$(jq -cn --arg d "$repo" '{cwd: $d}' | CLAUDE_PROJECT_DIR="$repo" "$HOOKS/session-context.sh" | grep -c 'git worktree')" 0
# shellcheck disable=SC2016  # expanded by the inner shell
wt_check "worktree scripts use the main checkout's stack" \
  "$(env -u STACK_HOME bash -c 'source "$1/scripts/lib/common.sh"; echo "$STACK_HOME|$KUBECONFIG|$TF_STATE_FILE"' _ "$wt")" \
  "$repo|$repo/.kube/config|$repo/infra/terraform/environments/local/terraform.tfstate"
# shellcheck disable=SC2016
wt_check "main checkout is its own stack home" \
  "$(env -u STACK_HOME bash -c 'source "$1/scripts/lib/common.sh"; echo "$STACK_HOME"' _ "$repo")" "$repo"
# shellcheck disable=SC2016
wt_check "STACK_HOME can be set explicitly" \
  "$(STACK_HOME=/somewhere/else bash -c 'source "$1/scripts/lib/common.sh"; echo "$KUBECONFIG"' _ "$wt")" "/somewhere/else/.kube/config"
expect $k 0 "$wt" "kubectl --kubeconfig $repo/.kube/config get pods"
expect $k 2 "$wt" "kubectl --kubeconfig ~/.kube/config get pods"

# --- secret-guard.sh: no key or token written into a file -----------------------
# The fake token is assembled at run time so this file itself passes gitleaks.
if command -v gitleaks >/dev/null 2>&1; then
  fake="ghp_$(openssl rand -hex 18)"
  for case in "2|token = \"$fake\"" "0|replicas = 1"; do
    want="${case%%|*}" content="${case#*|}" got=0
    jq -cn --arg c "$content" '{tool_input: {file_path: "x.tf", content: $c}}' \
      | "$HOOKS/secret-guard.sh" >/dev/null 2>&1 || got=$?
    if [[ "$got" == "$want" ]]; then
      printf '%sPASS%s  %-16s %s\n' "$C_GREEN" "$C_RESET" secret-guard.sh "write: ${content/$fake/ghp_<random>}"
    else
      printf '%sFAIL%s  %-16s write (exit %s, want %s)\n' "$C_RED" "$C_RESET" secret-guard.sh "$got" "$want"
      failed=1
    fi
  done

  # Edit (new_string), MultiEdit (edits[].new_string) and empty content
  for extra in \
    "2|edit|$(jq -cn --arg s "token = \"$fake\"" '{tool_input: {file_path: "x.tf", new_string: $s}}')" \
    "2|multiedit|$(jq -cn --arg s "token = \"$fake\"" '{tool_input: {file_path: "x.tf", edits: [{new_string: "ok = 1"}, {new_string: $s}]}}')" \
    "0|empty|$(jq -cn '{tool_input: {file_path: "x.tf"}}')"; do
    want="${extra%%|*}"; rest="${extra#*|}"
    label="${rest%%|*}"; payload="${rest#*|}"
    got=0
    "$HOOKS/secret-guard.sh" <<<"$payload" >/dev/null 2>&1 || got=$?
    if [[ "$got" == "$want" ]]; then
      printf '%sPASS%s  %-16s %s\n' "$C_GREEN" "$C_RESET" secret-guard.sh "$label"
    else
      printf '%sFAIL%s  %-16s %s (exit %s, want %s)\n' "$C_RED" "$C_RESET" secret-guard.sh "$label" "$got" "$want"
      failed=1
    fi
  done
fi

# --- terraform-fmt.sh: formats .tf, ignores non-.tf, surfaces syntax errors ---
fmt_dir="$tmp/fmt"
mkdir -p "$fmt_dir"
cat >"$fmt_dir/main.tf" <<'EOF'
variable   "x" {
type=string
}
EOF
cat >"$fmt_dir/README.md" <<'EOF'
<!-- BEGIN_TF_DOCS -->
stale
<!-- END_TF_DOCS -->
EOF
cat >"$fmt_dir/note.sh" <<'EOF'
x=1
EOF

jq -cn --arg f "$fmt_dir/main.tf" '{tool_input: {file_path: $f}}' | "$HOOKS/terraform-fmt.sh" >/dev/null 2>&1
wt_check "terraform-fmt formats .tf file" "$(grep -c '^  type = string$' "$fmt_dir/main.tf")" 1
if command -v terraform-docs >/dev/null 2>&1; then
  wt_check "terraform-fmt refreshes terraform-docs" "$(grep -c 'variable.*x\|n/a' "$fmt_dir/README.md")" 1
fi
jq -cn --arg f "$fmt_dir/note.sh" '{tool_input: {file_path: $f}}' | "$HOOKS/terraform-fmt.sh" >/dev/null 2>&1
wt_check "terraform-fmt ignores non-.tf file" "$(cat "$fmt_dir/note.sh")" "x=1"

cat >"$fmt_dir/bad.tf" <<'EOF'
variable "broken" {
EOF
bad_rc=0
bad_err="$(jq -cn --arg f "$fmt_dir/bad.tf" '{tool_input: {file_path: $f}}' | "$HOOKS/terraform-fmt.sh" 2>&1 >/dev/null)" || bad_rc=$?
wt_check "terraform-fmt exits 0 on syntax error" "$bad_rc" 0
wt_check "terraform-fmt prints syntax error to stderr" "$(grep -ci 'error\|unclosed' <<<"$bad_err" | awk '{print ($1 > 0) ? 1 : 0}')" 1

exit "$failed"
