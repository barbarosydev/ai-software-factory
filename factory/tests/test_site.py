"""Tests for the check of the developer's texts and for the page made from them."""

import pytest

from factory.contracts import Item, SiteContent, WebsiteSpecification
from factory.sites.content import check_content, missing_sections
from factory.sites.page import render_site


def test_sound_content_has_no_problems(spec: WebsiteSpecification, content: SiteContent) -> None:
    assert missing_sections(content, spec) == []
    assert check_content(content, spec) == []


def test_missing_section_is_named(spec: WebsiteSpecification, content: SiteContent) -> None:
    del content.sections[1]
    assert missing_sections(content, spec) == ["menu"]


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("In Berlin", "does not mention 'Neukölln'"),
        ("Neukölln, call +49 30 [Phone Number]", "placeholder '[Phone Number]'"),
        ("Neukölln TODO", "placeholder 'TODO'"),
        ("<b>Neukölln</b>", "contains '<b>'"),
        ("**Neukölln**", "contains '**'"),
        ("", "is empty"),
    ],
)
def test_problem_is_named(
    spec: WebsiteSpecification, content: SiteContent, text: str, problem: str
) -> None:
    content.sections[0].paragraphs = [text]
    assert any(problem in found for found in check_content(content, spec))


def test_copied_instructions_are_found_but_a_short_purpose_may_be_a_sentence(
    spec: WebsiteSpecification, content: SiteContent
) -> None:
    purpose = "Welcome visitors warmly and lead them to the menu and to the opening hours."
    spec.sections[1].purpose = purpose
    content.sections[1].paragraphs = [purpose]
    assert "repeats its instructions" in check_content(content, spec)[0]

    spec.sections[1].purpose = "Prices for women, men and children."
    content.sections[1].paragraphs = ["Prices for women, men and children."]
    assert check_content(content, spec) == []


def test_page_shows_every_field_and_escapes_it(
    spec: WebsiteSpecification, content: SiteContent
) -> None:
    content.sections[1].items.append(Item(name="<script>", description="", price=""))
    page = render_site(spec, content)["index.html"]
    assert "<h1>Coffee &amp; cake</h1>" in page
    assert "<h3>Cake</h3>" in page
    assert '<p class="price">4.50 €</p>' in page
    assert '<th scope="row">Daily</th><td>8:00 to 18:00</td>' in page
    assert 'href="tel:+49301234"' in page
    assert "<h3>&lt;script&gt;</h3>" in page
    assert "mailto:" not in page
