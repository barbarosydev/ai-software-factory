"""Settings and sample data shared by the tests. No test reaches a real service."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from factory.contracts import (
    NavLinkSpec,
    SectionSpec,
    SiteContent,
    WebsiteSpecification,
)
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
        business_name="Café Luna",
        page_title="Café Luna",
        footer_text="© 2026 Café Luna · Weserstraße 5, Berlin",
        navigation=[NavLinkSpec(label="Menu", href="#menu")],
        sections=[
            SectionSpec(id="hero", heading="Coffee & cake", required_keywords=["Neukölln"]),
            SectionSpec(id="menu", heading="Menu"),
            SectionSpec(id="hours", heading="Hours"),
        ],
    )


@pytest.fixture
def content() -> SiteContent:
    """Content that fits the `spec` fixture and passes the check."""
    empty = {"paragraphs": [], "items": [], "rows": [], "address": "", "phone": "", "email": ""}
    cake = {"name": "Cake", "description": "Lemon cake", "price": "4.50 €"}
    hours = {"label": "Daily", "value": "8:00 to 18:00"}
    return SiteContent.model_validate(
        {
            "sections": [
                {**empty, "id": "hero", "paragraphs": ["In Neukölln"]},
                {**empty, "id": "menu", "items": [cake]},
                {**empty, "id": "hours", "rows": [hours], "phone": "+49 (0)30 1234"},
            ]
        }
    )
