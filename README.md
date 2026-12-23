# ai-software-factory

Open a GitHub issue that asks for a website, and get back a pull request with the finished page, checked in a real browser. Four [Pydantic AI](https://ai.pydantic.dev) agents do the work on local models. [Temporal](https://temporal.io) runs and records each step, and everything runs on Kubernetes on one Mac, installed with Terraform. There is no cloud account and no model API key.

The websites, and the issues they came from, are public in [`ai-factory-websites`](https://github.com/barbarosydev/ai-factory-websites). They are test requests for fictional businesses.

## One request, start to finish

[Issue 42](https://github.com/barbarosydev/ai-factory-websites/issues/42) said only "I need a nice website for my business." The factory asked for the name, the sections and the business details. After the reply it took under 40 seconds to open [this pull request](https://github.com/barbarosydev/ai-factory-websites/pull/51):

![The page the factory built for the dog groomer Polly's Paws](docs/images/pollys-paws.png)

The build itself took 22 seconds. The developer agent has two bars in Temporal because its first answer contained an email address the customer never gave. The output validator caught it and sent it back to the model:

![Temporal timeline of the build: PM agent, developer agent twice, browser checks, reviewer agent, 22 seconds in total](docs/images/temporal-build.png)

## How it works

```mermaid
flowchart LR
  issue["GitHub issue"] --> pm["PM agent"]
  pm -- "unclear" --> question["Question on the issue"]
  pm -- "out of scope" --> rejected["Issue closed with the reason"]
  pm --> dev["Developer agent (new site)<br/>or editor agent (change)"]
  dev --> checks["Browser checks"]
  checks -- "findings, up to 3 attempts" --> dev
  checks --> rev["Reviewer agent"]
  rev --> pr["Pull request with<br/>screenshots and notes"]
  pr -- "a person approves" --> merge["Factory merges"]
```

Small local models make mistakes, so most of the design is about what they are not allowed to decide:

- **The model writes text, never HTML.** Agents fill typed Pydantic fields, and Jinja2 templates turn them into the page. When the model wrote HTML itself, builds kept failing on menus, contrast and phone width.
- **A change is a list of edits.** The editor agent names the texts to replace and code applies them, so a text it does not mention cannot change.
- **Browser checks are the gate, the reviewer is not.** As a gate, the reviewer agent approved pages with errors and rejected correct ones. It now lists each fact of the request next to what the page says, and code turns the differences into notes for the person who approves.
- **Every model request is its own Temporal activity.** Temporal records each finished request, so when the factory restarts, an issue build should not have to repeat them.
- **A person approves every page.** The factory merges only the exact version that was approved, once the checks are green.

The [decision records](docs/adr/README.md) have the measurements behind these choices, including what did not work.

## Results

`task eval -- builds` and `task eval -- reviews` run the agents on requests with known answers, with the real models. Results from 23 December 2026:

| Eval | Result |
| --- | --- |
| [Whole builds](factory/evals/builds.yaml), 25 runs | 24 correct. One page left out the word "concert" |
| [Reviews](factory/evals/reviews.yaml), 14 pages, three runs each | 42 of 42 correct. Nine of the pages have a planted mistake, five are fine |

The limits: single-page sites in one language, one layout, no photos. A model can still invent a detail, so the reviewer notes list prices the customer did not give, and a person has to read the page.

## The platform

| Part | What to look at |
| --- | --- |
| Agents | [Four agents](factory/src/factory/agents), each a folder with its code and prompt, with `gemma4:12b` and `gemma4:e4b` on Ollama |
| Workflows | [`BuildSite`](factory/src/factory/workflows/build_site.py) and [`HandleIssue`](factory/src/factory/workflows/handle_issue.py), tested ([1](factory/tests/test_build_site.py), [2](factory/tests/test_handle_issue.py)) on a local Temporal server with scripted model answers |
| Model gateway | [LiteLLM](infra/terraform/modules/litellm/README.md) with one key per route, so the developer agent's key does not work on the PM agent's route |
| Terraform | [One module per service](infra/terraform/modules/platform/README.md), each with tests. Secrets are write-only and never reach the state |
| Network | [Default-deny policies](infra/terraform/modules/network-policies/README.md). Nothing can connect to the factory pod |
| Tracing | OpenTelemetry traces of every agent run in Arize Phoenix |
| Policy as code | [Seven Conftest rules](infra/policy/README.md), such as images pinned by digest and read-only CI tokens |
| GitHub access | A [GitHub App](docs/github-app.md) that can write to the websites repo and nothing else |

[docs/architecture.md](docs/architecture.md) lists ports, versions and measured memory use.

## Run it

You need a Mac with Apple Silicon, Docker Desktop and Ollama. It was built on 36 GB of memory: the platform takes about 3 GB, the factory pod comes on top, and each model 9 to 10 GB while loaded. [docs/prerequisites.md](docs/prerequisites.md) has the setup. Before `task up`, pull both models and prepare the browser checks, steps 5 and 6 there.

```bash
brew bundle --no-upgrade
mise install
eval "$(mise activate zsh)"   # puts task on your PATH
task doctor:prereqs
task up
```

Build a page from a prompt:

```bash
task build -- "A page for a small bakery in Berlin-Wedding with opening hours and a menu"
```

To let the factory work on issues, set up the [GitHub App](docs/github-app.md) and run `task apply`. It then picks up every issue with the label `factory:ready`.

`task doctor` checks the whole stack, `task down` stops it and keeps the data, and `task --list` shows the rest. The [runbook](docs/runbook.md) covers operations and troubleshooting.

## Layout

| Path | What it holds |
| --- | --- |
| `factory/` | The Python application, its tests and its evals |
| `infra/` | Terraform modules, the k3d cluster, Conftest policies and smoke tests |
| `scripts/`, [Taskfile.yml](Taskfile.yml) | One script per `task` command |
| `docs/` | [Architecture](docs/architecture.md), [decisions](docs/adr/README.md), [runbook](docs/runbook.md), [secrets](docs/secrets.md) |
| `.claude/`, [AGENTS.md](AGENTS.md) | Rules and guard hooks for coding agents that work on this repo |

`task ci` runs the linters, type checks, Terraform module tests, policies, unit tests and a secret scan. pre-commit and GitHub Actions run the same script.

[MIT](LICENSE)
