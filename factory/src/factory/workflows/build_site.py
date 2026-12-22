"""The workflow that turns one customer request into a checked website."""

from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from pydantic_ai.durable_exec.temporal import PydanticAIWorkflow
    from pydantic_ai.exceptions import UnexpectedModelBehavior

    from factory.activities.site import check_site, review_site
    from factory.agents.developer.agent import developer_agent, developer_task
    from factory.agents.pm.agent import pm_agent, pm_task
    from factory.contracts import (
        BuildResult,
        CustomerIssueInput,
        DeveloperTask,
        ReviewTask,
        SiteDraft,
    )
    from factory.sites.page import render_site

MAX_ATTEMPTS = 3
RETRY = RetryPolicy(maximum_attempts=3)


# A bug in workflow code should end the build, not leave it waiting for a fixed worker.
@workflow.defn(failure_exception_types=[Exception])
class BuildSite(PydanticAIWorkflow):
    """PM, then up to three rounds of developer, browser checks and reviewer."""

    __pydantic_ai_agents__ = (pm_agent, developer_agent)

    @workflow.run
    async def run(self, issue: CustomerIssueInput) -> BuildResult:
        decision = (await pm_agent.run(pm_task(issue))).output
        if decision.status != "ready":
            return BuildResult(status=decision.status, decision=decision)
        assert decision.spec, "a ready decision always has a specification"

        build_id = workflow.info().workflow_id
        result = BuildResult(
            status="failed",
            decision=decision,
            site_dir=f"{build_id}/sites/{decision.spec.site_slug}",
        )
        task = DeveloperTask(issue=issue, spec=decision.spec)
        for attempt in range(1, MAX_ATTEMPTS + 1):
            result.attempts = attempt
            try:
                content = (await developer_agent.run(developer_task(task), deps=task)).output
            except UnexpectedModelBehavior as error:  # cut off or never valid: start afresh
                result.developer_error = str(error)
                continue
            result.developer_error = ""
            task.content = content
            draft = SiteDraft(
                build_id=build_id, spec=task.spec, files=render_site(task.spec, content)
            )

            result.review = None
            result.checks = await workflow.execute_activity(
                check_site,
                draft,
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RETRY,
            )
            task.findings = result.checks.findings
            if task.findings:
                continue

            result.review = await workflow.execute_activity(
                review_site,
                ReviewTask(issue=issue, draft=draft),
                start_to_close_timeout=timedelta(minutes=10),
                retry_policy=RETRY,
            )
            if result.review.approved:
                result.status = "verified"
                return result
            task.findings = result.review.findings
        return result
