"""Tests for the check of the developer's texts and for the page made from them."""

import pytest

from factory.contracts import Item, Row, SiteContent, WebsiteSpecification
from factory.sites.content import (
    check_content,
    missing_prices,
    missing_sections,
    outdated_prices,
    repeated_prices,
    unknown_prices,
)
from factory.sites.page import render_site

REQUEST = "A page for my café. Call +49 (0)30 1234."


def test_sound_content_has_no_problems(spec: WebsiteSpecification, content: SiteContent) -> None:
    assert check_content(content, spec, REQUEST) == []


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("In Berlin", "must contain exactly these words: 'Neukölln'"),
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
    assert any(problem in found for found in check_content(content, spec, REQUEST))


def test_everything_is_said_once(spec: WebsiteSpecification, content: SiteContent) -> None:
    hero, menu, hours = content.sections
    hero.items = menu.items
    hours.rows = [Row(label="15:00", value="Cake")]
    hours.address = "Weserstraße 5"
    hours.paragraphs = ["Visit us at Weserstraße 5."]
    assert check_content(content, spec, REQUEST + " Weserstraße 5") == [
        "'Cake' is on the page 3 times; keep it in one place",
        "section 'hours' repeats 'Weserstraße 5'; keep it only in its own field",
    ]


def test_missing_section_is_named(spec: WebsiteSpecification, content: SiteContent) -> None:
    del content.sections[1]
    assert missing_sections(content, spec) == ["menu"]


def test_address_has_only_words_of_the_customer(
    spec: WebsiteSpecification, content: SiteContent
) -> None:
    content.sections[2].address = "Weserstrae 5, Berlin"
    request = REQUEST + " Weserstraße 5 in Berlin"
    assert check_content(content, spec, request) == [
        "the customer did not write 'Weserstrae'; copy the address exactly"
    ]


def test_price_of_the_customer_must_be_on_the_page(content: SiteContent) -> None:
    assert missing_prices(content, "Cake for 4.50 €, open from 8") == []
    assert missing_prices(content, "Cake for 50 €, tea 5 EUR") == [
        "the customer wrote '50 €', and it is not on the page",
        "the customer wrote '5 EUR', and it is not on the page",
    ]


@pytest.mark.parametrize("price", ["4.50 €", "£4.50", "4,50 Euro"])
def test_price_is_said_once_so_that_a_change_reaches_it(content: SiteContent, price: str) -> None:
    cake = content.sections[1].items[0]
    cake.price = price
    assert repeated_prices(content) == []
    assert unknown_prices(content, "Cake 5") == [price]
    cake.description = "Lemon cake for 4.50 €, in 4 sizes"
    assert repeated_prices(content) == [
        "the description of 'Cake' repeats its price; keep it only in `price`"
    ]

    dearer = content.model_copy(deep=True)
    assert outdated_prices(content, dearer) == []
    dearer.sections[1].items[0].price = "5 €"
    assert outdated_prices(content, dearer) == [
        f"'Lemon cake for 4.50 €, in 4 sizes' still has the old price {price!r}; replace it as well"
    ]


def test_blank_field_counts_as_empty(spec: WebsiteSpecification, content: SiteContent) -> None:
    blank = content.model_dump()
    blank["sections"][0]["email"] = " "
    page = render_site(spec, SiteContent.model_validate(blank))["index.html"]
    assert "mailto:" not in page


def test_contact_data_must_come_from_the_customer(
    spec: WebsiteSpecification, content: SiteContent
) -> None:
    content.sections[2].phone = "+49 (0) 301234"
    content.sections[2].email = "info@cafe-luna.com"
    assert check_content(content, spec, REQUEST) == [
        "the customer did not give 'info@cafe-luna.com'; leave the field empty"
    ]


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
