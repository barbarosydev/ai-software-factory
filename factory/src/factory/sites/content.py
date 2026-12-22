"""Fast checks on the texts the developer agent wrote, before a browser is started.

They read strings only, so an agent's output validator can call them inside a workflow.
Every check yields what is wrong, in words the developer agent can act on.
"""

import re
from collections.abc import Iterator

from factory.contracts import SectionContent, SectionSpec, SiteContent, WebsiteSpecification

# A shorter purpose, such as "Prices for women and men", can be a fine sentence on the page too.
MIN_LEAK_LENGTH = 60
PLACEHOLDER = re.compile(
    r"(?i:lorem ipsum|dolor sit amet|placeholder)|\b(?:TODO|TBD|FIXME)\b|\[[^\]]+\]"
)
MARKUP = re.compile(r"</?[a-z][^>]*>|\*\*", re.I)


def missing_sections(content: SiteContent, spec: WebsiteSpecification) -> list[str]:
    """Return the ids of the sections without content. The page cannot be made without them."""
    written = {section.id for section in content.sections}
    return [section.id for section in spec.sections if section.id not in written]


def check_content(content: SiteContent, spec: WebsiteSpecification) -> list[str]:
    """Return what is wrong with the texts. Every section must have content."""
    return [
        problem
        for section in spec.sections
        for problem in _check_section(section, content.section(section.id))
    ]


def _check_section(spec: SectionSpec, content: SectionContent) -> Iterator[str]:
    text = " ".join([spec.heading, *content.texts()])
    if not content.texts():
        yield f"section {spec.id!r} is empty"
    for keyword in spec.required_keywords:
        if keyword.lower() not in text.lower():
            yield f"section {spec.id!r} does not mention {keyword!r}"
    if len(spec.purpose) >= MIN_LEAK_LENGTH and spec.purpose.lower() in text.lower():
        yield f"section {spec.id!r} repeats its instructions; write text for the visitor"
    if match := PLACEHOLDER.search(text):
        yield f"section {spec.id!r} has the placeholder {match.group()!r}; write real content"
    if match := MARKUP.search(text):
        yield f"section {spec.id!r} contains {match.group()!r}; write plain text without markup"
