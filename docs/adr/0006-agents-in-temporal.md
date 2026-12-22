# 0006. How the agents run in Temporal

Accepted, 2026-12-22

## Context

One build is a chain of slow model requests on a laptop. In the first version each agent run was one long activity, with its own heartbeat code and a copy of the loop for local builds. A crash in the last request repeated all of them. The developer agent had tools to read and write files.

## Decision

- **One workflow.** `BuildSite` runs the PM agent, then up to three rounds of developer agent, browser checks and reviewer agent. Local builds and, later, GitHub issues use the same one.
- **Durable model requests.** The PM and developer agents carry Pydantic AI's `TemporalDurability`. The agent loop runs in the workflow and each model request is its own activity with a timeout, a heartbeat and retries.
- **The review is one activity.** The reviewer agent needs two full-page screenshots. Inside the workflow they would be stored in the history with every request, close to Temporal's 2 MB limit. So the activity reads them from disk and runs the agent there. A review is one or two requests, so little is repeated after a crash.
- **A page template owns what every site shares.** The document head, header, menu, headings, footer, base styles, menu script and readable colors come from Jinja2 templates in `sites/template/`. The developer agent writes the content of each section, one drawing and a few extra styles. When it wrote whole pages, both test sites failed the browser checks three times on exactly these shared parts.
- **Agents return content, they do not write files.** The developer's output is a `SiteContent`. An output validator checks it as plain text and sends mistakes back in the same conversation. The `check_site` activity writes the files through `SiteSandbox` and starts the browser. After the last try the validator lets the site through, so the next round starts fresh with the browser's findings.
- **Answers follow a JSON schema, without a thinking phase.** Ollama enforces the schema while the model writes. In a test on the Mac, `gemma4:12b` lost sections or sent broken JSON in all builds that used a tool call, and answered 6 of 6 requests well this way.
- **An unusable answer costs one round.** When the developer agent is cut off or never valid, the workflow starts the next round instead of ending the build. The agent runs at temperature 1.0, because at 0.1 it repeated itself until the token limit.
- **Only Temporal retries.** Retries in the OpenAI client and LiteLLM are off for the agents. With three layers one bad request became 27 model calls.
- **Prompts are files.** Each agent has `prompt.md` and a Jinja2 template `task.md.j2`, so no prompt is put together in Python.
- **Routes, not keys.** An agent names its LiteLLM route. The worker turns the name into a model with the key from its environment, so Temporal stores only the name.
- **The command brings its worker.** `task build` runs the worker in its own process.

## Consequences

- If `task build` is stopped, its workflow stays open for up to an hour, and the next `task build` picks it up where it stopped. End it with `temporal workflow terminate` if it is not wanted.
- Output validators run inside the workflow, so they must stay free of I/O.
- One activity runs at a time, because two loaded models or a model and a browser do not fit well in 36 GB. Two builds at once wait for each other.
