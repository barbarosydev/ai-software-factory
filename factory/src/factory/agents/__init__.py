"""The agents, one folder each.

Beside the code of an agent are its two prompts: `prompt.md` says who it is and how it works,
and the template `task.md.j2` describes one task.
"""

from importlib.resources import files
from typing import Literal

from jinja2 import Environment, PackageLoader, StrictUndefined, Template

from factory.guards import wrap_untrusted_input

AgentName = Literal["pm", "developer", "editor", "reviewer"]

_templates = Environment(
    loader=PackageLoader("factory", "agents"),
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
    autoescape=False,  # the output is a prompt, not a web page
)
_templates.filters["untrusted"] = lambda text, label: wrap_untrusted_input(label, text)


def load_prompt(agent: AgentName) -> str:
    """Return an agent's system prompt. A missing or empty prompt is an error."""
    text = files(__name__).joinpath(agent, "prompt.md").read_text(encoding="utf-8")
    if not text.strip():
        raise ValueError(f"the prompt of agent {agent!r} is empty")
    return text


def load_task(agent: AgentName) -> Template:
    """Return an agent's task template. Rendering it without a value it needs is an error.

    Load it when the module is imported: a workflow can render a template but not read a file.
    """
    return _templates.get_template(f"{agent}/task.md.j2")
