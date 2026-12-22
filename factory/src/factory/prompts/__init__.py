"""System prompts, shipped inside the package so an installed copy always has them."""

from importlib.resources import files
from typing import Literal

PromptName = Literal["pm", "developer"]


def load_prompt(name: PromptName) -> str:
    """Return a system prompt. A missing or empty prompt is an error, never an empty string."""
    text = files(__name__).joinpath(f"{name}.md").read_text(encoding="utf-8")
    if not text.strip():
        raise ValueError(f"prompt {name!r} is empty")
    return text
