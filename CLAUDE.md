# ai-software-factory

The instructions shared by every coding agent are in AGENTS.md.

@AGENTS.md

## Harness

Path-specific conventions in `.claude/rules/` load when a matching file is touched: `terraform.md`, `scripts.md` and `python.md`.

Hooks in `.claude/hooks/` keep cluster commands on the project kubeconfig, block commits and pushes on main, keep the review agents read-only, block secrets in written files, and format Terraform after each edit. `scripts/tests/hooks/run.sh` tests them; change a hook only together with its tests.
