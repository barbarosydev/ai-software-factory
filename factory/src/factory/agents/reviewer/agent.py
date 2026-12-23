"""The reviewer agent compares the facts of the request with the finished page.

The model only puts the two side by side. Code turns that into findings and drops the ones
that are plainly wrong, because small models see mistakes where there are none.
"""

from pydantic import BaseModel, Field
from pydantic_ai import Agent, NativeOutput

from factory.agents import load_prompt, load_task
from factory.agents.gateway import direct_answer, durable_route
from factory.contracts import Review, ReviewTask
from factory.sites.content import unknown_prices

TASK = load_task("reviewer")


class FactCheck(BaseModel):
    """The model fills the fields in this order, so it decides last."""

    fact: str = Field(description="One fact from the request, copied exactly")
    on_page: str = Field(description="What the page says about it, copied exactly, or empty")
    same: bool = Field(description="Whether the page gives this fact correctly")


class Comparison(BaseModel):
    removals: list[str] = Field(
        max_length=20, description="Name of each thing the customer wants to be gone"
    )
    facts: list[FactCheck] = Field(max_length=40)
    summary: str


reviewer_agent = Agent(
    "review-agent",
    name="reviewer",
    output_type=NativeOutput(Comparison),
    instructions=load_prompt("reviewer"),
    retries=3,
    model_settings=direct_answer(temperature=0.0, max_tokens=4096),
    capabilities=durable_route(),
)


async def review(task: ReviewTask) -> Review:
    """Return notes for the person who decides whether the page is published."""
    prompt = TASK.render(request=task.request, draft=task.draft)
    comparison = (await reviewer_agent.run(prompt)).output
    prices = unknown_prices(task.draft.content, task.request.known_facts)
    return Review(
        summary=comparison.summary,
        findings=[
            *_left_behind(comparison.removals, task.draft.texts()),
            *_differences(_without(comparison.removals, comparison.facts), task.draft.texts()),
            *(f"The customer did not give the price {price}" for price in prices),
        ],
    )


def _left_behind(removals: list[str], page: list[str]) -> list[str]:
    """Name what should be gone, with the first text that still has all of its words."""

    def has(text: str, name: str) -> bool:
        return all(_plain(word) in _plain(text) for word in name.split())

    found = {name: next((text for text in page if has(text, name)), "") for name in removals}
    return [
        f"The customer wants {name!r} removed. The page still says {text!r}"
        for name, text in found.items()
        if name and text
    ]


def _without(removals: list[str], facts: list[FactCheck]) -> list[FactCheck]:
    """Leave out the wishes to remove something: nothing on the page can match them."""
    names = [_plain(name) for name in removals if name]
    return [check for check in facts if not any(name in _plain(check.fact) for name in names)]


def _differences(facts: list[FactCheck], page: list[str]) -> list[str]:
    """Describe the facts that differ, except those that are on the page word for word."""
    texts = _plain(" ".join(page))
    return [
        f"The customer wrote {check.fact!r}. "
        + (f"The page says {check.on_page!r}" if check.on_page else "The page does not say it")
        for check in facts
        if not check.same and _plain(check.fact) not in texts
    ]


def _plain(text: str) -> str:
    """Leave out what does not change a fact: case, spaces and punctuation."""
    return "".join(char for char in text.casefold() if char.isalnum())
