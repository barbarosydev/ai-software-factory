"""The PM agent turns a customer request into a website specification, or a question back."""

from pydantic_ai import Agent, ModelRetry, NativeOutput, RunContext

from factory.agents import load_prompt, load_task
from factory.agents.gateway import direct_answer, durable_route
from factory.contracts import CustomerRequest, PMDecisionOutput

TASK = load_task("pm")

pm_agent = Agent(
    "pm-agent",
    name="pm",
    deps_type=CustomerRequest,
    output_type=NativeOutput(PMDecisionOutput),
    instructions=load_prompt("pm"),
    retries=3,
    model_settings=direct_answer(temperature=0.2, max_tokens=8192),
    capabilities=durable_route(),
)


@pm_agent.output_validator
def settle_folder(ctx: RunContext[CustomerRequest], decision: PMDecisionOutput) -> PMDecisionOutput:
    """The request decides which folder is written, and whether that is a change. Not the model."""
    request, spec = ctx.deps, decision.spec
    if spec is None:
        return decision
    spec.operation = "modify" if request.current_site else "create"
    spec.site_slug = request.target_slug or spec.site_slug
    if spec.operation == "create" and spec.site_slug in request.existing_sites:
        raise ModelRetry(f"The site_slug {spec.site_slug!r} is taken. Choose another one.")
    current = request.current_site
    if current and spec == current.spec.model_copy(update={"operation": "modify"}):
        raise ModelRetry("This is the current specification. Put what the customer wants into it.")
    return decision


def pm_task(request: CustomerRequest) -> str:
    return TASK.render(request=request)
