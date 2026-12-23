---
name: debug-stack
description: Diagnose a failing ai-software-factory stack. Use when task doctor or task up fails, a pod is not ready, or LiteLLM, Temporal, Postgres or Ollama does not answer.
---

# Debug the stack

Work from evidence, read-only, until you can name the cause. Propose the fix; do not apply it without asking.

1. Run `task doctor -- --json` (or `task doctor -- --json --only <prereqs|cluster|postgres|litellm|temporal|observability|factory|state>` to isolate one subsystem in seconds). Take the first FAIL; later failures are often caused by it.
2. Find the component's pods: `task kube -- get pods -n ai-platform -o wide`.
3. For a pod that is not ready, read in this order and stop when the cause is clear:
   - `task kube -- describe pod <pod> -n ai-platform` (events at the bottom: image pull, scheduling, probes)
   - `task kube -- logs <pod> -n ai-platform --all-containers --tail=200`
   - `task kube -- logs <pod> -n ai-platform --previous` when it restarted
   - `task kube -- get events -n ai-platform --sort-by=.lastTimestamp`
4. Known causes on this Mac (also in `docs/runbook.md`, "Troubleshooting on this Mac"):
   - Image pull errors with `image access restricted`: Docker Desktop is signed in to an organization whose registry rules block the image (`task doctor:prereqs` warns on `docker-signin`). Ask the user to sign out of Docker Desktop; do not swap images to work around it without asking.
   - Other image pull errors: a proxy variable came back (`task doctor:prereqs` warns). Docker Desktop's "system" proxy and the macOS PAC proxy were checked and are harmless.
   - Pods cannot resolve `host.k3d.internal` right after a resume: normal for about 90 s; `task up` waits for it. Only a failure after that wait is a real problem.
   - LiteLLM cannot reach models: Ollama not running on the Mac, a model missing (`ollama list`), or Ollama kept an old proxy (`task stop:ollama`, then `task up`). Note that `gemma4` models spend their first tokens in `thinking`, so probes with `max_tokens: 16` return empty `content`; use `max_tokens: 128`.
   - Temporal schema jobs or host gRPC: the chart runs with `useHelmHooks: false` and `createDatabase: false` (since CloudNativePG pre-creates `temporal` and `temporal_visibility` for the non-superuser `temporal` role). Completed Temporal setup Jobs expire after `schema.ttlSecondsAfterFinished: 86400` (24h) and LiteLLM's after `300`/`600` s, so `0` Jobs in `ai-platform` on a cluster older than 24h is normal as long as `temporal operator namespace describe --namespace default --address localhost:7233` succeeds. If `localhost:7233` does not answer on the Mac, verify `svc/temporal-frontend` is `type: LoadBalancer` and the `svclb-temporal-frontend-*` pod in `kube-system` is Ready. Raw HTTP/2 gRPC calls to `localhost:7233` must include a `grpc-timeout` header.
   - Postgres: check the CloudNativePG `Cluster` status with `task kube -- get cluster -n ai-platform`.
   - `the stack is busy`: mutating task scripts (`task up`, `task down`, `task apply`, `task stop:cluster`, `task clean`) take an atomic directory lock at `$STACK_HOME/.stack.lock` (`scripts/lib/common.sh`). Wait for the active holder PID named in the message to finish; if the process died, the next run automatically reclaims the stale lock.
5. Report: the failing check, the evidence (one or two log lines, never Secret values), the cause, and the fix as a Terraform change or a task command. Then run `task doctor` again after the fix is applied.

Never print Secret values, never use the global kubeconfig, never fix by hand with kubectl apply or helm.
