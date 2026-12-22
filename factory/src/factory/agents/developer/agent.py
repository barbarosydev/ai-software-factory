"""The developer agent writes the content of a website. It returns text and never touches the disk."""

from pydantic_ai import Agent, ModelRetry, NativeOutput, RunContext

from factory.agents import load_prompt, load_task
from factory.agents.gateway import direct_answer, durable_route
from factory.contracts import DeveloperTask, SiteContent
from factory.sites.structure import check_content

TASK = load_task("developer")

# At a low temperature the model repeats itself in long answers until it hits the token limit.
developer_agent = Agent(
    "dev-agent",
    name="developer",
    deps_type=DeveloperTask,
    output_type=NativeOutput(SiteContent),
    instructions=load_prompt("developer"),
    retries=3,
    model_settings=direct_answer(temperature=1.0, max_tokens=12288),
    capabilities=durable_route(),
)


@developer_agent.output_validator
def require_sound_structure(ctx: RunContext[DeveloperTask], content: SiteContent) -> SiteContent:
    """Send structural mistakes straight back to the model, before a browser is started.

    The last try is let through: the browser checks report what is still wrong, and the
    next attempt starts from there with a fresh conversation.
    """
    errors = check_content(content, ctx.deps.spec)
    if errors and not ctx.last_attempt:
        raise ModelRetry(
            "Fix these problems and answer again with all sections:\n- " + "\n- ".join(errors)
        )
    return content


def developer_task(task: DeveloperTask) -> str:
    return TASK.render(task=task)
