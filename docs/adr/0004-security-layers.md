# 0004. Security layers

Accepted, 2026-12-22

## Context

Agents read text written by strangers, coding assistants work in this repo, and the Mac's own kubeconfig holds real AKS contexts.

## Decision

- **Agents:** no shell tool. File access is limited to one site folder, and links that leave it are refused. Text from GitHub is marked as untrusted. Child processes get an environment without secrets.
- **Secrets:** generated in the cluster or by Terraform as write-only values, so they never reach state. Details in [secrets.md](../secrets.md).
- **Network:** everything in `ai-platform` is denied by default, and each service may reach only what it needs.
- **Cluster access:** scripts, providers and hooks use the project kubeconfig only.
- **Repo:** gitleaks in pre-commit and CI, a read-only CI token, actions pinned by commit.

## Consequences

- One mistake is stopped by another layer.
- The local platform relies on loopback-only ports. A cloud environment needs logins and TLS before anything is exposed ([aks.md](../aks.md)).
