"""The developer agent writes the texts of a website. It never writes HTML or touches the disk."""

from pydantic_ai import Agent, ModelRetry, NativeOutput, RunContext

from factory.agents import load_prompt, load_task
from factory.agents.gateway import direct_answer, durable_route
from factory.contracts import DeveloperTask, SiteContent
from factory.sites.content import check_content, merge_content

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
    """Take only the sections that were asked for, and send mistakes straight back to the model.

    On the last try only a missing section is still an error. The browser checks
    report what matters of the rest, and the next attempt starts from there.
    """
    task = ctx.deps
    expected = ", ".join(task.sections_to_write)
    written = [section for section in answer.sections if section.id in task.sections_to_write]
    if len({section.id for section in written}) < len(task.sections_to_write):
        raise ModelRetry(f"Answer again with all of these sections: {expected}")
    content = merge_content(task.content, SiteContent(sections=written), task.spec)
    errors = check_content(content, task.spec, task.request.known_facts)
    if errors and not ctx.last_attempt:
        problems = "\n- ".join(errors)
        raise ModelRetry(
            f"Fix these problems and answer again with all of these sections: {expected}\n- {problems}"
        )
    return content


def developer_task(task: DeveloperTask) -> str:
    return TASK.render(task=task)
