# ai-software-factory

An AI software factory: Pydantic AI agents turn GitHub issues into verified static websites. This repo holds the Python agents and the Kubernetes platform they run on. The websites live in their own repo, `ai-factory-websites`.

## Architecture

- `factory/` is the only application. It is Python: Pydantic AI for the agents, Temporal for the workflow. See the README for what is built so far.
- `HandleIssue` turns one GitHub issue into a pull request, a question or a rejection. It runs `BuildSite`: PM agent, then up to three rounds of developer agent (editor agent for a change) and browser checks, then notes from the reviewer agent for the person who decides. Browser checks run as plain code, from `ai-factory-websites`: a checkout on the Mac, a pinned commit in the image.
- The k3d cluster `ai-software-factory` runs in Docker Desktop (`infra/k3d/config.yaml`). Terraform (`infra/terraform/environments/local`, which calls `infra/terraform/modules/platform`) installs PostgreSQL, LiteLLM, Temporal, Arize Phoenix and the factory itself in namespace `ai-platform`. `task apply` builds the image of the factory (`factory/Dockerfile`).
- Ollama runs natively on the Mac for the GPU. LiteLLM reaches it only through the `ollama` Service. Routes: pm-agent (PM and editor) on gemma4:12b, dev-agent on gemma4:e4b, review-agent on gemma4:12b.
- Decisions and their reasons: `docs/adr/`.

## Commands

Use `task` for everything. Logic lives in `scripts/`, never in the Taskfile.

| Command | Use |
| --- | --- |
| `task up` / `task down` | Start everything and run the doctor / stop it, data is kept |
| `task restart` | Down, then up |
| `task doctor` | Full health check (`-- --fast`, `-- --json`, `-- --only <suites>`) |
| `task doctor:prereqs` | Check the Mac before anything else |
| `task status` | Cluster, pods, memory use, loaded models and URLs |
| `task access` | UIs, secret names, `-- --copy <target>`, `-- --open <ui>` |
| `task logs -- <component>` | Logs of `litellm`, `temporal`, `phoenix`, `factory`, `postgres`, `ollama` or `cnpg` |
| `task plan` / `task apply` | Terraform plan or apply for the local environment; apply also builds and loads the image of the factory |
| `task kube -- <kubectl args>` | kubectl against the project cluster only |
| `task build -- "<prompt>"` | Build one website with the local models, into `builds/` (`--slug <name>`) |
| `task eval -- <builds\|reviews>` | Measure the agents on requests with known answers, with the real models (`--repeat <n>`, `--route <route>`) |
| `task test` | Tests of the Python application |
| `task lint` | All linters, type checks, Terraform module tests and policies |
| `task ci` | Lint, every test and gitleaks; must pass before every commit |
| `task state:check` | Check that Terraform state holds no secret values |
| `task stop:cluster` / `task stop:ollama` | Stop one part |
| `task clean` / `task clean:all` | Delete the cluster and its data / also caches and, if confirmed, models |

## Hard rules

1. Every cluster command uses the project kubeconfig `.kube/config`. The global kubeconfig holds real AKS contexts: never use it, never switch contexts. Use `task kube -- ...`.
2. All cluster changes go through Terraform. No `kubectl apply`, `kubectl edit` or `helm install` by hand.
3. Agents never get a shell or a file tool. They return content, the page template turns it into files, and `SiteSandbox` writes them inside one site folder.
4. Never read or print Terraform state, tfvars, `.env`, the kubeconfig or Kubernetes Secret values. Refer to secrets by name.
5. No secret in any file, log, prompt or Temporal payload. See `docs/secrets.md`.
6. Pin every version exactly (tools, charts, images, providers). Bump with the upgrade-version skill.
7. Scripts follow `.claude/rules/scripts.md`, Terraform follows `.claude/rules/terraform.md`, Python follows `.claude/rules/python.md`. Read the matching file before editing there.
8. Temporal workflow code stays deterministic: no clock, random or I/O calls.

## Review roles

A reviewer reports findings and never changes anything.

| Role | Use it | Checklist |
| --- | --- | --- |
| Terraform reviewer | After editing `infra/terraform/` | `.claude/agents/terraform-reviewer.md` |
| Platform verifier | Before opening a pull request | `.claude/agents/platform-verifier.md` |
| Version and security auditor | Around a version bump | `.claude/agents/version-security-auditor.md` |
| Kubernetes troubleshooter | When a pod or service does not answer | `.claude/agents/k8s-troubleshooter.md` |

## Workflow and definition of done

1. One branch and one pull request per task. Never commit on main, never merge your own pull request.
2. `task ci` passes.
3. If `infra/` or `scripts/` changed: `task apply`, then a second `task plan` shows no changes, and `task doctor` is green.
4. Docs or an ADR are updated when behaviour, a pin, a port or a command changed.
5. Git worktrees share one live stack (`STACK_HOME` in `scripts/lib/common.sh`); commands that change it take a lock.

Check "Troubleshooting on this Mac" in `docs/runbook.md` before debugging from scratch. Diagrams in docs are Mermaid.
