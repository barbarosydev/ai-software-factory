"""The Temporal worker: runs the workflows, the activities and the agents' model requests."""

from pydantic_ai.durable_exec.temporal import PydanticAIPlugin
from temporalio.client import Client
from temporalio.contrib.opentelemetry import OpenTelemetryPlugin
from temporalio.worker import Worker
from temporalio.worker.workflow_sandbox import SandboxedWorkflowRunner, SandboxRestrictions

from factory.activities.site import check_site, review_site
from factory.settings import Settings
from factory.workflows.build_site import BuildSite

TASK_QUEUE = "ai-software-factory"

# Temporal reloads every module for each workflow, to catch side effects. These two only
# transform text, so the workflow may share them.
WORKFLOW_RUNNER = SandboxedWorkflowRunner(
    restrictions=SandboxRestrictions.default.with_passthrough_modules("bs4", "soupsieve")
)


async def connect(settings: Settings) -> Client:
    return await Client.connect(
        settings.temporal_address,
        namespace=settings.temporal_namespace,
        plugins=[OpenTelemetryPlugin(), PydanticAIPlugin()],
    )


def create_worker(client: Client) -> Worker:
    """One activity at a time: two models or a model and a browser do not fit in the Mac's memory."""
    return Worker(
        client,
        task_queue=TASK_QUEUE,
        workflows=[BuildSite],
        activities=[check_site, review_site],
        workflow_runner=WORKFLOW_RUNNER,
        max_concurrent_activities=1,
    )
