# Secrets

No secret reaches git, Terraform state or a Claude conversation. Four layers enforce that:

| Layer | Control | Enforced by |
| --- | --- | --- |
| 1. Fewer secrets | No external API keys. CloudNativePG generates the PostgreSQL superuser Secret inside the cluster. Terraform generates the database user passwords (`temporal`, `litellm`, `phoenix`), the LiteLLM master key (`litellm-masterkey`) and the per-agent LiteLLM virtual keys (`litellm-pm-agent-key`, `litellm-dev-agent-key`, `litellm-review-agent-key`) ephemerally and writes them only to Kubernetes Secrets | `infra/terraform/modules/postgres/main.tf`, `infra/terraform/modules/litellm/main.tf` |
| 2. Out of state | Every Terraform-managed Kubernetes Secret uses `ephemeral "random_password"` and `kubernetes_secret_v1` `data_wo` with `data_wo_revision`, so `data` and `data_wo` are `null` in `terraform.tfstate`. An in-cluster bootstrap Job registers each agent's virtual key with LiteLLM directly from the cluster Secret | `infra/terraform/modules/postgres/main.tf`, `infra/terraform/modules/litellm/main.tf`, `infra/terraform/modules/factory/main.tf` |
| 3. Out of git | `.gitignore` covers state, tfvars, `.env` and `.kube/`. gitleaks runs in pre-commit (`task ci -- --staged`) and in CI (`task ci`, whole history). See [ADR 0004](adr/0004-security-layers.md) | `.gitignore`, `scripts/ci.sh` |
| 4. Out of AI context | Claude Code is denied from reading state, tfvars, `.env` and kubeconfigs; `kube-guard.py` blocks commands that print them or Secret values; `secret-guard.sh` blocks writing secrets into files | `.claude/settings.json`, `.claude/hooks/kube-guard.py`, `.claude/hooks/secret-guard.sh` |

`task doctor` (suite `state`, also `task state:check`) verifies layer 2 on every run: it prints only the number of secret-shaped values in `terraform.tfstate` plus resource addresses and attribute names, never a value.

AI-specific controls:

- **One virtual key per agent.** `pm-agent`, `dev-agent` and `review-agent` each hold their own virtual key in `litellm-<agent>-key`, scoped strictly to `models: ["<agent>"]` and a budget (`max_budget: 100`).
- **Prompt logging is controlled by one variable (metadata-only by default).** `litellm_store_prompts` defaults to `false` (`turn_off_message_logging: true`, `store_prompts_in_spend_logs: false`) with 7-day retention so neither Phoenix nor LiteLLM stores raw prompt/response text by default; see [ADR 0002](adr/0002-local-kubernetes-platform.md). Set `litellm_store_prompts = true` in `infra/terraform/modules/platform/variables.tf` (or toggle **Logs -> Settings** in the Admin UI) when debugging prompts locally.
- **The GitHub App key stays in the macOS Keychain** (`ai-factory-github-app-pem`). `task apply` passes it in an ephemeral variable to the write-only Secret `factory-github-app`, which only the pod of the factory reads; see [github-app.md](github-app.md).
- **Scripts print secret names, never values.**
- If a secret leaks, follow "A secret leaked" in the [runbook](runbook.md).
