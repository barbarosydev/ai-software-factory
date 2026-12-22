"""The reviewer agent looks at the finished page the way a customer would."""

from pydantic_ai import Agent, BinaryContent, ModelSettings, ToolOutput
from pydantic_ai.capabilities import ResolveModelId
from pydantic_ai.messages import UserContent

from factory.agents import load_prompt
from factory.agents.gateway import litellm_route
from factory.contracts import CustomerIssueInput, Review, WebsiteSpecification
from factory.guards import wrap_untrusted_input

# Not durable by itself: a review is one activity, so the screenshots stay out of
# the workflow history, which has a size limit (docs/adr/0006-agents-in-temporal.md).
reviewer_agent = Agent(
    "review-agent",
    name="reviewer",
    output_type=ToolOutput(Review, name="submit_review", max_retries=3),
    instructions=load_prompt("reviewer"),
    model_settings=ModelSettings(temperature=0.0, max_tokens=4096),
    capabilities=[ResolveModelId(litellm_route)],
)


def reviewer_task(
    issue: CustomerIssueInput,
    spec: WebsiteSpecification,
    page_outline: str,
    desktop_png: bytes,
    mobile_png: bytes,
) -> list[UserContent]:
    return [
        "Review this website. This is what the customer asked for:",
        wrap_untrusted_input("customer_issue", issue.model_dump_json(indent=2)),
        "This is the specification it was built from:",
        wrap_untrusted_input("specification", spec.model_dump_json(indent=2)),
        "This is the outline of the page:",
        wrap_untrusted_input("page_outline", page_outline),
        "The page on a desktop screen, 1280 pixels wide:",
        BinaryContent(desktop_png, media_type="image/png"),
        "The page on a phone, 375 pixels wide:",
        BinaryContent(mobile_png, media_type="image/png"),
    ]
