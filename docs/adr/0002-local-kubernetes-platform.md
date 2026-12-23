# 0002. Local Kubernetes platform

Accepted, 2026-12-22

## Context

The factory runs on one Mac. Docker Compose would be smaller, but Kubernetes and Terraform are part of what this repo is meant to show.

## Decision

- One k3d cluster in Docker Desktop, installed only through Terraform and Helm.
- One PostgreSQL server run by CloudNativePG, with separate databases and logins for Temporal, LiteLLM and Phoenix.
- LiteLLM is the only way to a model. Each agent has a route and a key for that route alone, so changing a model does not touch the agents.
- Ollama runs outside the cluster, because containers on macOS cannot use the GPU.
- Phoenix stores traces for 7 days. Prompts and answers are not stored by default.

## Consequences

- The stack needs about 3 GB of memory on top of the models.
- Temporal has no login and no TLS locally. That is acceptable only because every port is bound to loopback.
