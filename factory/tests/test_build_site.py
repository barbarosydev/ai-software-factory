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
from factory.agents.editor.agent import EditorAnswer
from factory.agents.reviewer.agent import Comparison, FactCheck
from factory.contracts import (
    BuildResult,
    CheckReport,
    ContentEdit,
    CurrentSite,
    CustomerRequest,
    PMDecisionOutput,
    Replacement,
    SiteContent,
    WebsiteSpecification,
)
from factory.settings import Settings
from factory.worker import create_worker
from factory.workflows.build_site import BuildSite

REQUEST = CustomerRequest(title="Café in Neukölln", body="Call +49 (0)30 1234")
PASSED = CheckReport(passed=["gate-01"])
COMPARISON = Comparison(
    removals=["Cake", "Pie"],  # the page has a cake, and no pie
    facts=[
        FactCheck(fact="No pie any more", on_page="", same=False),
        FactCheck(fact="Call +49 (0)30 1234", on_page="+49 (0)30 1243", same=False),
        FactCheck(fact="Closed on Monday", on_page="", same=False),
        FactCheck(fact="Neukölln", on_page="In Berlin", same=False),  # it is on the page
        FactCheck(fact="8 to 18", on_page="8:00 to 18:00", same=True),
    ],
    summary="A calm page",
)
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
                return ModelResponse([TextPart('{"sections": [{"id": "he')], finish_reason="length")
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


Run = Callable[..., tuple[BuildResult, WorkflowHistory]]


@pytest.fixture
def run(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Iterator[Run]:
    async def execute(
        script: Script, request: CustomerRequest
    ) -> tuple[BuildResult, WorkflowHistory]:
        async with (
            await WorkflowEnvironment.start_local(
                plugins=[PydanticAIPlugin()],
                dev_server_existing_path=shutil.which("temporal"),
            ) as env,
            create_worker(env.client, "test"),
        ):
            handle = await env.client.start_workflow(
                BuildSite.run, request, id="build-test", task_queue="test"
            )
            return await handle.result(), await handle.fetch_history()

    def run_script(
        script: Script, request: CustomerRequest = REQUEST
    ) -> tuple[BuildResult, WorkflowHistory]:
        monkeypatch.setattr(gateway, "route_model", script.model)
        monkeypatch.setattr("factory.activities.site.run_browser_checks", script.browser_checks)
        return asyncio.run(asyncio.wait_for(execute(script, request), timeout=60))

    yield run_script


def test_every_kind_of_problem_reaches_the_developer(
    run: Run, settings: Settings, spec: WebsiteSpecification, content: SiteContent
) -> None:
    unsound = content.model_copy(deep=True)
    unsound.sections[0].paragraphs = ["In Berlin"]
    improved = content.model_copy(deep=True)
    improved.sections[2].paragraphs = ["Closed on holidays"]
    script = Script(
        checks=[CheckReport(findings=["gate-07: too wide"]), PASSED],
        pm_agent=[PMDecisionOutput(status="ready", spec=spec)],
        dev_agent=[unsound, content, improved],
        review_agent=[COMPARISON],
    )
    result, history = run(script)

    # The reviewer advises: its findings are in the result, but do not fail the build.
    assert (result.status, result.attempts) == ("verified", 2)
    assert result.review and result.review.findings == [
        "The customer wants 'Cake' removed. The page still says 'Coffee & cake'",
        "The customer wrote 'Call +49 (0)30 1234'. The page says '+49 (0)30 1243'",
        "The customer wrote 'Closed on Monday'. The page does not say it",
        "The customer did not give the price 4.50 €",
    ]
    page = settings.builds_dir / result.site_dir / "index.html"
    assert "Closed on holidays" in page.read_text(encoding="utf-8")

    _, texts, browser = script.prompts("dev-agent")
    assert "must contain exactly these words: 'Neukölln'" in texts
    assert "gate-07: too wide" in browser

    (review,) = script.prompts("review-agent")
    assert "Closed on holidays" in review
    assert settings.dev_agent_key.get_secret_value() not in history.to_json()

    asyncio.run(
        Replayer(workflows=[BuildSite], plugins=[PydanticAIPlugin()]).replay_workflow(history)
    )


def test_page_without_a_review_is_still_verified(
    run: Run, spec: WebsiteSpecification, content: SiteContent
) -> None:
    script = Script(
        checks=[PASSED] * 3,
        pm_agent=[PMDecisionOutput(status="ready", spec=spec)],
        dev_agent=[content],
        review_agent=[CUT_OFF] * 12,
    )
    result, _ = run(script)
    assert result.status == "verified"
    assert result.review is None


def test_build_stops_after_three_attempts(
    run: Run, spec: WebsiteSpecification, content: SiteContent
) -> None:
    script = Script(
        checks=[CheckReport(findings=["gate-07: too wide"])] * 3,
        pm_agent=[PMDecisionOutput(status="ready", spec=spec)],
        dev_agent=[content] * 3,
        review_agent=[],
    )
    result, _ = run(script)
    assert (result.status, result.attempts) == ("failed", 3)
    assert result.review is None


def test_answer_that_is_cut_off_costs_one_round(
    run: Run, spec: WebsiteSpecification, content: SiteContent
) -> None:
    script = Script(
        checks=[PASSED],
        pm_agent=[PMDecisionOutput(status="ready", spec=spec)],
        dev_agent=[CUT_OFF, content],
        review_agent=[Comparison(removals=[], facts=[], summary="A calm page")],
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


def test_new_site_never_takes_the_folder_of_another(
    run: Run, spec: WebsiteSpecification, content: SiteContent
) -> None:
    other = spec.model_copy(update={"site_slug": "cafe-sol"})
    script = Script(
        checks=[PASSED],
        pm_agent=[PMDecisionOutput(status="ready", spec=s) for s in (spec, other)],
        dev_agent=[content],
        review_agent=[Comparison(removals=[], facts=[], summary="A calm page")],
    )
    request = REQUEST.model_copy(update={"existing_sites": ["cafe-luna"]})
    result, _ = run(script, request)
    assert result.site_dir.endswith("sites/cafe-sol")
    assert "'cafe-luna' is taken" in script.prompts("pm-agent")[1]


def test_only_words_that_somebody_wrote_are_required(
    run: Run, spec: WebsiteSpecification, content: SiteContent
) -> None:
    def required(request: CustomerRequest, *edits: ContentEdit) -> list[str]:
        asked = spec.model_copy(deep=True)
        asked.sections[0].required_keywords += ["StraÎe 5", "Straße 5"]
        script = Script(
            checks=[PASSED],
            pm_agent=[
                PMDecisionOutput(status="ready", spec=asked),
                *(EditorAnswer(wishes=["a change"], edit=edit) for edit in edits),
            ],
            dev_agent=[written],
            review_agent=[Comparison(removals=[], facts=[], summary="A calm page")],
        )
        result, _ = run(script, request)
        assert result.decision.spec
        return result.decision.spec.sections[0].required_keywords

    request = REQUEST.model_copy(update={"body": "Neukölln, Straße 5, call +49 (0)30 1234"})
    written = content.model_copy(deep=True)
    written.sections[0].paragraphs = ["In Neukölln, Straße 5"]
    assert required(request) == ["Neukölln", "Straße 5"]

    current = CurrentSite(spec=spec, content=content)
    change = request.model_copy(update={"target_slug": "cafe-luna", "current_site": current})
    assert required(change, ContentEdit(replace=[], add=[])) == ["Neukölln"]


def test_change_edits_the_texts_of_the_site(
    run: Run, settings: Settings, spec: WebsiteSpecification, content: SiteContent
) -> None:
    renamed = spec.model_copy(update={"site_slug": "cafe-luna-new"})
    unknown = Replacement(section_id="hours", old="8 to 18", new="8 to 19")
    longer = Replacement(section_id="hours", old="8:00 to 18:00", new="8:00 to 19:00")
    script = Script(
        checks=[PASSED],
        pm_agent=[
            PMDecisionOutput(status="ready", spec=renamed),
            *(
                EditorAnswer(wishes=["longer hours"], edit=ContentEdit(replace=[change], add=[]))
                for change in (unknown, longer)
            ),
        ],
        review_agent=[Comparison(removals=[], facts=[], summary="A calm page")],
    )
    current = CurrentSite(spec=spec, content=content)
    request = REQUEST.model_copy(update={"target_slug": "cafe-luna", "current_site": current})
    result, _ = run(script, request)
    assert result.decision.spec and result.decision.spec.operation == "modify"
    assert result.site_dir.endswith("sites/cafe-luna")
    decide, first_edit, second_edit = script.prompts("pm-agent")
    assert "Lemon cake" in decide and "Lemon cake" in first_edit
    assert "section 'hours' has no text '8 to 18'" in second_edit

    stored = (settings.builds_dir / result.site_dir / "content.json").read_text(encoding="utf-8")
    expected = content.model_copy(deep=True)
    expected.sections[2].rows[0].value = "8:00 to 19:00"
    assert SiteContent.model_validate_json(stored) == expected
    assert result.replaced_texts == ["8:00 to 18:00"]
