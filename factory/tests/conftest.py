"""Settings and sample data shared by the tests. No test reaches a real service."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from factory.contracts import NavLinkSpec, SectionSpec, SiteBundle, WebsiteSpecification
from factory.settings import Settings, get_settings


@pytest.fixture
def settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Settings]:
    for name in ("PM", "DEV", "REVIEW"):
        monkeypatch.setenv(f"FACTORY_{name}_AGENT_KEY", f"{name.lower()}-value")
    monkeypatch.setenv("FACTORY_WEBSITES_REPO", str(tmp_path))
    monkeypatch.setenv("FACTORY_BUILDS_DIR", str(tmp_path / "builds"))
    get_settings.cache_clear()
    yield get_settings()
    get_settings.cache_clear()


@pytest.fixture
def spec() -> WebsiteSpecification:
    return WebsiteSpecification(
        site_slug="cafe-luna",
        page_title="Café Luna",
        footer_text="© 2026 Café Luna · Weserstraße 5, Berlin",
        navigation=[NavLinkSpec(label="Menu", href="#menu")],
        sections=[
            SectionSpec(id="hero", heading="Café Luna", required_keywords=["Neukölln"]),
            SectionSpec(id="menu", heading="Menu"),
            SectionSpec(id="hours", heading="Hours"),
        ],
    )


@pytest.fixture
def bundle() -> SiteBundle:
    """A site that fits the `spec` fixture and passes the structure check."""
    return SiteBundle(
        index_html="""<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Café Luna</title><link rel="stylesheet" href="styles.css"></head>
<body>
  <header><nav><a href="#menu">Menu</a></nav></header>
  <main>
    <section id="hero"><h1>Café Luna</h1><p>Coffee in Neukölln</p></section>
    <section id="menu"><h2>Menu</h2></section>
    <section id="hours"><h2>Hours</h2></section>
  </main>
  <footer>© 2026 Café Luna · Weserstraße 5, Berlin</footer>
</body>
</html>""",
        styles_css=(
            ":root { --primary: #2C1A12; --bg: #FAF6F0; } "
            "body { margin: 0; color: var(--primary); background: var(--bg); font-family: system-ui; } "
            "header, main, footer { padding: 1.5rem; max-width: 72rem; margin: 0 auto; } "
            "nav a { color: var(--primary); }"
        ),
        script_js="",
        summary="A page for the café.",
    )
