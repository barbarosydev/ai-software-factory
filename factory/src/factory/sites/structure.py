"""Fast checks on the text of a generated site, run before a browser is started.

They read strings only, so an agent's output validator can call them inside a workflow.
Every check yields what is wrong, in words the developer agent can act on.
"""

import re
from collections import Counter
from collections.abc import Iterator, Mapping

from bs4 import BeautifulSoup, Doctype, Tag

from factory.contracts import SectionSpec, WebsiteSpecification
from factory.sites.sandbox import sanitize_rel_path

MIN_CSS_LENGTH = 200
MIN_LEAK_LENGTH = 25
ASSET_SELECTOR = (
    "link[href], script[src], img[src], iframe[src], source[src], video[src], audio[src]"
)

EXTERNAL_CSS_URL = re.compile(r"""(?:url\(\s*['"]?|@import\s+['"]?)(?:https?:)?//""", re.I)
PLACEHOLDER_TEXT = re.compile(
    r"(?i:map location placeholder|lorem ipsum|dolor sit amet|placeholder (?:text|image|map|content))"
    r"|\b(?:TODO|TBD|FIXME)\b"
)
CSS_STUB = re.compile(r"existing\s+styles\.css\s+content\s+is\s+preserved", re.I)
STICKY = re.compile(r"position\s*:\s*sticky", re.I)
ROOT_OVERFLOW_HIDDEN = re.compile(
    r"(?:^|[},;\s])(?:html|body)(?:\s*,\s*(?:html|body))*\s*\{[^}]*overflow-x\s*:\s*hidden", re.I
)


def check_site_structure(files: Mapping[str, str], spec: WebsiteSpecification) -> list[str]:
    """Return everything that is wrong with the files of a site. An empty list means sound."""
    if "index.html" not in files:
        return ["index.html is missing"]
    page = BeautifulSoup(files["index.html"], "html.parser")
    return [
        *_check_css(files.get("styles.css", ""), spec),
        *_check_document(page),
        *_check_assets(page, files),
        *_check_links(page, spec),
        *_check_footer(page, spec),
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


def _check_css(css: str, spec: WebsiteSpecification) -> Iterator[str]:
    if not css:
        yield "styles.css is missing"
        return
    if EXTERNAL_CSS_URL.search(css):
        yield "styles.css loads an external URL; use local files only"
    if CSS_STUB.search(css):
        yield "styles.css is a comment in place of the styles; send the complete file"
    if len(css.strip()) < MIN_CSS_LENGTH:
        yield "styles.css is too short to style the page; write complete responsive rules"
    if STICKY.search(css) and ROOT_OVERFLOW_HIDDEN.search(css):
        yield "overflow-x: hidden on html or body breaks position: sticky; remove it"
    for name in ("primary_color", "background_color"):
        color = getattr(spec.theme, name)
        if color.lower() not in css.lower():
            yield f"styles.css does not use theme.{name} ({color})"


def _check_document(page: BeautifulSoup) -> Iterator[str]:
    if not any(isinstance(node, Doctype) for node in page.contents):
        yield "index.html is missing <!DOCTYPE html>"
    for selector, tag in {
        "meta[charset]": '<meta charset="UTF-8">',
        "meta[name=viewport]": '<meta name="viewport" ...>',
        "header, nav": "a <header> or <nav>",
        "main": "<main>",
        "footer": "<footer>",
    }.items():
        if not page.select_one(selector):
            yield f"index.html is missing {tag}"

    if (count := len(page.find_all("h1"))) != 1:
        yield f"index.html must contain exactly one <h1> (found {count})"
    ids = Counter(str(tag["id"]) for tag in page.select("[id]"))
    if duplicates := sorted(name for name, uses in ids.items() if uses > 1):
        yield f"these ids are used more than once: {', '.join(duplicates)}"
    if page.select("button:not([type])"):
        yield 'every <button> needs an explicit type="button"'
    if any(EXTERNAL_CSS_URL.search(str(tag)) for tag in page.select("style, [style]")):
        yield "a style in index.html loads an external URL; use local files only"
    if placeholder := PLACEHOLDER_TEXT.search(_text(page)):
        yield f"replace the placeholder text {placeholder.group()!r} with real content"


def _check_assets(page: BeautifulSoup, files: Mapping[str, str]) -> Iterator[str]:
    for tag in page.select(ASSET_SELECTOR):
        reference = str(tag.get("src") or tag.get("href") or "").strip()
        if reference.startswith("data:"):
            continue
        if reference.lower().startswith(("http://", "https://", "//")):
            yield f"<{tag.name}> loads the external URL {reference!r}; use local files or inline SVG"
            continue
        try:
            exists = sanitize_rel_path(reference) in files
        except ValueError:
            exists = False
        if not exists:
            yield f"<{tag.name}> points to {reference!r}, which does not exist"


def _check_links(page: BeautifulSoup, spec: WebsiteSpecification) -> Iterator[str]:
    targets = [str(tag["href"]).strip() for tag in page.select("a[href]")]
    for target in targets:
        if target in ("", "#") or target.lower().startswith("javascript:"):
            yield f"the link {target!r} leads nowhere; use a #section, mailto: or tel:"
        elif target.startswith("#") and not page.find(id=target[1:]):
            yield f"the link {target!r} has no element with that id"
    for item in spec.navigation:
        if item.href not in targets:
            yield f"the navigation link {item.label!r} ({item.href}) is missing"


def _check_footer(page: BeautifulSoup, spec: WebsiteSpecification) -> Iterator[str]:
    if page.footer and not _contains(page.footer, spec.footer_text):
        yield f"<footer> must contain exactly {spec.footer_text!r}"


def _check_section(page: BeautifulSoup, section: SectionSpec) -> Iterator[str]:
    element = page.find(id=section.id)
    if not isinstance(element, Tag):
        yield f"no element has the id {section.id!r} of section {section.heading!r}"
        return
    for keyword in section.required_keywords:
        if not _contains(element, keyword):
            yield f"section #{section.id} does not mention {keyword!r}"
    if len(section.purpose) >= MIN_LEAK_LENGTH and _contains(element, section.purpose):
        yield f"section #{section.id} repeats its instructions; write text for the visitor instead"
