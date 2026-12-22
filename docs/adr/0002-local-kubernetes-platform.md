# 0002. Local Kubernetes platform

Accepted, 2026-12-22

## Context

The factory runs on one Mac today and should move to a cloud cluster such as AKS later. Docker Compose would be smaller, but it would have to be replaced for that move, and Kubernetes and Terraform are part of what this repo is meant to show.

## Decision

- One k3d cluster in Docker Desktop, installed only through Terraform and Helm. The modules are carried over from `ai-factory-infra`.
- One PostgreSQL server run by CloudNativePG, with separate databases and logins for Temporal, LiteLLM and Phoenix.
- LiteLLM is the only way to a model. Each agent has a route and a key for that route alone, so changing a model or moving to a cloud model does not touch the agents.
- Ollama runs outside the cluster, because containers on macOS cannot use the GPU.
- Phoenix stores traces for 7 days. Prompts and answers are not stored by default.
- The cluster has a new name, `ai-software-factory`, so it cannot touch the first version's cluster or data.

## Consequences

- The stack needs about 3 GB of memory on top of the models.
- Both clusters publish ports 8080 and 7233, so only one can run at a time.
- Temporal has no login and no TLS locally. That is acceptable only because every port is bound to loopback.
