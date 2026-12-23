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
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
PRICE = re.compile(rf"[€£$] ?{NUMBER.pattern}|{NUMBER.pattern} ?(?:€|£|\$|EUR\b|Euro\b)", re.I)
MARKUP = re.compile(r"</?[a-z][^>]*>|\*\*", re.I)


def missing_sections(content: SiteContent, spec: WebsiteSpecification) -> list[str]:
    """Return the ids of the sections without content. The page cannot be made without them."""
    written = {section.id for section in content.sections}
    return [section.id for section in spec.sections if section.id not in written]


def check_content(content: SiteContent, spec: WebsiteSpecification, known_facts: str) -> list[str]:
    """Return what is wrong with the texts. Every section must have content."""
    sections = [(section, content.section(section.id)) for section in spec.sections]
    return [
        *(problem for section, written in sections for problem in _check_section(section, written)),
        *_check_repeats([written for _, written in sections]),
        *_check_contact([written for _, written in sections], known_facts),
    ]


def missing_prices(content: SiteContent, request: str) -> list[str]:
    """Name the prices of the request that the page does not have."""
    texts = " ".join(content.texts())
    return [
        f"the customer wrote {match.group()!r}, and it is not on the page"
        for match in PRICE.finditer(request)
        if not re.search(rf"(?<![\d.,]){re.escape(_number(match.group()))}(?!\d)", texts)
    ]


def unknown_prices(content: SiteContent, known_facts: str) -> list[str]:
    """Return the prices of the page that nobody gave."""
    known = {_amount(number) for number in NUMBER.findall(known_facts)}
    prices = [price for text in content.texts() for price in PRICE.findall(text)]
    return [price for price in prices if _amount(price) not in known]


def repeated_prices(content: SiteContent) -> list[str]:
    """Name the cards that say their price twice. A later change would miss one of the two."""
    return [
        f"the description of {item.name!r} repeats its price; keep it only in `price`"
        for section in content.sections
        for item in section.items
        if _has_price(item.description, item.price)
    ]


def outdated_prices(before: SiteContent, after: SiteContent) -> list[str]:
    """Name the descriptions that still have the old price of a card whose price changed."""
    old = {item.name: item.price for section in before.sections for item in section.items}
    return [
        f"{item.description!r} still has the old price {old[item.name]!r}; replace it as well"
        for section in after.sections
        for item in section.items
        if old.get(item.name, item.price) != item.price
        and _has_price(item.description, old[item.name])
    ]


def _has_price(text: str, price: str) -> bool:
    amounts = {_amount(match) for match in PRICE.findall(price)}
    return any(_amount(match) in amounts for match in PRICE.findall(text))


def _number(price: str) -> str:
    """Return the number of a price without its currency."""
    match = NUMBER.search(price)
    assert match, "a price always has a number"
    return match.group()


def _amount(price: str) -> float:
    return float(_number(price).replace(",", "."))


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
    """Invented or misspelled contact data could belong to somebody else."""
    known = "".join(known_facts.split()).lower()
    for section in sections:
        for contact in (section.phone, section.email):
            if "".join(contact.split()).lower() not in known:
                yield f"the customer did not give {contact!r}; leave the field empty"
        for word in section.address.replace(",", " ").split():
            if word.lower() not in known:
                yield f"the customer did not write {word!r}; copy the address exactly"
