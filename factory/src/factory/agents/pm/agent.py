"""The PM agent turns a customer request into a website specification, or a question back."""

from pydantic_ai import Agent, ModelRetry, NativeOutput, RunContext

from factory.agents import load_prompt, load_task
from factory.agents.gateway import direct_answer, durable_route
from factory.contracts import CustomerRequest, PMDecisionOutput, WebsiteSpecification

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
def settle_decision(
    ctx: RunContext[CustomerRequest], decision: PMDecisionOutput
) -> PMDecisionOutput:
    """Let the request decide what the model must not: folder, footer and required words."""
    request, spec = ctx.deps, decision.spec
    if spec is None:
        return decision
    spec.operation = "modify" if request.current_site else "create"
    spec.site_slug = request.target_slug or spec.site_slug
    if spec.operation == "create" and spec.site_slug in request.existing_sites:
        raise ModelRetry(f"The site_slug {spec.site_slug!r} is taken. Choose another one.")
    if spec.operation == "create":
        spec.footer_text = f"© {spec.business_name}"
    _settle_keywords(request, spec)
    return decision


def _settle_keywords(request: CustomerRequest, spec: WebsiteSpecification) -> None:
    """Require only words that somebody wrote before, not the spelling mistakes of the model.

    In a section that exists, a change adds none: the editor decides where a new text goes.
    """
    known = request.known_facts.casefold()
    current = request.current_site.spec.sections if request.current_site else []
    allowed = {section.id: section.required_keywords for section in current}
    for section in spec.sections:
        section.required_keywords = [
            word
            for word in section.required_keywords
            if word in allowed.get(section.id, [word]) and word.casefold() in known
        ]


def pm_task(request: CustomerRequest) -> str:
    return TASK.render(request=request)
