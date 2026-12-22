"""The developer agent writes the texts of a website. It never writes HTML or touches the disk."""

from pydantic_ai import Agent, ModelRetry, NativeOutput, RunContext

from factory.agents import load_prompt, load_task
from factory.agents.gateway import direct_answer, durable_route
from factory.contracts import DeveloperTask, SiteContent
from factory.sites.content import check_content, merge_content, missing_sections

TASK = load_task("developer")

# At a low temperature the model repeats itself in long answers until it hits the token limit.
developer_agent = Agent(
    "dev-agent",
    name="developer",
    deps_type=DeveloperTask,
    output_type=NativeOutput(SiteContent),
    instructions=load_prompt("developer"),
    retries=3,
    model_settings=direct_answer(temperature=1.0, max_tokens=4096),
    capabilities=durable_route(),
)


@developer_agent.output_validator
def complete_content(ctx: RunContext[DeveloperTask], answer: SiteContent) -> SiteContent:
    """Keep every section the model did not send, and send mistakes straight back to it.

    On the last try only a missing section is still an error. The browser checks
    report what matters of the rest, and the next attempt starts from there.
    """
    content = merge_content(ctx.deps.content, answer, ctx.deps.spec)
    if missing := missing_sections(content, ctx.deps.spec):
        raise ModelRetry(
            f"Answer again with every section you write. Missing: {', '.join(missing)}"
        )
    errors = check_content(content, ctx.deps.spec, ctx.deps.request.known_facts)
    if errors and not ctx.last_attempt:
        raise ModelRetry(
            "Fix these problems and answer again with every section you write or change:\n- "
            + "\n- ".join(errors)
        )
    return content


def developer_task(task: DeveloperTask) -> str:
    return TASK.render(task=task)
