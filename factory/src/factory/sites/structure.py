"""Fast static checks on a generated site, run before the browser gates."""

import pathlib
import re
from dataclasses import dataclass
from html.parser import HTMLParser

from factory.contracts import WebsiteSpecification
from factory.sites.sandbox import SiteSandbox, sanitize_rel_path

EXTERNAL_ATTR_URL_RE = re.compile(
    r"""(?i)<(?:link|script|img|iframe|source|video|audio)\b[^>]*(?:href|src)\s*=\s*['"]?(https?://[^'"\s>]+|//[^'"\s>]+)"""
)
EXTERNAL_CSS_URL_RE = re.compile(
    r"""(?i)(?:url\(\s*['"]?|@import\s+['"]?)(https?://[^'"\)\s;]+|//[^'"\)\s;]+)"""
)
PLACEHOLDER_TEXT_RE = re.compile(
    r"(?i)(?:map location placeholder|lorem ipsum|dolor sit amet|placeholder (?:text|image|map|content))|\b(?:TODO|TBD|FIXME)\b"
)
LEAKED_CSS_COMMENT_RE = re.compile(r"(?i)existing\s+styles\.css\s+content\s+is\s+preserved")
OVERFLOW_X_HIDDEN_ROOT_RE = re.compile(
    r"(?is)(?:^|[},;\s])(?:html|body)(?:\s*,\s*(?:html|body))*\s*\{[^}]*overflow-x\s*:\s*hidden"
)
STICKY_POSITION_RE = re.compile(r"(?i)position\s*:\s*sticky")


class _DOMInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.has_doctype = False
        self.has_charset = False
        self.has_viewport = False
        self.has_header_or_nav = False
        self.has_main = False
        self.has_footer = False
        self.title = ""
        self.footer_text_parts: list[str] = []
        self.body_text_parts: list[str] = []
        self.ids: set[str] = set()
        self.duplicate_ids: list[str] = []
        self.h1_count = 0
        self.buttons_missing_type = 0
        self.id_text: dict[str, list[str]] = {}
        self.anchors: list[str] = []
        self.asset_refs: list[tuple[str, str]] = []
        self.section_headings: list[str] = []
        self._stack: list[tuple[str, str]] = []
        self._in_title = False
        self._in_heading = False
        self._in_script_or_style = False
        self._cur_heading: list[str] = []

    def handle_decl(self, decl: str) -> None:
        if decl.strip().lower().startswith("doctype html"):
            self.has_doctype = True

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        el_id = attr_map.get("id", "")
        if el_id:
            if el_id in self.ids:
                self.duplicate_ids.append(el_id)
            self.ids.add(el_id)
            self.id_text.setdefault(el_id, [])
        self._stack.append((t, el_id))

        if t in ("header", "nav"):
            self.has_header_or_nav = True
        elif t == "main":
            self.has_main = True
        elif t == "footer":
            self.has_footer = True
        elif t == "title":
            self._in_title = True
        elif t in ("script", "style"):
            self._in_script_or_style = True
        elif t == "button" and not attr_map.get("type", "").strip():
            self.buttons_missing_type += 1
        elif t in ("h1", "h2", "h3"):
            if t == "h1":
                self.h1_count += 1
            self._in_heading = True
            self._cur_heading = []
        elif t == "meta":
            if attr_map.get("charset", "").strip().lower() == "utf-8" or (
                attr_map.get("http-equiv", "").strip().lower() == "content-type"
                and "utf-8" in attr_map.get("content", "").lower()
            ):
                self.has_charset = True
            if (
                attr_map.get("name", "").lower() == "viewport"
                and "width=device-width" in attr_map.get("content", "").lower()
            ):
                self.has_viewport = True
        elif t == "a":
            href = attr_map.get("href", "")
            self.anchors.append(href)
        elif t == "link":
            if href := attr_map.get("href", ""):
                self.asset_refs.append(("link href", href))
        elif t in ("script", "img", "iframe", "source", "video", "audio") and (
            src := attr_map.get("src", "")
        ):
            self.asset_refs.append((f"{t} src", src))

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self._in_title = False
        elif t in ("script", "style"):
            self._in_script_or_style = False
        elif t in ("h1", "h2", "h3") and self._in_heading:
            self._in_heading = False
            heading = "".join(self._cur_heading).strip()
            if heading:
                self.section_headings.append(heading)
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i][0] == t:
                del self._stack[i:]
                break

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
        if self._in_heading:
            self._cur_heading.append(data)
        if not self._in_script_or_style:
            self.body_text_parts.append(data)
        for tag, el_id in self._stack:
            if tag == "footer":
                self.footer_text_parts.append(data)
            if el_id:
                self.id_text.setdefault(el_id, []).append(data)


@dataclass
class StructureCheckResult:
    passed: bool
    errors: list[str]


def check_site_structure(sandbox: SiteSandbox, spec: WebsiteSpecification) -> StructureCheckResult:
    """Validate HTML5 landmarks, semantics, links, theme colors, local assets, and anti-prompt-leak."""
    errors: list[str] = []
    try:
        raw_html = sandbox.read_file("index.html")
    except FileNotFoundError:
        return StructureCheckResult(
            passed=False,
            errors=["index.html is missing; call write_site_bundle or write_file first"],
        )

    try:
        css = sandbox.read_file("styles.css")
    except FileNotFoundError:
        css = ""
    if css:
        if EXTERNAL_CSS_URL_RE.search(css):
            errors.append(
                "styles.css contains an external http(s):// url(...); remove external URLs"
            )
        if LEAKED_CSS_COMMENT_RE.search(css):
            errors.append(
                "styles.css contains a leaked LLM preservation placeholder comment; write clean CSS"
            )
        if len(css.strip()) < 200 or css.count("{") < 3:
            errors.append(
                "styles.css is missing or too minimal (<200 bytes or <3 CSS rules); "
                "preserve existing CSS or write full responsive rules"
            )
        if STICKY_POSITION_RE.search(css) and OVERFLOW_X_HIDDEN_ROOT_RE.search(css):
            errors.append(
                "styles.css sets overflow-x: hidden on html/body alongside position: sticky; "
                "remove overflow-x: hidden so sticky headers work and layouts stay genuinely responsive"
            )
        css_lower = css.lower()
        for label, color in (
            ("primary_color", spec.theme.primary_color),
            ("background_color", spec.theme.background_color),
        ):
            if color and color.lower() not in css_lower:
                errors.append(
                    f"styles.css must apply spec.theme.{label} ({color}) in CSS variables or rules"
                )
    if EXTERNAL_CSS_URL_RE.search(raw_html):
        errors.append(
            "index.html contains an external http(s):// CSS url(...); remove external URLs"
        )

    parser = _DOMInspector()
    parser.feed(raw_html)

    if not parser.has_doctype:
        errors.append("index.html is missing <!DOCTYPE html>")
    if not parser.has_charset:
        errors.append('index.html is missing <meta charset="UTF-8">')
    if not parser.has_viewport:
        errors.append(
            'index.html is missing <meta name="viewport" content="width=device-width, initial-scale=1.0">'
        )
    if not parser.has_header_or_nav:
        errors.append("index.html must include a <header> or <nav> landmark")
    if not parser.has_main:
        errors.append("index.html must include a <main> landmark")
    if not parser.has_footer:
        errors.append("index.html must include a <footer> landmark")
    elif spec.footer_text.strip():
        actual_footer = " ".join(" ".join(parser.footer_text_parts).lower().split())
        expected_footer = " ".join(spec.footer_text.lower().split())
        if expected_footer not in actual_footer:
            errors.append(f"<footer> must include exact spec.footer_text {spec.footer_text!r}")

    if parser.h1_count != 1:
        errors.append(f"index.html must contain exactly one <h1> (found {parser.h1_count})")
    if parser.duplicate_ids:
        errors.append(
            f"index.html contains duplicate element id(s): {sorted(set(parser.duplicate_ids))}"
        )
    if parser.buttons_missing_type > 0:
        errors.append('all <button> elements must include an explicit type="button" attribute')

    visible_body = " ".join(" ".join(parser.body_text_parts).split())
    if m := PLACEHOLDER_TEXT_RE.search(visible_body):
        errors.append(
            f"index.html contains placeholder copy ({m.group(0)!r}); replace with authentic domain content or inline SVG"
        )

    for kind, ref in parser.asset_refs:
        lower = ref.strip().lower()
        if lower.startswith(("http://", "https://", "//")):
            errors.append(
                f"{kind}={ref!r} references an external URL; use local files or inline SVG only"
            )
        elif not lower.startswith("data:"):
            try:
                clean = sanitize_rel_path(ref)
                sandbox.read_file(clean)
            except (OSError, ValueError) as exc:
                errors.append(f"{kind}={ref!r} missing or invalid: {exc}")

    for href in parser.anchors:
        trimmed = href.strip()
        if not trimmed or trimmed == "#":
            errors.append(
                f"dead or empty link href={href!r}; point to a real #section-id, mailto:, or tel:"
            )
        elif trimmed.lower().startswith("javascript:"):
            errors.append(f"unsafe javascript: link href={href!r} is forbidden")
        elif trimmed.startswith("#"):
            target = trimmed[1:]
            if target not in parser.ids:
                errors.append(
                    f"broken anchor link href={href!r}: no element with id={target!r} exists"
                )

    for nav in spec.navigation:
        if nav.href and nav.href not in parser.anchors:
            errors.append(
                f"navigation link {nav.label!r} ({nav.href!r}) is missing from index.html"
            )

    for sec in spec.sections:
        if sec.id not in parser.ids:
            errors.append(f"missing element with id={sec.id!r} for section {sec.heading!r}")
            continue
        sec_text = " ".join(" ".join(parser.id_text.get(sec.id, [])).lower().split())
        for kw in sec.required_keywords:
            if kw and kw.lower() not in sec_text:
                errors.append(f"section #{sec.id} is missing required_keyword {kw!r}")
        purpose_norm = " ".join(sec.purpose.lower().split())
        if len(purpose_norm) >= 25 and purpose_norm in sec_text:
            errors.append(
                f"section #{sec.id} leaked spec.purpose instruction verbatim; "
                "write authentic user-facing domain copy instead"
            )

    return StructureCheckResult(passed=len(errors) == 0, errors=errors)


def inspect_dom_snapshot(sandbox: SiteSandbox) -> str:
    """Return a concise summary of HTML landmarks, headings, anchors, and text preview."""
    raw_html = sandbox.read_file("index.html")
    parser = _DOMInspector()
    parser.feed(raw_html)
    landmarks = [
        name
        for name, ok in (
            ("header/nav", parser.has_header_or_nav),
            ("main", parser.has_main),
            ("footer", parser.has_footer),
        )
        if ok
    ]
    return (
        f"title={parser.title.strip()!r}; landmarks={landmarks}; "
        f"ids={sorted(parser.ids)}; headings={parser.section_headings}; "
        f"anchors={parser.anchors}"
    )


def scan_external_urls(sandbox: SiteSandbox) -> list[str]:
    """Scan HTML/CSS/JS/SVG files inside sandbox for disallowed external URLs."""
    found: list[str] = []
    for rel in sandbox.list_files():
        if pathlib.PurePosixPath(rel).suffix.lower() not in {".html", ".css", ".js", ".svg"}:
            continue
        content = sandbox.read_file(rel)
        for match in EXTERNAL_ATTR_URL_RE.findall(content):
            found.append(f"{rel}: {match}")
        for match in EXTERNAL_CSS_URL_RE.findall(content):
            found.append(f"{rel}: {match}")
    return found
