"""The agents, one folder each, with the prompt beside the code that uses it."""

from importlib.resources import files
from typing import Literal

AgentName = Literal["pm", "developer", "reviewer"]


def load_prompt(agent: AgentName) -> str:
    """Return an agent's system prompt. A missing or empty prompt is an error."""
    text = files(__name__).joinpath(agent, "prompt.md").read_text(encoding="utf-8")
    if not text.strip():
        raise ValueError(f"the prompt of agent {agent!r} is empty")
    return text
