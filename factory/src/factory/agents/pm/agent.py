"""The PM agent turns a customer request into a website specification, or a question back."""

from pydantic_ai import Agent, NativeOutput

from factory.agents import load_prompt, load_task
from factory.agents.gateway import direct_answer, durable_route
from factory.contracts import CustomerIssueInput, PMDecisionOutput
from factory.sites.color import ensure_accessible_primary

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


@pm_agent.output_validator
def make_theme_readable(decision: PMDecisionOutput) -> PMDecisionOutput:
    """Correct the text color when the model picks one that is too close to the background."""
    if decision.spec:
        theme = decision.spec.theme
        theme.primary_color = ensure_accessible_primary(theme.primary_color, theme.background_color)
    return decision


def pm_task(issue: CustomerIssueInput) -> str:
    return TASK.render(issue=issue)
