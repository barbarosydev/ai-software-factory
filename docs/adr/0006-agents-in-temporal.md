# 0006. How the agents run in Temporal

Accepted, 2026-12-22

## Context

One build is a chain of slow model requests on a laptop. In the first version each agent run was one long activity, with its own heartbeat code and a copy of the loop for local builds. A crash in the last request repeated all of them. The developer agent had tools to read and write files.

## Decision

- **One workflow.** `BuildSite` runs the PM agent, then up to three rounds of developer agent and browser checks, then the reviewer agent. Local builds and [GitHub issues](0007-github-loop.md) use the same one.
- **Durable model requests.** All agents carry Pydantic AI's `TemporalDurability`. The agent loop runs in the workflow and each model request is its own activity with a timeout, a heartbeat and retries.
- **The reviewer advises, code decides.** A build is verified when all browser checks pass. The notes of the reviewer agent are for the person who approves the site. As a gate, `gemma4:e4b` was wrong in both directions: it approved pages with a missing closing day and rejected three correct ones for an address that was there. 12 cases are too few to make it a gate again.
- **The reviewer compares, code finds.** The reviewer agent first got the texts and two screenshots and was asked for problems. In the first [evals](../../factory/evals/reviews.yaml), `gemma4:e4b` found 6 of 8 planted mistakes and `gemma4:12b` 7, but they complained about 3 and all 4 of the 4 correct pages: a "future" year, buttons that were fine, an address that was there. So the agent now lists each fact of the request next to what the page says, and code turns the differences into notes. It drops a difference when the fact is on the page word for word. Something the customer wants removed is only named by the agent, and code looks for it on the page, because the agent took a removal that was done for a missing fact in 2 of 3 runs. Prices that the customer did not give are found by code alone. Measured again, both models found all 8 mistakes. `gemma4:12b` had no wrong note, `gemma4:e4b` still had some on 2 of the 4 correct pages, so the reviewer uses `gemma4:12b`. The screenshots are gone, because the browser checks already cover layout and contrast, and no finding about a screenshot named a real problem.
- **The page template owns all of the HTML.** The developer agent writes plain texts into typed fields: paragraphs, items with a price, table rows, address, phone and email. Jinja2 templates in `sites/template/` turn them into the page, with escaping, readable colors and one of 16 [Lucide](https://lucide.dev) icons that the PM agent picks. We tried two other ways on the Mac first. Whole pages from the model failed the browser checks three times on the menu, contrast and phone width. HTML for each section, a drawing and extra styles still failed all four builds on heading order or a wide table, and long drawings ran into the token limit.
- **Agents return content, they do not write files.** The developer's output is a `SiteContent`. An output validator checks it and sends mistakes back in the same conversation. The `check_site` activity renders the page, writes the files through `SiteSandbox` and starts the browser. After the last try the validator lets everything but a missing section through, so the next round starts fresh with the browser's findings. The check rejects phone numbers and email addresses that the customer did not give, because an invented one could belong to somebody else. Missing prices are still invented, so the notes name every price that the customer did not give.
- **The editor lists the wishes first.** For a change, the editor agent names each thing the customer wants before it writes the edit. Without that list it left a cancelled workshop on the page in a real issue and in 6 of 6 evals. A removal may name the card or each of its texts, because the model does both.
- **Answers follow a JSON schema, without a thinking phase.** Ollama enforces the schema while the model writes. In a test on the Mac, `gemma4:12b` lost sections or sent broken JSON in all builds that used a tool call, and answered 6 of 6 requests well this way.
- **An unusable answer costs one round.** When the developer agent is cut off or never valid, the workflow starts the next round instead of ending the build. The agent runs at temperature 1.0, because at 0.1 it repeated itself until the token limit.
- **Only Temporal retries.** Retries in the OpenAI client and LiteLLM are off for the agents. With three layers one bad request became 27 model calls.
- **Prompts are files.** Each agent has `prompt.md` and a Jinja2 template `task.md.j2`, so no prompt is put together in Python.
- **Routes, not keys.** An agent names its LiteLLM route. The worker turns the name into a model with the key from its environment, so Temporal stores only the name.
- **The command brings its worker.** `task build` runs a worker in its own process, with a task queue of its own. Issues are worked on [in the cluster](0008-factory-in-the-cluster.md).

## Consequences

- If `task build` is stopped, its workflow stays open for up to an hour and then ends.
- Output validators run inside the workflow, so they must stay free of I/O.
- One activity runs at a time, because two loaded models or a model and a browser do not fit well in 36 GB. Two builds at once wait for each other.
- Every site has the same structure and layout. A new kind of content needs a new field and its HTML in `section.html.j2`.
