"""The developer agent writes the files of a website. It returns them and never touches the disk."""

from pydantic_ai import Agent, ModelRetry, ModelSettings, RunContext, ToolOutput

from factory.agents import load_prompt
from factory.agents.gateway import durable_route
from factory.contracts import DeveloperTask, SiteBundle
from factory.guards import wrap_untrusted_input
from factory.sites.structure import check_site_structure

developer_agent = Agent(
    "dev-agent",
    name="developer",
    deps_type=DeveloperTask,
    output_type=ToolOutput(SiteBundle, name="write_site_bundle", max_retries=3),
    instructions=load_prompt("developer"),
    model_settings=ModelSettings(temperature=0.1, max_tokens=16384),
    capabilities=durable_route(),
)


@developer_agent.output_validator
def require_sound_structure(ctx: RunContext[DeveloperTask], bundle: SiteBundle) -> SiteBundle:
    """Send structural mistakes straight back to the model, before a browser is started.

    The last try is let through: the browser checks report what is still wrong, and the
    next attempt starts from there with a fresh conversation.
    """
    errors = check_site_structure(ctx.deps.files | bundle.files(), ctx.deps.spec)
    if errors and not ctx.last_attempt:
        raise ModelRetry("Fix these problems and send the files again:\n- " + "\n- ".join(errors))
    return bundle


def developer_task(task: DeveloperTask) -> str:
    parts = [
        "Build the website of this specification.",
        wrap_untrusted_input("specification", task.spec.model_dump_json(indent=2)),
    ]
    if task.files:
        parts.append("These are the current files. Change what is needed and keep the rest.")
        parts += [f"`{name}`:\n```\n{text}\n```" for name, text in task.files.items()]
    if task.findings:
        findings = "\n".join(f"- {finding}" for finding in task.findings)
        parts.append(f"Fix these findings from the last check:\n{findings}")
    return "\n\n".join(parts)
