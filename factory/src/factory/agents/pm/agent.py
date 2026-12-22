"""The PM agent turns a customer request into a website specification, or a question back."""

from pydantic_ai import Agent, NativeOutput

from factory.agents import load_prompt, load_task
from factory.agents.gateway import direct_answer, durable_route
from factory.contracts import CustomerIssueInput, PMDecisionOutput

TASK = load_task("pm")

pm_agent = Agent(
    "pm-agent",
    name="pm",
    output_type=NativeOutput(PMDecisionOutput),
    instructions=load_prompt("pm"),
    retries=3,
    model_settings=direct_answer(temperature=0.2, max_tokens=8192),
    capabilities=durable_route(),
)


def pm_task(issue: CustomerIssueInput) -> str:
    return TASK.render(issue=issue)
