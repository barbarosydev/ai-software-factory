# smoke tests

Each script prints one `PASS`, `WARN` or `FAIL` line per check (or JSON with `-- --json`), exits 0 only when nothing failed, and never reads or prints Secret values.

| Script | Task | What it checks |
| --- | --- | --- |
| `cluster.sh` | `task doctor -- --only cluster` | Cluster running, project kubeconfig holds only `k3d-ai-software-factory`, node Ready, Traefik answers on 8080, a pod reaches Ollama on the Mac, your own kubeconfig unchanged. `./infra/smoke/cluster.sh --lifecycle` first runs `task down` and `task up` and checks the same cluster came back |
| `postgres.sh` | `task doctor -- --only postgres` | CloudNativePG operator Ready, `ai-postgres-cluster` Ready, databases `temporal`, `temporal_visibility`, `litellm` and `phoenix` present, and `psql` login isolation (`temporal`, `litellm` and `phoenix` roles can log in to their own database(s) only) |
| `litellm.sh` | `task doctor -- --only litellm` | `ollama` ExternalName Service, `litellm` Deployment Ready, Admin UI on `http://litellm.localhost:8080/ui`, real chat completions for `pm-agent`, `dev-agent` and `review-agent` using each agent's virtual key, and cross-agent virtual key rejection |
| `temporal.sh` | `task doctor -- --only temporal` | Temporal `frontend`, `history`, `matching`, `worker` and `web` Deployments Ready, schema and namespace Jobs Complete (or reaped after their 24h TTL while the `default` namespace is active), `localhost:7233` gRPC `SERVING`, `default` namespace registered, a sample workflow started and completed from the Mac, and Web UI (`http://temporal.localhost:8080`) listing the completed workflow |
| `observability.sh` | `task doctor -- --only observability` | Arize Phoenix Deployment Ready, 7-day retention & no-auth env contract, UI & `/readyz` on `http://phoenix.localhost:8080`, real OTLP HTTP/protobuf parent+child span ingestion (`/v1/traces`), and REST API readback verifying trace/parent persistence in PostgreSQL |
| `factory.sh` | `task doctor -- --only factory` | Factory Deployment Ready, and its worker asks Temporal for workflows and activities. A warning when no GitHub App is set up |

`task doctor` (`scripts/doctor.sh`) runs `doctor:prereqs`, all six smoke suites above, and `state-check.sh` in order.
