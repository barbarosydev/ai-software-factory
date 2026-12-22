---
paths:
  - "factory/**"
---

# Python conventions

- Dependencies are managed with uv (`factory/pyproject.toml` and `factory/uv.lock`).
- Every type that crosses a workflow or agent boundary is a Pydantic model in `factory/src/factory/contracts.py`.
- Site files are read and written only through `SiteSandbox`. Agents never get a shell or a file tool: they return contents.
- Text from GitHub goes through `wrap_untrusted_input()`; child processes get `clean_exec_env()`.
- One folder per agent in `factory/src/factory/agents/`: code, `prompt.md` and the Jinja2 template `task.md.j2` together, read with `load_prompt()` and `load_task()`. Put no prompt text in Python. What every site shares belongs in the page template (`sites/template/`), not in the developer prompt. Add a new agent to `AgentName`.
- Imports go one way: `workflows` may use `agents` and `activities`; activities may use `agents`; both may use `sites` and the shared modules. `factory/tests/test_layers.py` checks it.
- An agent that a workflow calls uses `durable_route()`; output validators run in the workflow, so they do no I/O. Secrets come from `Settings` on the worker and never enter a task, a result or an agent's deps.
- Prefer a known library over our own parser or template code, and small functions over comments.
- mypy runs in strict mode. Tests use no network and no real model; `test_build_site.py` starts the pinned Temporal server locally.
