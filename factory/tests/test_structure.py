"""Tests for the checks on the developer's content."""

import pytest

from factory.contracts import SiteContent, WebsiteSpecification
from factory.sites.page import render_site
from factory.sites.structure import check_content, outline_page


def test_sound_content_has_no_errors(spec: WebsiteSpecification, content: SiteContent) -> None:
    assert check_content(content, spec) == []


def test_every_section_is_needed_once(spec: WebsiteSpecification, content: SiteContent) -> None:
    content.sections[1] = content.sections[0]
    assert check_content(content, spec) == [
        "send each of these sections exactly once: hero, menu, hours"
    ]


@pytest.mark.parametrize(
    ("html", "expected"),
    [
        ("<h1>Cake</h1><script></script>", "must not contain h1, script"),
        ("<h4>Cake</h4>", "must be an <h3>"),
        ('<img src="cake.png">', "there are none"),
        ('<p style="color: red">Cake</p>', "style or script attributes"),
        ('<p onclick="x()">Cake</p>', "style or script attributes"),
        ('<p id="hours">Cake</p>', "already used: hours"),
        ("<button>Order</button>", 'type="button"'),
        ('<a href="#">Order</a>', "leads nowhere"),
        ('<a href="#team">Team</a>', "leads nowhere"),
        ('<a href="https://example.com">Order</a>', "leads nowhere"),
        ("<p>Lorem ipsum</p>", "placeholder text"),
        ("<p>Show every cake with its price and a short text.</p>", "repeats its instructions"),
    ],
)
def test_html_mistakes(
    spec: WebsiteSpecification, content: SiteContent, html: str, expected: str
) -> None:
    spec.sections[1].purpose = "Show every cake with its price and a short text."
    content.sections[1].html = html
    assert expected in "\n".join(check_content(content, spec))


def test_missing_keyword(spec: WebsiteSpecification, content: SiteContent) -> None:
    content.sections[0].html = "<p>In Berlin</p>"
    assert check_content(content, spec) == ["section 'hero' does not mention 'Neukölln'"]


@pytest.mark.parametrize(
    ("css", "expected"),
    [
        (".cake { color: var(--text); /* open", "never closed"),
        (".cake { color: var(--text);", "never closed"),
        (".cake { background: url(cake.png); }", "must not load"),
        (".cake { color: #FFF; }", "color variables"),
    ],
)
def test_css_mistakes(
    spec: WebsiteSpecification, content: SiteContent, css: str, expected: str
) -> None:
    content.css = css
    assert expected in "\n".join(check_content(content, spec))


@pytest.mark.parametrize("svg", ["<p>Cake</p>", "<svg><text>Cake</text></svg>"])
def test_svg_mistakes(spec: WebsiteSpecification, content: SiteContent, svg: str) -> None:
    content.hero_svg = svg
    assert "hero_svg must be" in "\n".join(check_content(content, spec))


def test_page_escapes_the_specification_and_keeps_the_content(
    spec: WebsiteSpecification, content: SiteContent
) -> None:
    spec.business_name = "<b>Luna</b>"
    html = render_site(spec, content)["index.html"]
    assert html.startswith("<!DOCTYPE html>")
    assert "&lt;b&gt;Luna" in html
    assert '<p class="lead">In Neukölln</p>' in html


def test_outline_names_headings_and_links(spec: WebsiteSpecification, content: SiteContent) -> None:
    outline = outline_page(render_site(spec, content)["index.html"])
    assert "h1: Coffee & cake\nh2: Menu\nh3: Cake\nh2: Hours" in outline
    assert "link: Menu -> #menu" in outline
