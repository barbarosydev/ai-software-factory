# 0003. One Python application with three agents

Accepted, 2026-12-22

## Context

The first version had a Go control plane and a Python agent worker. The types they shared were written twice, and so was the build loop: in Go for GitHub issues and in Python for local builds. A tester agent wrapped browser checks that are plain code, and the reviewer was told to approve whenever those checks passed.

## Decision

- Python only: Pydantic AI for the agents, the Temporal Python SDK for the workflow.
- One workflow for local builds and GitHub issues.
- Three agents: PM, developer and reviewer. Code runs the browser checks. The reviewer comments on the match to the request. A fourth agent, the editor, came with changes to existing sites ([ADR 0007](0007-github-loop.md)).
- Prompts ship inside the package. A missing prompt is an error.
- Agents read whole files. A file above the read limit is refused, never cut.

## Consequences

- One set of types, one test suite, one language to maintain.
- About 4,200 lines of working Go had to be replaced and proven again with real models.
