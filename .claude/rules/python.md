---
paths:
  - "factory/**"
---

# Python conventions

- Dependencies are managed with uv (`factory/pyproject.toml` and `factory/uv.lock`).
- Every type that crosses a workflow or agent boundary is a Pydantic model in `factory/src/factory/contracts.py`.
- Site files are read and written only through `SiteSandbox`. Agents never get a shell tool.
- Text from GitHub goes through `wrap_untrusted_input()`; child processes get `clean_exec_env()`.
- One folder per agent in `factory/src/factory/agents/`: code, tools and `prompt.md` together. `load_prompt()` reads the prompt; add a new agent to `AgentName`.
- Imports go one way: `workflows` may use `agents` and `activities`; those may use `sites` and the shared modules. `factory/tests/test_layers.py` checks it.
- mypy runs in strict mode. Tests use no network and no real model.
