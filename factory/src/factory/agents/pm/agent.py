"""The PM agent turns a customer request into a website specification, or a question back."""

from pydantic_ai import Agent, ModelSettings, ToolOutput

from factory.agents import load_prompt
from factory.agents.gateway import durable_route
from factory.contracts import CustomerIssueInput, PMDecisionOutput
from factory.guards import wrap_untrusted_input
from factory.sites.color import ensure_accessible_primary

pm_agent = Agent(
    "pm-agent",
    name="pm",
    output_type=ToolOutput(PMDecisionOutput, name="submit_decision", max_retries=3),
    instructions=load_prompt("pm"),
    model_settings=ModelSettings(temperature=0.2, max_tokens=8192),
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
    return "Decide on this customer request:\n\n" + wrap_untrusted_input(
        "customer_issue", issue.model_dump_json(indent=2)
    )
