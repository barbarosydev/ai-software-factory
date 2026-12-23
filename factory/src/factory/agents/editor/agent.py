"""The editor agent changes the texts of a site that is online.

It names what to replace and what to add. A small model that copies a whole page loses details.
"""

from pydantic import BaseModel, Field
from pydantic_ai import Agent, ModelRetry, NativeOutput, RunContext

from factory.agents import load_prompt, load_task
from factory.agents.gateway import direct_answer, durable_route
from factory.contracts import ContentEdit, DeveloperTask
from factory.sites.content import check_content, missing_prices, outdated_prices
from factory.sites.edit import apply_edit

TASK = load_task("editor")


class EditorAnswer(BaseModel):
    """The model lists the wishes first, so that none is left out of the edit."""

    wishes: list[str] = Field(
        min_length=1, max_length=20, description="Each single thing the customer wants"
    )
    edit: ContentEdit


editor_agent = Agent(
    "pm-agent",  # the larger model: the small one left out parts of a request
    name="editor",
    deps_type=DeveloperTask,
    output_type=NativeOutput(EditorAnswer),
    instructions=load_prompt("editor"),
    retries=3,
    model_settings=direct_answer(temperature=0.2, max_tokens=4096),
    capabilities=durable_route(),
)


@editor_agent.output_validator
def require_fitting_edit(ctx: RunContext[DeveloperTask], answer: EditorAnswer) -> EditorAnswer:
    """Send an edit that does not fit the page back to the model, with the reasons."""
    task = ctx.deps
    try:
        content = apply_edit(task.content, answer.edit, task.spec)
    except ValueError as error:
        raise ModelRetry(f"Fix these problems and send all changes again:\n{error}") from error
    errors = check_content(content, task.spec, task.request.known_facts)
    errors += missing_prices(content, task.request.text)
    errors += outdated_prices(task.content, content)
    if errors and not ctx.last_attempt:
        raise ModelRetry("Fix these problems and send all changes again:\n- " + "\n- ".join(errors))
    return answer


def editor_task(task: DeveloperTask) -> str:
    return TASK.render(task=task)
