# 0006. How the agents run in Temporal

Accepted, 2026-12-22

## Context

One build is a chain of slow model requests on a laptop. In the first version each agent run was one long activity, with its own heartbeat code and a copy of the loop for local builds. A crash in the last request repeated all of them. The developer agent had tools to read and write files.

## Decision

- **One workflow.** `BuildSite` runs the PM agent, then up to three rounds of developer agent, browser checks and reviewer agent. Local builds and, later, GitHub issues use the same one.
- **Durable model requests.** The PM and developer agents carry Pydantic AI's `TemporalDurability`. The agent loop runs in the workflow and each model request is its own activity with a timeout, a heartbeat and retries.
- **The review is one activity.** The reviewer agent needs two full-page screenshots. Inside the workflow they would be stored in the history with every request, close to Temporal's 2 MB limit. So the activity reads them from disk and runs the agent there. A review is one or two requests, so little is repeated after a crash.
- **Agents return files, they do not write them.** The developer's output is a `SiteBundle`. An output validator checks its structure as plain text and sends mistakes back in the same conversation. The `check_site` activity writes the files through `SiteSandbox` and starts the browser. After the last try the validator lets the site through, so the next round starts fresh with the browser's findings.
- **Routes, not keys.** An agent names its LiteLLM route. The worker turns the name into a model with the key from its environment, so Temporal stores only the name.
- **The command brings its worker.** `task build` runs the worker in its own process.

## Consequences

- If `task build` is stopped, its workflow stays open for up to an hour, and the next `task build` picks it up where it stopped. End it with `temporal workflow terminate` if it is not wanted.
- Output validators run inside the workflow, so they must stay free of I/O.
- One activity runs at a time, because two loaded models or a model and a browser do not fit well in 36 GB. Two builds at once wait for each other.
