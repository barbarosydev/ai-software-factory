"""The workflow that answers one GitHub issue with a pull request, a question or a rejection."""

from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError, ApplicationError, ChildWorkflowError

with workflow.unsafe.imports_passed_through():
    from factory.activities.issues import read_request, update_issue
    from factory.activities.pull_request import open_pull_request
    from factory.contracts import BuildResult, IssueUpdate, PullRequestTask
    from factory.errors import UNKNOWN_SITE, root_cause
    from factory.workflows.build_site import BuildSite

TIMEOUT = timedelta(minutes=2)
RETRY = RetryPolicy(maximum_attempts=4)
TRY_AGAIN = "Change the issue if needed and add the label `factory:ready` to try again."


@workflow.defn(failure_exception_types=[Exception])
class HandleIssue:
    """One turn of the factory. It never waits for a person: an answer starts the next turn."""

    @workflow.run
    async def run(self, issue_number: int) -> str:
        """Return the label the issue has at the end, or nothing if there was nothing to do."""
        try:
            update = await self.answer(issue_number)
        except (ActivityError, ChildWorkflowError) as error:
            update = explain_error(issue_number, root_cause(error))
        if update is None:
            return ""
        await self.update(update)
        return update.label

    async def answer(self, issue_number: int) -> IssueUpdate | None:
        request = await workflow.execute_activity(
            read_request, issue_number, start_to_close_timeout=TIMEOUT, retry_policy=RETRY
        )
        if request is None:
            return None
        await self.update(IssueUpdate(issue_number=issue_number, label="running"))
        info = workflow.info()
        result = await workflow.execute_child_workflow(
            BuildSite.run, request, id=f"{info.workflow_id}-build-{info.run_id[:8]}"
        )
        if result.status != "verified":
            return explain(issue_number, result)
        url = await workflow.execute_activity(
            open_pull_request,
            PullRequestTask(issue_number=issue_number, result=result),
            start_to_close_timeout=TIMEOUT,
            retry_policy=RETRY,
        )
        comment = (
            f"The website is ready: {url}\n\nApprove the pull request, and the factory merges it."
        )
        return IssueUpdate(issue_number=issue_number, label="review", comment=comment)

    async def update(self, update: IssueUpdate) -> None:
        await workflow.execute_activity(
            update_issue, update, start_to_close_timeout=TIMEOUT, retry_policy=RETRY
        )


def explain_error(issue_number: int, error: BaseException) -> IssueUpdate:
    """Close a request that can never work. After any other error the customer can try again."""
    if isinstance(error, ApplicationError) and error.type == UNKNOWN_SITE:
        comment = f"{error.message}\n\nPlease open a new issue with the name of one of these sites."
        return IssueUpdate(issue_number=issue_number, label="rejected", comment=comment, close=True)
    comment = f"The factory could not finish: {error}\n\n{TRY_AGAIN}"
    return IssueUpdate(issue_number=issue_number, label="failed", comment=comment)


def explain(issue_number: int, result: BuildResult) -> IssueUpdate:
    """Tell the customer why there is no website."""
    if result.status == "rejected":
        comment = f"This is outside what the factory builds: {result.decision.rejection_reason}"
        return IssueUpdate(issue_number=issue_number, label="rejected", comment=comment, close=True)
    if result.status == "needs_clarification":
        questions = [f"- {question}" for question in result.decision.clarification_questions]
        comment = "\n".join(
            ["Please answer in a comment, then the factory goes on:", "", *questions]
        )
        return IssueUpdate(issue_number=issue_number, label="waiting", comment=comment)

    findings = result.checks.findings if result.checks else [result.developer_error]
    listed = "\n\n".join(f"```text\n{finding}\n```" for finding in findings)
    comment = (
        f"No version passed the checks after {result.attempts} attempts:\n\n{listed}\n\n{TRY_AGAIN}"
    )
    return IssueUpdate(issue_number=issue_number, label="failed", comment=comment)
