# 0005. Repo structure

Accepted, 2026-12-22

## Context

The first draft of this repo had Terraform, the cluster config, policies and tests side by side at the top, all prompts in one folder, and the wiring of the platform inside the local environment. An AKS environment would have copied that wiring.

## Decision

- Two halves: `factory/` is the application, `infra/` is what it runs on.
- One folder per agent holds its code, tools and prompt.
- Workflows and activities are separate folders, because workflow code must be deterministic. Pydantic AI turns model calls and agent tools into activities itself, so `activities/` holds only git, GitHub, the browser checks and the review ([ADR 0006](0006-agents-in-temporal.md)).
- Imports go one way, and a test checks it: workflows, then activities, then agents, then `sites/`. Shared modules such as `contracts.py` are open to all.
- The `platform` module combines the service modules and pins every version. An environment sets only what differs.
- A folder is created when it has content. Planned folders are listed in the README's phases, not added empty.

## Consequences

- Adding an agent means adding one folder.
- Every environment runs the same versions. Trying a new version in one environment first needs an override of that input.
