"""Applies the changes of the editor agent to the texts of a site.

The agent names only what it replaces and what it adds. A text it does not mention cannot change.
"""

from factory.contracts import (
    ContentEdit,
    Item,
    Replacement,
    Row,
    SectionContent,
    SiteContent,
    WebsiteSpecification,
)


def apply_edit(content: SiteContent, edit: ContentEdit, spec: WebsiteSpecification) -> SiteContent:
    """Return the new texts, or raise a ValueError with everything that does not fit."""
    current = {section.id: section for section in content.sections}
    sections = {s.id: current.get(s.id) or _empty_section(s.id) for s in spec.sections}
    online = {section_id: section.texts() for section_id, section in sections.items()}
    problems = []
    for change in edit.replace:
        # Not the texts of this moment: the name of a card takes its description and price along.
        if change.old not in online.get(change.section_id, []):
            problems.append(f"section {change.section_id!r} has no text {change.old!r}")
        elif change.old == change.new:
            problems.append(f"{change.old!r} is replaced by the same text")
        else:
            sections[change.section_id] = _replace(sections[change.section_id], change)
    for new in edit.add:
        if section := sections.get(new.id):
            problems += _taken_fields(section, new)
            sections[new.id] = _add(section, new)
        else:
            problems.append(f"there is no section {new.id!r}")
    if problems:
        raise ValueError("\n".join(problems))
    return SiteContent(sections=list(sections.values()))


def replaced_texts(current: SiteContent, new: SiteContent) -> list[str]:
    """Return the texts that were changed or removed."""
    kept = new.texts()
    return [text for text in current.texts() if text not in kept]


def _empty_section(section_id: str) -> SectionContent:
    return SectionContent(
        id=section_id, paragraphs=[], items=[], rows=[], address="", phone="", email=""
    )


def _replace(section: SectionContent, change: Replacement) -> SectionContent:
    """Change one text. An item without a name and a row without a label or value go away."""

    def swap(text: str) -> str:
        return change.new if text == change.old else text

    items = [
        Item(name=swap(item.name), description=swap(item.description), price=swap(item.price))
        for item in section.items
    ]
    rows = [Row(label=swap(row.label), value=swap(row.value)) for row in section.rows]
    return SectionContent(
        id=section.id,
        paragraphs=[text for text in map(swap, section.paragraphs) if text],
        items=[item for item in items if item.name],
        rows=[row for row in rows if row.label and row.value],
        address=swap(section.address),
        phone=swap(section.phone),
        email=swap(section.email),
    )


def _taken_fields(section: SectionContent, new: SectionContent) -> list[str]:
    """Name the fields that hold one text and have one already."""
    pairs = [
        (section.address, new.address),
        (section.phone, new.phone),
        (section.email, new.email),
    ]
    return [
        f"section {section.id!r} already has {old!r}; use `replace` to change it"
        for old, added in pairs
        if old and added and old != added
    ]


def _add(section: SectionContent, new: SectionContent) -> SectionContent:
    return SectionContent(
        id=section.id,
        paragraphs=section.paragraphs + new.paragraphs,
        items=section.items + new.items,
        rows=section.rows + new.rows,
        address=section.address or new.address,
        phone=section.phone or new.phone,
        email=section.email or new.email,
    )
