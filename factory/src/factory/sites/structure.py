"""Fast checks on the content the developer agent wrote, before a browser is started.

They read strings only, so an agent's output validator can call them inside a workflow.
Every check yields what is wrong, in words the developer agent can act on.
"""

import re
from collections import Counter
from collections.abc import Iterator

from bs4 import BeautifulSoup, Tag

from factory.contracts import SectionSpec, SiteContent, WebsiteSpecification
from factory.sites.page import render_site

MIN_LEAK_LENGTH = 25
TEMPLATE_TAGS = "html, head, body, header, nav, main, footer, section, h1, h2, script, style, link"

LOADS_URL = re.compile(r"(?:url\(|@import)\s*['\"]?(?!#)", re.I)
FIXED_COLOR = re.compile(r"#[0-9a-f]{3,8}\b|\b(?:rgb|hsl)a?\(", re.I)
PLACEHOLDER_TEXT = re.compile(
    r"(?i:map location placeholder|lorem ipsum|dolor sit amet|placeholder (?:text|image|map|content))"
    r"|\b(?:TODO|TBD|FIXME)\b"
)


def check_content(content: SiteContent, spec: WebsiteSpecification) -> list[str]:
    """Return everything that is wrong with the content. An empty list means sound."""
    expected = [section.id for section in spec.sections]
    if sorted(section.id for section in content.sections) != sorted(expected):
        return [f"send each of these sections exactly once: {', '.join(expected)}"]

    page = BeautifulSoup(render_site(spec, content)["index.html"], "html.parser")
    return [
        *_check_css(content.css),
        *_check_svg(content.hero_svg),
        *(p for section in content.sections for p in _check_fragment(section.id, section.html)),
        *_check_page(page),
        *(problem for section in spec.sections for problem in _check_section(page, section)),
    ]


def outline_page(index_html: str) -> str:
    """Return the title, headings and links of a page, one per line."""
    page = BeautifulSoup(index_html, "html.parser")
    title = f"title: {_text(page.title)}" if page.title else "no title"
    headings = [f"{tag.name}: {_text(tag)}" for tag in page.select("h1, h2, h3")]
    links = [f"link: {_text(tag)} -> {tag['href']}" for tag in page.select("a[href]")]
    return "\n".join([title, *headings, *links])


def _text(tag: Tag) -> str:
    """Return the visible text of an element with single spaces."""
    return " ".join(tag.get_text(" ").split())


def _contains(tag: Tag, phrase: str) -> bool:
    return " ".join(phrase.split()).lower() in _text(tag).lower()


def _check_css(css: str) -> Iterator[str]:
    rules = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    if "/*" in rules or rules.count("{") != rules.count("}"):
        yield "css has a comment or a brace that is never closed"
    if LOADS_URL.search(rules):
        yield "css must not load any file or URL"
    if FIXED_COLOR.search(rules):
        yield "css must use the color variables, such as var(--accent), and no fixed colors"


def _check_svg(svg: str) -> Iterator[str]:
    fragment = BeautifulSoup(svg, "html.parser")
    if [node.name for node in fragment.find_all(recursive=False)] not in ([], ["svg"]):
        yield "hero_svg must be one <svg> element or empty"
    attributes = {name for tag in fragment.find_all() for name in tag.attrs}
    if fragment.select("text, image, script, style, foreignobject") or any(
        name.startswith("on") for name in attributes
    ):
        yield "hero_svg must be a drawing without text, images, scripts or styles"


def _check_fragment(section_id: str, html: str) -> Iterator[str]:
    fragment = BeautifulSoup(html, "html.parser")
    if forbidden := sorted({tag.name for tag in fragment.select(TEMPLATE_TAGS)}):
        yield f"section {section_id!r} must not contain {', '.join(forbidden)}: the page adds them"
    if fragment.select("img, iframe, video, audio, object, embed"):
        yield f"section {section_id!r} loads a file, but there are none; draw an inline <svg>"
    attributes = {name for tag in fragment.find_all() for name in tag.attrs}
    if any(name == "style" or name.startswith("on") for name in attributes):
        yield f"section {section_id!r} has style or script attributes; use a class and css instead"
    if (heading := fragment.select_one("h3, h4, h5, h6")) and heading.name != "h3":
        yield f"the first heading in section {section_id!r} must be an <h3>"


def _check_page(page: BeautifulSoup) -> Iterator[str]:
    ids = Counter(str(tag["id"]) for tag in page.select("[id]"))
    if duplicates := sorted(name for name, uses in ids.items() if uses > 1):
        yield f"these ids are already used: {', '.join(duplicates)}"
    if page.select("button:not([type])"):
        yield 'every <button> needs an explicit type="button"'
    for tag in page.select("main a"):
        target = str(tag.get("href", "")).strip()
        if target.startswith("#") and target[1:] in ids:
            continue
        if not target.startswith(("mailto:", "tel:")):
            yield f"the link {target!r} leads nowhere; use the #id of a section, mailto: or tel:"
    if placeholder := PLACEHOLDER_TEXT.search(_text(page)):
        yield f"replace the placeholder text {placeholder.group()!r} with real content"


def _check_section(page: BeautifulSoup, section: SectionSpec) -> Iterator[str]:
    element = page.find(id=section.id)
    assert isinstance(element, Tag), "the template renders every section"
    for keyword in section.required_keywords:
        if not _contains(element, keyword):
            yield f"section {section.id!r} does not mention {keyword!r}"
    if len(section.purpose) >= MIN_LEAK_LENGTH and _contains(element, section.purpose):
        yield f"section {section.id!r} repeats its instructions; write text for the visitor"
