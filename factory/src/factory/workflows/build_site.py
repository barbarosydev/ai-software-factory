"""The workflow that turns one customer request into a checked website."""

from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError

with workflow.unsafe.imports_passed_through():
    from pydantic_ai.durable_exec.temporal import PydanticAIWorkflow
    from pydantic_ai.exceptions import UnexpectedModelBehavior

    from factory.activities.site import check_site, review_site
    from factory.agents.developer.agent import developer_agent, developer_task
    from factory.agents.editor.agent import editor_agent, editor_task
    from factory.agents.pm.agent import pm_agent, pm_task
    from factory.contracts import (
        BuildResult,
        CustomerRequest,
        DeveloperTask,
        Review,
        ReviewTask,
        SiteContent,
        SiteDraft,
    )
    from factory.sites.edit import apply_edit, replaced_texts

MAX_ATTEMPTS = 3
RETRY = RetryPolicy(maximum_attempts=3)


# A bug in workflow code should end the build, not leave it waiting for a fixed worker.
@workflow.defn(failure_exception_types=[Exception])
class BuildSite(PydanticAIWorkflow):
    """PM, up to three rounds of writing and browser checks, then the reviewer's notes."""

    __pydantic_ai_agents__ = (pm_agent, developer_agent, editor_agent)

    @workflow.run
    async def run(self, request: CustomerRequest) -> BuildResult:
        decision = (await pm_agent.run(pm_task(request), deps=request)).output
        if decision.status != "ready":
            return BuildResult(status=decision.status, decision=decision)
        assert decision.spec, "a ready decision always has a specification"

        build_id = workflow.info().workflow_id
        result = BuildResult(
            status="failed",
            decision=decision,
            site_dir=f"{build_id}/sites/{decision.spec.site_slug}",
        )
        task = DeveloperTask(request=request, spec=decision.spec)
        if request.current_site:
            task.content = request.current_site.content
        for attempt in range(1, MAX_ATTEMPTS + 1):
            result.attempts = attempt
            try:
                content = await self.write(task)
            except UnexpectedModelBehavior as error:  # cut off or never valid: start afresh
                result.developer_error = str(error)
                continue
            result.developer_error = ""
            if request.current_site:
                result.replaced_texts = replaced_texts(request.current_site.content, content)
            task.content = content
            draft = SiteDraft(build_id=build_id, spec=task.spec, content=content)

            result.checks = await workflow.execute_activity(
                check_site,
                draft,
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RETRY,
            )
            task.findings = result.checks.findings
            if not task.findings:
                result.status = "verified"
                result.review = await self.review(ReviewTask(request=request, draft=draft))
                break
        return result

    async def write(self, task: DeveloperTask) -> SiteContent:
        """Write a new page, or change the texts of one that is online."""
        if not task.request.current_site:
            return (await developer_agent.run(developer_task(task), deps=task)).output
        edit = (await editor_agent.run(editor_task(task), deps=task)).output
        return apply_edit(task.content, edit, task.spec)

    async def review(self, task: ReviewTask) -> Review | None:
        """Ask for notes on a page that passed. Without them it is still a good page."""
        try:
            return await workflow.execute_activity(
                review_site,
                task,
                start_to_close_timeout=timedelta(minutes=10),
                retry_policy=RETRY,
            )
        except ActivityError as error:
            workflow.logger.warning("No review: %s", error.cause)
            return None
