"""Tests what a customer sees on the issue, for every way a build can end."""

import asyncio
import shutil
from typing import Any

from temporalio import activity, workflow
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.exceptions import ApplicationError
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker

from factory.contracts import (
    BuildResult,
    CheckReport,
    CustomerRequest,
    IssueUpdate,
    PMDecisionOutput,
    PullRequestTask,
    WebsiteSpecification,
)
from factory.errors import UNKNOWN_SITE
from factory.workflows.handle_issue import HandleIssue


@workflow.defn(name="BuildSite")
class ScriptedBuild:
    """Stands in for the real build. The request carries the result it should return."""

    @workflow.run
    async def run(self, request: CustomerRequest) -> BuildResult:
        if request.body == "crash":
            raise ApplicationError("the models are asleep", non_retryable=True)
        return BuildResult.model_validate_json(request.body)


def handle(script: BuildResult | str | None) -> tuple[str, list[IssueUpdate]]:
    """Run the workflow. Return the final label and all updates of the issue."""
    updates: list[IssueUpdate] = []
    body = script.model_dump_json() if isinstance(script, BuildResult) else script

    @activity.defn
    async def read_request(issue_number: int) -> CustomerRequest | None:
        if body == "unknown site":
            raise ApplicationError("There is no site 'x'", type=UNKNOWN_SITE, non_retryable=True)
        return None if body is None else CustomerRequest(title="Café", body=body)

    @activity.defn
    async def update_issue(update: IssueUpdate) -> None:
        updates.append(update)

    @activity.defn
    async def open_pull_request(task: PullRequestTask) -> str:
        return "https://github.com/pull/8"

    async def execute() -> str:
        async with (
            await WorkflowEnvironment.start_local(
                data_converter=pydantic_data_converter,
                dev_server_existing_path=shutil.which("temporal"),
            ) as env,
            Worker(
                env.client,
                task_queue="test",
                workflows=[HandleIssue, ScriptedBuild],
                activities=[read_request, update_issue, open_pull_request],
            ),
        ):
            return await env.client.execute_workflow(
                HandleIssue.run, 7, id="issue-7", task_queue="test"
            )

    return asyncio.run(asyncio.wait_for(execute(), timeout=60)), updates


def result(spec: WebsiteSpecification, **values: Any) -> BuildResult:
    decision = PMDecisionOutput(status="ready", spec=spec)
    return BuildResult.model_validate({"decision": decision, "attempts": 3, **values})


def test_verified_build_becomes_a_pull_request(spec: WebsiteSpecification) -> None:
    label, updates = handle(result(spec, status="verified"))
    assert label == "review"
    assert [update.label for update in updates] == ["running", "review"]
    assert "https://github.com/pull/8" in updates[-1].comment


def test_failed_build_shows_the_findings(spec: WebsiteSpecification) -> None:
    checks = CheckReport(findings=["gate-07: too wide"])
    label, updates = handle(result(spec, status="failed", checks=checks))
    assert label == "failed"
    assert "gate-07: too wide" in updates[-1].comment


def test_question_waits_for_an_answer() -> None:
    decision = PMDecisionOutput(
        status="needs_clarification", clarification_questions=["Which language?"]
    )
    label, updates = handle(BuildResult(status="needs_clarification", decision=decision))
    assert label == "waiting"
    assert "- Which language?" in updates[-1].comment


def test_rejection_closes_the_issue() -> None:
    decision = PMDecisionOutput(status="rejected", rejection_reason="It needs a login")
    label, updates = handle(BuildResult(status="rejected", decision=decision))
    assert (label, updates[-1].close) == ("rejected", True)
    assert "It needs a login" in updates[-1].comment


def test_change_of_an_unknown_site_closes_the_issue() -> None:
    label, updates = handle("unknown site")
    assert [update.label for update in updates] == [label] == ["rejected"]
    assert updates[-1].close
    assert updates[-1].comment.startswith("There is no site 'x'\n\nPlease open a new issue")


def test_crash_is_not_left_as_running() -> None:
    label, updates = handle("crash")
    assert label == "failed"
    assert "the models are asleep" in updates[-1].comment


def test_nothing_happens_when_it_is_not_our_turn() -> None:
    assert handle(None) == ("", [])
