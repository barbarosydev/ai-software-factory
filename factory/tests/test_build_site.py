"""Runs the whole workflow on a real Temporal server with scripted models and checks."""

import asyncio
import shutil
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path

import pytest
from pydantic import BaseModel
from pydantic_ai.durable_exec.temporal import PydanticAIPlugin
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart
from pydantic_ai.models import Model
from pydantic_ai.models.function import AgentInfo, FunctionModel
from temporalio.client import WorkflowHistory
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Replayer

from factory.agents import gateway
from factory.contracts import (
    BuildResult,
    CheckReport,
    CustomerIssueInput,
    PMDecisionOutput,
    Review,
    SiteBundle,
    WebsiteSpecification,
)
from factory.settings import Settings
from factory.worker import TASK_QUEUE, WORKFLOW_RUNNER, create_worker
from factory.workflows.build_site import BuildSite

ISSUE = CustomerIssueInput(issue_number=0, issue_title="Café", issue_body="A page for my café")
PASSED = CheckReport(passed=["gate-01"])
CUT_OFF = None  # in place of an answer: the model stops in the middle of it


class Script:
    """The answers of every model and of the browser checks, in the order they are given."""

    def __init__(self, checks: list[CheckReport], **routes: Sequence[BaseModel | None]) -> None:
        self.checks = checks
        self.answers = {name.replace("_", "-"): list(answers) for name, answers in routes.items()}
        self.requests: list[tuple[str, list[ModelMessage]]] = []

    def model(self, route: str) -> Model:
        def answer(messages: list[ModelMessage], _: AgentInfo) -> ModelResponse:
            self.requests.append((route, messages))
            output = self.answers[route].pop(0)
            if output is None:
                return ModelResponse([TextPart('{"index_html": "<ht')], finish_reason="length")
            return ModelResponse([TextPart(output.model_dump_json())])

        return FunctionModel(answer, model_name=route)

    async def browser_checks(self, _: Path, worktree: Path, slug: str) -> CheckReport:
        evidence = worktree / "sites" / slug / "evidence"
        evidence.mkdir(exist_ok=True)
        for name in ("desktop.png", "mobile.png"):
            (evidence / name).write_bytes(b"screenshot")
        return self.checks.pop(0)

    def prompts(self, route: str) -> list[str]:
        return [str(messages) for name, messages in self.requests if name == route]


Run = Callable[[Script], tuple[BuildResult, WorkflowHistory]]


@pytest.fixture
def run(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Iterator[Run]:
    async def execute(script: Script) -> tuple[BuildResult, WorkflowHistory]:
        async with (
            await WorkflowEnvironment.start_local(
                plugins=[PydanticAIPlugin()],
                dev_server_existing_path=shutil.which("temporal"),
            ) as env,
            create_worker(env.client),
        ):
            handle = await env.client.start_workflow(
                BuildSite.run, ISSUE, id="build-test", task_queue=TASK_QUEUE
            )
            return await handle.result(), await handle.fetch_history()

    def run_script(script: Script) -> tuple[BuildResult, WorkflowHistory]:
        monkeypatch.setattr(gateway, "route_model", script.model)
        monkeypatch.setattr("factory.activities.site.run_browser_checks", script.browser_checks)
        return asyncio.run(asyncio.wait_for(execute(script), timeout=60))

    yield run_script


def test_every_kind_of_finding_reaches_the_developer(
    run: Run, settings: Settings, spec: WebsiteSpecification, bundle: SiteBundle
) -> None:
    unsound = bundle.model_copy(
        update={"index_html": bundle.index_html.replace("Neukölln", "Berlin")}
    )
    unchanged = SiteBundle(index_html="", styles_css="", script_js="", summary="")
    script = Script(
        checks=[CheckReport(findings=["gate-07: too wide"]), PASSED, PASSED],
        pm_agent=[PMDecisionOutput(status="ready", spec=spec)],
        dev_agent=[
            unsound,
            bundle,
            unchanged.model_copy(update={"script_js": "// menu"}),
            unchanged,
        ],
        review_agent=[
            Review(approved=False, summary="Almost", findings=["The hours are missing"]),
            Review(approved=True, summary="A calm page", findings=[]),
        ],
    )
    result, history = run(script)

    assert (result.status, result.attempts) == ("verified", 3)
    assert result.review and result.review.summary == "A calm page"
    site_dir = settings.builds_dir / result.site_dir
    assert (site_dir / "index.html").read_text(encoding="utf-8") == bundle.index_html
    assert (site_dir / "script.js").read_text(encoding="utf-8") == "// menu"

    _, structure, browser, review = script.prompts("dev-agent")
    assert "does not mention 'Neukölln'" in structure
    assert "gate-07: too wide" in browser
    assert "The hours are missing" in review

    # The reviewer saw both screenshots, and neither they nor a key entered the history.
    assert script.prompts("review-agent")[-1].count("media_type='image/png'") == 2
    stored = history.to_json()
    assert "c2NyZWVuc2hvdA" not in stored
    assert settings.dev_agent_key.get_secret_value() not in stored

    asyncio.run(
        Replayer(
            workflows=[BuildSite], plugins=[PydanticAIPlugin()], workflow_runner=WORKFLOW_RUNNER
        ).replay_workflow(history)
    )


def test_build_stops_after_three_attempts(
    run: Run, spec: WebsiteSpecification, bundle: SiteBundle
) -> None:
    script = Script(
        checks=[CheckReport(findings=["gate-07: too wide"])] * 3,
        pm_agent=[PMDecisionOutput(status="ready", spec=spec)],
        dev_agent=[bundle] * 3,
        review_agent=[],
    )
    result, _ = run(script)
    assert (result.status, result.attempts) == ("failed", 3)
    assert result.review is None


def test_answer_that_is_cut_off_costs_one_round(
    run: Run, spec: WebsiteSpecification, bundle: SiteBundle
) -> None:
    script = Script(
        checks=[PASSED],
        pm_agent=[PMDecisionOutput(status="ready", spec=spec)],
        dev_agent=[CUT_OFF, bundle],
        review_agent=[Review(approved=True, summary="A calm page", findings=[])],
    )
    result, _ = run(script)
    assert (result.status, result.attempts) == ("verified", 2)
    assert result.developer_error == ""


def test_unclear_request_returns_the_questions(run: Run) -> None:
    question = PMDecisionOutput(
        status="needs_clarification", clarification_questions=["Which language?"]
    )
    result, _ = run(Script(checks=[], pm_agent=[question], dev_agent=[], review_agent=[]))
    assert result.status == "needs_clarification"
    assert result.decision.clarification_questions == ["Which language?"]
