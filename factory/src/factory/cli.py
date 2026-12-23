"""The commands of the factory: build one website from a prompt, or work on GitHub issues."""

import argparse
import asyncio
import logging
import sys
from collections.abc import AsyncIterator
from contextlib import AbstractContextManager, asynccontextmanager, suppress
from datetime import datetime, timedelta

from githubkit.exception import GitHubException
from opentelemetry import trace
from temporalio.client import Client, WorkflowFailureError
from temporalio.exceptions import WorkflowAlreadyStartedError
from temporalio.service import RPCError

from factory.activities.issues import due_issues
from factory.activities.merge import merge_approved
from factory.contracts import BuildResult, CustomerRequest
from factory.errors import root_cause
from factory.settings import Settings, get_settings
from factory.telemetry import phoenix_exporter, setup_tracing
from factory.worker import ISSUES_QUEUE, connect, create_worker
from factory.workflows.build_site import BuildSite
from factory.workflows.handle_issue import HandleIssue

# A request that needs a person is not an error, but there is no website either.
EXIT_CODES = {"verified": 0, "failed": 1, "rejected": 2, "needs_clarification": 2}
POLL_SECONDS = 30


@asynccontextmanager
async def running_worker(settings: Settings, task_queue: str) -> AsyncIterator[Client]:
    """Run a worker for a task queue inside this process, so one command is enough."""
    tracing = setup_tracing(phoenix_exporter(settings.phoenix_url))
    try:
        client = await connect(settings)
        async with create_worker(client, task_queue):
            yield client
    finally:
        tracing.shutdown()


def one_trace(name: str, workflow_id: str) -> AbstractContextManager[trace.Span]:
    """Return the parent span that puts all agents of a workflow in one trace."""
    return trace.get_tracer(__name__).start_as_current_span(
        name, attributes={"openinference.span.kind": "CHAIN", "session.id": workflow_id}
    )


def workflow_url(settings: Settings, workflow_id: str) -> str:
    namespace = settings.temporal_namespace
    return f"http://temporal.localhost:8080/namespaces/{namespace}/workflows/{workflow_id}"


async def run_build(
    client: Client, request: CustomerRequest, build_id: str, task_queue: str
) -> BuildResult:
    with one_trace("build site", build_id):
        return await client.execute_workflow(
            BuildSite.run,
            request,
            id=build_id,
            task_queue=task_queue,
            execution_timeout=timedelta(hours=1),
        )


async def build(request: CustomerRequest, settings: Settings) -> BuildResult:
    build_id = f"build-{datetime.now():%Y%m%d-%H%M%S}"
    print(f"Building. Follow it at {workflow_url(settings, build_id)}", flush=True)
    # The site is written to the disk of this process, so no other worker may take a part of it.
    async with running_worker(settings, task_queue=build_id) as client:
        return await run_build(client, request, build_id, task_queue=build_id)


async def work_on_issues(settings: Settings) -> None:
    """Start a workflow for every issue that is due and merge what was approved, until stopped."""
    print("Waiting for issues with the label factory:ready.", flush=True)
    async with running_worker(settings, ISSUES_QUEUE) as client:
        while True:
            try:
                for number in await due_issues():
                    await start_issue(client, settings, number)
                for number in await merge_approved():
                    print(f"Merged pull request #{number}", flush=True)
            except (GitHubException, RPCError) as error:  # offline: the next round may work
                print(f"Could not work with GitHub: {error!r}", file=sys.stderr, flush=True)
            await asyncio.sleep(POLL_SECONDS)


async def start_issue(client: Client, settings: Settings, number: int) -> None:
    workflow_id = f"issue-{number}"
    try:
        with one_trace("handle issue", workflow_id):
            await client.start_workflow(
                HandleIssue.run, number, id=workflow_id, task_queue=ISSUES_QUEUE
            )
    except WorkflowAlreadyStartedError:
        return
    print(f"Issue #{number}: {workflow_url(settings, workflow_id)}", flush=True)


def describe(result: BuildResult, settings: Settings) -> str:
    """Return the result as the lines a person wants to read."""
    if result.status == "rejected":
        return f"Rejected: {result.decision.rejection_reason}"
    if result.status == "needs_clarification":
        questions = "\n".join(f"  - {q}" for q in result.decision.clarification_questions)
        return f"The request needs an answer first:\n{questions}"

    lines = [f"{result.status.upper()} after {result.attempts} attempt(s)"]
    if result.checks:
        failed = len(result.checks.findings)
        lines.append(f"Browser checks: {len(result.checks.passed)} passed, {failed} failed")
        lines += [f"  - {finding}" for finding in result.checks.findings]
    if result.review:
        lines.append(f"Reviewer's notes, please check them: {result.review.summary}")
        lines += [f"  - {finding}" for finding in result.review.findings]
    if result.developer_error:
        lines.append(f"The last answer of the developer was unusable: {result.developer_error}")
    if result.checks:
        lines.append(f"Page: {settings.builds_dir / result.site_dir / 'index.html'}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(prog="factory", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build_parser = commands.add_parser("build", help="build one website from a prompt")
    build_parser.add_argument("prompt", help="what the website is for and what it should contain")
    build_parser.add_argument("--slug", default="", help="folder name, such as cafe-luna")
    commands.add_parser("run", help="work on the issues of ai-factory-websites")
    args = parser.parse_args()

    # Temporal logs every retry with a stack trace. The history shows them better.
    logging.getLogger("temporalio").setLevel(logging.ERROR)
    settings = get_settings()
    if args.command == "run":
        with suppress(KeyboardInterrupt):
            asyncio.run(work_on_issues(settings))
        return 0

    request = CustomerRequest(title="New website", body=args.prompt, target_slug=args.slug)
    try:
        result = asyncio.run(build(request, settings))
    except WorkflowFailureError as exc:
        print(f"FAILED: {root_cause(exc)}", file=sys.stderr)
        return 1
    print(describe(result, settings))
    return EXIT_CODES[result.status]


if __name__ == "__main__":
    raise SystemExit(main())
