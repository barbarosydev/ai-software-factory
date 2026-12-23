"""The Temporal worker: runs the workflows, the activities and the agents' model requests."""

from pydantic_ai.durable_exec.temporal import PydanticAIPlugin
from temporalio.client import Client
from temporalio.contrib.opentelemetry import OpenTelemetryPlugin
from temporalio.worker import Worker

from factory.activities.issues import read_request, update_issue
from factory.activities.pull_request import open_pull_request
from factory.activities.site import check_site
from factory.settings import Settings
from factory.workflows.build_site import BuildSite
from factory.workflows.handle_issue import HandleIssue

# The queue of the issues. A restarted worker finds its unfinished workflows here.
ISSUES_QUEUE = "ai-software-factory"


async def connect(settings: Settings) -> Client:
    return await Client.connect(
        settings.temporal_address,
        namespace=settings.temporal_namespace,
        plugins=[OpenTelemetryPlugin(), PydanticAIPlugin()],
    )


def create_worker(client: Client, task_queue: str) -> Worker:
    """One activity at a time: two models or a model and a browser do not fit in the Mac's memory."""
    return Worker(
        client,
        task_queue=task_queue,
        workflows=[BuildSite, HandleIssue],
        activities=[check_site, read_request, update_issue, open_pull_request],
        max_concurrent_activities=1,
    )
