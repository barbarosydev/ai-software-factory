"""Reads the issue forms of `ai-factory-websites`. GitHub stores a form as Markdown."""

import re

SLUG_FIELD = re.compile(r"^### (?:Target )?Site Slug.*\n+(?!###)(\S+)[ \t]*$", re.M)
CHANGE_FORM = re.compile(r"^### Target Site Slug", re.M)
UNCHECKED_OR_EMPTY = re.compile(r"^(?:- \[ \] .*|_No response_)\n?", re.M)


def is_change(body: str) -> bool:
    """Tell if this is the form for a change to an existing site."""
    return bool(CHANGE_FORM.search(body))


def target_slug(body: str) -> str:
    """Return the folder name the customer typed, or nothing."""
    match = SLUG_FIELD.search(body)
    return match.group(1).lower() if match and match.group(1) != "_No" else ""


def chosen_text(body: str) -> str:
    """Return the form without the options that were not chosen, so no agent builds them."""
    return UNCHECKED_OR_EMPTY.sub("", body).strip()
