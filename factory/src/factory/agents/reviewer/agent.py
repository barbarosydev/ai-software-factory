"""The reviewer agent looks at the finished page the way a customer would."""

from pydantic_ai import Agent, BinaryContent, NativeOutput
from pydantic_ai.capabilities import ResolveModelId
from pydantic_ai.messages import UserContent

from factory.agents import load_prompt, load_task
from factory.agents.gateway import direct_answer, litellm_route
from factory.contracts import Review, ReviewTask

TASK = load_task("reviewer")

# Not durable by itself: a review is one activity, so the screenshots stay out of
# the workflow history, which has a size limit (docs/adr/0006-agents-in-temporal.md).
reviewer_agent = Agent(
    "review-agent",
    name="reviewer",
    output_type=NativeOutput(Review),
    instructions=load_prompt("reviewer"),
    retries=3,
    model_settings=direct_answer(temperature=0.0, max_tokens=4096),
    capabilities=[ResolveModelId(litellm_route)],
)


def reviewer_task(task: ReviewTask, outline: str, screenshots: list[bytes]) -> list[UserContent]:
    text = TASK.render(issue=task.issue, spec=task.draft.spec, outline=outline)
    return [text, *(BinaryContent(png, media_type="image/png") for png in screenshots)]
