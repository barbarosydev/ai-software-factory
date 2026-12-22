"""Builds one website from a prompt and prints how it went."""

import argparse
import asyncio
import logging
import sys
from datetime import datetime, timedelta

from opentelemetry import trace
from temporalio.client import WorkflowFailureError
from temporalio.exceptions import ActivityError

from factory.contracts import BuildResult, CustomerIssueInput
from factory.settings import Settings, get_settings
from factory.telemetry import phoenix_exporter, setup_tracing
from factory.worker import TASK_QUEUE, connect, create_worker
from factory.workflows.build_site import BuildSite

# A request that needs a person is not an error, but there is no website either.
EXIT_CODES = {"verified": 0, "failed": 1, "rejected": 2, "needs_clarification": 2}


async def build(issue: CustomerIssueInput, settings: Settings) -> BuildResult:
    """Run the workflow with a worker inside this process, so one command is enough."""
    tracing = setup_tracing(phoenix_exporter(settings.phoenix_url))
    build_id = f"build-{datetime.now():%Y%m%d-%H%M%S}"
    print(
        f"Building. Follow it at http://temporal.localhost:8080/namespaces/"
        f"{settings.temporal_namespace}/workflows/{build_id}",
        flush=True,
    )
    try:
        client = await connect(settings)
        # The parent span puts all agents of a build in one trace.
        span = trace.get_tracer(__name__).start_as_current_span(
            "build site", attributes={"openinference.span.kind": "CHAIN", "session.id": build_id}
        )
        async with create_worker(client):
            with span:
                return await client.execute_workflow(
                    BuildSite.run,
                    issue,
                    id=build_id,
                    task_queue=TASK_QUEUE,
                    execution_timeout=timedelta(hours=1),
                )
    finally:
        tracing.shutdown()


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


def root_cause(error: BaseException) -> BaseException:
    """Return the error that ended the build, without the ones Temporal wraps around it."""
    while isinstance(error, WorkflowFailureError | ActivityError) and error.__cause__:
        error = error.__cause__
    return error


def main() -> int:
    parser = argparse.ArgumentParser(prog="task build --", description=__doc__)
    parser.add_argument("prompt", help="what the website is for and what it should contain")
    parser.add_argument("--slug", default="", help="folder name of the site, such as cafe-luna")
    args = parser.parse_args()

    issue = CustomerIssueInput(
        issue_number=0,
        issue_title="New website",
        issue_body=args.prompt,
        target_site_slug=args.slug,
    )
    # Temporal logs every retry with a stack trace. The history shows them better.
    logging.getLogger("temporalio").setLevel(logging.ERROR)
    settings = get_settings()
    try:
        result = asyncio.run(build(issue, settings))
    except WorkflowFailureError as exc:
        print(f"FAILED: {root_cause(exc)}", file=sys.stderr)
        return 1
    print(describe(result, settings))
    return EXIT_CODES[result.status]


if __name__ == "__main__":
    raise SystemExit(main())
