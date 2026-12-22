"""Fast checks on the texts the developer agent wrote, before a browser is started.

They read strings only, so an agent's output validator can call them inside a workflow.
Every check yields what is wrong, in words the developer agent can act on.
"""

import re
from collections import Counter
from collections.abc import Iterator

from factory.contracts import SectionContent, SectionSpec, SiteContent, WebsiteSpecification

PLACEHOLDER = re.compile(
    r"(?i:lorem ipsum|dolor sit amet|placeholder)|\b(?:TODO|TBD|FIXME)\b|\[[^\]]+\]"
)
MARKUP = re.compile(r"</?[a-z][^>]*>|\*\*", re.I)


def merge_content(
    current: SiteContent, written: SiteContent, spec: WebsiteSpecification
) -> SiteContent:
    """Put the written sections in place of the current ones, in the order of the specification."""
    sections = {section.id: section for section in [*current.sections, *written.sections]}
    return SiteContent(sections=[sections[section.id] for section in spec.sections])


def replaced_texts(current: SiteContent, new: SiteContent) -> list[str]:
    """Return the texts that were changed or removed."""
    kept = new.texts()
    return [text for text in current.texts() if text not in kept]


def check_content(content: SiteContent, spec: WebsiteSpecification, known_facts: str) -> list[str]:
    """Return what is wrong with the texts. Every section must have content."""
    sections = [(section, content.section(section.id)) for section in spec.sections]
    return [
        *(problem for section, written in sections for problem in _check_section(section, written)),
        *_check_repeats([written for _, written in sections]),
        *_check_contact([written for _, written in sections], known_facts),
    ]


def _check_section(spec: SectionSpec, content: SectionContent) -> Iterator[str]:
    text = " ".join([spec.heading, *content.texts()])
    if not content.texts():
        yield f"section {spec.id!r} is empty"
    for keyword in spec.required_keywords:
        if keyword.lower() not in text.lower():
            yield f"section {spec.id!r} must contain exactly these words: {keyword!r}"
    if match := PLACEHOLDER.search(text):
        yield f"section {spec.id!r} has the placeholder {match.group()!r}; write real content"
    if match := MARKUP.search(text):
        yield f"section {spec.id!r} contains {match.group()!r}; write plain text without markup"


def _check_repeats(sections: list[SectionContent]) -> Iterator[str]:
    names = [item.name for section in sections for item in section.items]
    cells = [cell for s in sections for row in s.rows for cell in (row.label, row.value)]
    counts = Counter(names + cells)
    for name in dict.fromkeys(names):  # not a set: a workflow needs a fixed order
        if counts[name] > 1:
            yield f"{name!r} is on the page {counts[name]} times; keep it in one place"

    for section in sections:
        written = "\n".join(section.texts())
        for contact in filter(None, (section.address, section.phone, section.email)):
            if written.count(contact) > 1:
                yield f"section {section.id!r} repeats {contact!r}; keep it only in its own field"


def _check_contact(sections: list[SectionContent], known_facts: str) -> Iterator[str]:
    """An invented phone number or email address could belong to somebody else."""
    known = "".join(known_facts.split()).lower()
    for section in sections:
        for contact in (section.phone, section.email):
            if "".join(contact.split()).lower() not in known:
                yield f"the customer did not give {contact!r}; leave the field empty"
