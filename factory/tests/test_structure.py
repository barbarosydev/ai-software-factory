"""Tests for the static site checks."""

import pytest

from factory.contracts import SiteBundle, WebsiteSpecification
from factory.sites.structure import check_site_structure, outline_page


def test_sound_site_has_no_errors(spec: WebsiteSpecification, bundle: SiteBundle) -> None:
    assert check_site_structure(bundle.files(), spec) == []


def test_missing_files_are_reported(spec: WebsiteSpecification, bundle: SiteBundle) -> None:
    assert check_site_structure({}, spec) == ["index.html is missing"]
    errors = check_site_structure({"index.html": bundle.index_html}, spec)
    assert "styles.css is missing" in errors


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ('<meta charset="UTF-8">', "", "missing <meta charset"),
        ("Weserstraße", "Weserstrañe", "<footer> must contain"),
        ("Neukölln", "Berlin", "does not mention 'Neukölln'"),
        ('<a href="#menu">Menu</a>', "", "navigation link 'Menu'"),
        ("<h2>Menu</h2>", "<h1>Menu</h1>", "exactly one <h1>"),
        ('<section id="hours">', '<section id="menu">', "used more than once"),
        ("<h2>Hours</h2>", "<button>Hours</button>", 'type="button"'),
        ("<h2>Hours</h2>", "<p>Map location placeholder</p>", "placeholder text"),
        ("<h2>Hours</h2>", '<a href="#">Hours</a>', "leads nowhere"),
        ("<h2>Hours</h2>", '<a href="#team">Team</a>', "has no element with that id"),
        ("<h2>Hours</h2>", '<img src="https://cdn.example/a.png">', "external URL"),
        ("<h2>Hours</h2>", '<img src="photo.svg">', "does not exist"),
        ("<h2>Hours</h2>", '<img src="../secret.svg">', "does not exist"),
    ],
)
def test_html_mistakes(
    spec: WebsiteSpecification, bundle: SiteBundle, old: str, new: str, expected: str
) -> None:
    files = bundle.files() | {"index.html": bundle.index_html.replace(old, new)}
    assert expected in "\n".join(check_site_structure(files, spec))


@pytest.mark.parametrize(
    ("css", "expected"),
    [
        ("/* wiped */", "too short"),
        ("/* Existing styles.css content is preserved */", "comment in place of the styles"),
        ('body { background: url("https://cdn.example/bg.png"); }', "external URL"),
        ("body { overflow-x: hidden; } header { position: sticky; }", "overflow-x: hidden"),
        ("body { color: red; }", "theme.primary_color"),
    ],
)
def test_css_mistakes(
    spec: WebsiteSpecification, bundle: SiteBundle, css: str, expected: str
) -> None:
    errors = check_site_structure(bundle.files() | {"styles.css": css}, spec)
    assert expected in "\n".join(errors)


def test_leaked_instruction_is_reported(spec: WebsiteSpecification, bundle: SiteBundle) -> None:
    spec.sections[0].purpose = "Welcome visitors with the tagline and a call to action."
    html = bundle.index_html.replace("Coffee in", spec.sections[0].purpose)
    errors = check_site_structure(bundle.files() | {"index.html": html}, spec)
    assert "repeats its instructions" in "\n".join(errors)


def test_outline_names_the_headings(bundle: SiteBundle) -> None:
    assert "h1: Café Luna\nh2: Menu\nh2: Hours\nlink: Menu -> #menu" in outline_page(
        bundle.index_html
    )
