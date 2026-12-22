---
paths:
  - "factory/**"
---

# Python conventions

- Dependencies are managed with uv (`factory/pyproject.toml` and `factory/uv.lock`).
- Every type that crosses a workflow or agent boundary is a Pydantic model in `factory/src/factory/contracts.py`.
- Site files are read and written only through `SiteSandbox`. Agents never get a shell tool.
- Text from GitHub goes through `wrap_untrusted_input()`; child processes get `clean_exec_env()`.
- Prompts are Markdown files in `factory/src/factory/prompts/`, loaded with `load_prompt()`. Add a new name to `PromptName`.
- mypy runs in strict mode. Tests use no network and no real model.
