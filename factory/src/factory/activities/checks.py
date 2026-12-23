"""Runs the browser checks of `ai-factory-websites` against one version of a site."""

import asyncio
import json
import re
import socket
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from factory.contracts import CheckReport
from factory.guards import clean_exec_env

ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*m")
MAX_FINDING_CHARS = 1500


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _specs(suites: list[dict[str, Any]]) -> Iterator[dict[str, Any]]:
    for suite in suites:
        yield from suite.get("specs", [])
        yield from _specs(suite.get("suites", []))


def _message(error: dict[str, Any]) -> str:
    return ANSI_ESCAPE_RE.sub("", error.get("message", "")).strip()[:MAX_FINDING_CHARS]


def parse_report(raw: str) -> CheckReport:
    """Turn the output of Playwright's JSON reporter into passed checks and findings."""
    start = raw.find("{")
    if start < 0:
        raise ValueError("Playwright printed no JSON report")
    data = json.loads(raw[start:])

    report = CheckReport(findings=[_message(error) for error in data.get("errors", [])])
    for spec in _specs(data.get("suites", [])):
        if spec["ok"]:
            report.passed.append(spec["title"])
            continue
        messages = [
            _message(error)
            for test in spec["tests"]
            for result in test["results"]
            for error in result.get("errors", [])
        ]
        report.findings.append(f"{spec['title']}: {' | '.join(messages) or 'failed'}")
    if not report.passed and not report.findings:
        raise ValueError("Playwright ran no checks")
    if any("browserType.launch" in finding for finding in report.findings):
        raise ValueError("Playwright could not start the browser (npx playwright install chromium)")
    return report


async def run_browser_checks(websites_repo: Path, worktree: Path, slug: str) -> CheckReport:
    """Check `worktree/sites/<slug>/`. The screenshots are saved in its `evidence` folder."""
    env = clean_exec_env(
        {
            "SITE_SLUG": slug,
            "SITE_WORKTREE_ROOT": str(worktree),
            "SITE_SERVER_PORT": str(_free_port()),
            "PW_REPORTER": "json",
            "WRITE_EVIDENCE": "1",
            "STRICT_COPY": "1",
        }
    )
    process = await asyncio.create_subprocess_exec(
        "npx",
        "--no-install",
        "playwright",
        "test",
        f"--output={worktree / 'test-results'}",  # the checkout of the checks may be read-only
        cwd=websites_repo,
        env=env,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, stderr = await process.communicate()
    finally:
        if process.returncode is None:  # the activity was cancelled or timed out
            process.kill()
    try:
        report = parse_report(stdout.decode())
    except ValueError as exc:
        raise RuntimeError(f"browser checks did not run: {exc}: {stderr.decode()[-2000:]}") from exc
    if process.returncode and not report.findings:
        raise RuntimeError(f"browser checks ended with exit code {process.returncode}")
    return report
