# ai-software-factory

An AI software factory that turns a GitHub issue into a tested website. Pydantic AI agents plan, build and review the site, Temporal keeps the work durable, and everything runs on Kubernetes, installed with Terraform. It uses local models only.

```mermaid
flowchart LR
  issue["Issue in<br/>ai-factory-websites"] --> wf
  subgraph repo["This repo"]
    subgraph app["factory/ (Python)"]
      wf["Temporal workflow"] --> pm["PM agent"] --> dev["Developer agent, or editor agent for a change"] --> checks["Browser checks"] --> rev["Reviewer agent (notes)"]
      checks -- "fix, up to 3 attempts" --> dev
    end
    subgraph k8s["Kubernetes (infra/)"]
      temporal["Temporal"]
      litellm["LiteLLM"]
      phoenix["Arize Phoenix"]
      pg[("PostgreSQL")]
    end
  end
  wf -.-> temporal
  pm & dev & rev -.-> litellm --> ollama["Ollama on the Mac"]
  rev --> pr["Pull request in<br/>ai-factory-websites"]
```

## Status

This repo replaces the first version, which had a Go control plane and is archived in [`ai-factory`](https://github.com/barbarosydev/ai-factory) and [`ai-factory-infra`](https://github.com/barbarosydev/ai-factory-infra).

| Phase | Content | State |
| --- | --- | --- |
| 1. Foundation | Kubernetes platform, typed contracts, file jail, site checks, prompts, CI | Built |
| 2. Local build | Three Pydantic AI agents in one Temporal workflow, from prompt to verified site | Built |
| 3. GitHub loop | Issues, clarifying questions, changes to a site, pull requests | Built |
| 4. In the cluster | The factory as a Kubernetes Deployment, evals for the agents | Built |
| 5. AKS | A second Terraform environment, see [docs/aks.md](docs/aks.md) | Planned |

## What to look at

| Topic | Where |
| --- | --- |
| Terraform | Modules with their own tests, combined by one [platform module](infra/terraform/modules/platform/README.md) that every environment calls, write-only secrets that never reach state, providers locked for three platforms |
| Kubernetes | Default-deny [network policies](infra/terraform/modules/network-policies/README.md), PostgreSQL run by an operator with one login per service, the [factory](infra/terraform/modules/factory/main.tf) as a pod without root or a writable file system, images pinned by digest |
| Agents | Four [Pydantic AI agents](factory/src/factory/agents) with typed outputs and output validators that send mistakes back to the model; the reviewer compares the request with the page, fact by fact, for the person who decides |
| Workflow | One [Temporal workflow](factory/src/factory/workflows/build_site.py) in which every model request survives a crash, [tested](factory/tests/test_build_site.py) on a real server and replayed |
| GitHub | [Issues](factory/src/factory/activities/issues.py) in, [pull requests](factory/src/factory/activities/pull_request.py) out, with labels as the only state and a GitHub App that can write to one repo ([why](docs/adr/0007-github-loop.md)) |
| Evals | [Requests with known answers](factory/evals) for whole builds and planted mistakes for the reviewer, run with `task eval` on the real models |
| Page template | [Jinja2 templates](factory/src/factory/sites/template) for all of the HTML, with colors [corrected](factory/src/factory/sites/color.py) to WCAG contrast; the model writes only plain texts |
| Python | Pydantic [contracts](factory/src/factory/contracts.py), a [file jail](factory/src/factory/sites/sandbox.py) for the agents, strict mypy |
| Policy as code | [Conftest rules](infra/policy/README.md) that turn the written rules into checks |
| Operations | `task doctor` checks the whole stack end to end; [runbook](docs/runbook.md) |

## Getting started

Set up the Mac once ([docs/prerequisites.md](docs/prerequisites.md)):

```bash
brew bundle --no-upgrade
mise install
pre-commit install
task doctor:prereqs
```

Then start the platform:

```bash
task up
task access -- --open all
```

Then build a website. The browser checks come from `ai-factory-websites`, cloned next to this repo and [prepared once](docs/prerequisites.md#6-browser-checks):

```bash
task build -- "A page for a small bakery in Berlin-Wedding with opening hours and a menu"
```

The command prints where the page is, what the checks and the reviewer said, and a link to follow the workflow. Traces are in Phoenix.

To work on the issues of `ai-factory-websites` instead, set up the [GitHub App](docs/github-app.md) once and run `task apply`. The factory then runs in the cluster and picks up every issue with the label `factory:ready`. Approve the pull request it opens, and it merges the site once the checks are green.

`task down` stops the platform and keeps the data. `task --list` shows every command.

This cluster uses the same ports as the one from `ai-factory-infra`, so run only one at a time: `task down` in one repo before `task up` in the other. Their data is separate.

## Layout

| Path | What it holds |
| --- | --- |
| `factory/` | The Python application. `src/factory/agents/` has one folder per agent, with its prompt; `src/factory/sites/` has the file jail and the site checks |
| `infra/terraform/` | `modules/` with one module per service and `platform` that combines them; `environments/` with one folder per environment |
| `infra/k3d/`, `infra/policy/`, `infra/smoke/` | The local cluster, the Conftest rules, and the checks against the live stack |
| `scripts/`, [Taskfile.yml](Taskfile.yml) | One script per task, with their tests |
| `docs/` | [Architecture](docs/architecture.md), [runbook](docs/runbook.md), [secrets](docs/secrets.md), [decisions](docs/adr/README.md) |
| `.claude/`, [AGENTS.md](AGENTS.md) | Rules, hooks and review roles for coding agents |

The reasons are in [ADR 0005](docs/adr/0005-repo-structure.md).

## Checks

`task ci` runs every linter, type check, Terraform module test, policy, unit test and a secret scan. pre-commit and GitHub Actions run the same script.
