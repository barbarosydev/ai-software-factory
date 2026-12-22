"""Tests for the contracts between the workflow and the agents."""

import pytest
from pydantic import ValidationError

from factory.contracts import (
    NavLinkSpec,
    PMDecisionOutput,
    SectionSpec,
    WebsiteSpecification,
    validate_site_slug,
)


def _sample_spec() -> WebsiteSpecification:
    return WebsiteSpecification(
        site_slug="kaffeekultur-berlin",
        business_name="Kaffeekultur Berlin",
        page_title="Kaffeekultur Berlin",
        navigation=[NavLinkSpec(label="Menu", href="#menu")],
        footer_text="© 2026 Kaffeekultur Berlin",
        sections=[
            SectionSpec(id="hero", heading="Kaffeekultur", purpose="Welcome"),
            SectionSpec(id="menu", heading="Menu", purpose="Drinks"),
            SectionSpec(id="hours", heading="Hours", purpose="Schedule"),
        ],
    )


def test_validate_site_slug_rejects_reserved_and_traversal() -> None:
    assert validate_site_slug("kaffeekultur-berlin") == "kaffeekultur-berlin"
    for bad in ("", "_template", "../etc", "Cafe_Berlin", "a/b"):
        with pytest.raises(ValueError):
            validate_site_slug(bad)


def test_pm_decision_invariants() -> None:
    ready = PMDecisionOutput(status="ready", spec=_sample_spec())
    assert ready.spec is not None

    with pytest.raises(ValueError):
        PMDecisionOutput(status="ready", spec=None)

    with pytest.raises(ValueError):
        PMDecisionOutput(status="needs_clarification", clarification_questions=[])

    with pytest.raises(ValueError):
        PMDecisionOutput(status="rejected", rejection_reason="   ")


def test_navigation_must_lead_to_a_section() -> None:
    spec = _sample_spec().model_dump()
    spec["navigation"] = [{"label": "Team", "href": "#team"}]
    with pytest.raises(ValueError, match="#team"):
        WebsiteSpecification.model_validate(spec)


@pytest.mark.parametrize("heading", ["", " ", ":"])
def test_heading_must_be_readable(heading: str) -> None:
    spec = _sample_spec().model_dump()
    spec["sections"][2]["heading"] = heading
    with pytest.raises(ValidationError, match="not a title"):
        WebsiteSpecification.model_validate(spec)
