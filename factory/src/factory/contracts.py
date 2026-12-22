"""Typed contracts passed between the workflow and the agents."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, model_validator

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def validate_site_slug(slug: str) -> str:
    """Validate that a site slug is lowercase kebab-case and not reserved."""
    if not slug or slug == "_template":
        raise ValueError(f"invalid site_slug {slug!r}: reserved or empty")
    if not SLUG_RE.match(slug):
        raise ValueError(f"invalid site_slug {slug!r}: must match ^[a-z0-9]+(?:-[a-z0-9]+)*$")
    return slug


class IssueComment(BaseModel):
    id: int
    author: str
    body: str
    created_at: str


class CustomerIssueInput(BaseModel):
    issue_number: int
    issue_title: str
    issue_body: str
    request_type: str = "new_website"
    target_site_slug: str = ""
    existing_sites: list[str] = Field(default_factory=list)
    clarifications: list[IssueComment] = Field(default_factory=list)


# Each one is an SVG file in sites/template/icons/.
Icon = Literal[
    "art",
    "book",
    "bread",
    "business",
    "camera",
    "coffee",
    "event",
    "fitness",
    "flower",
    "health",
    "nature",
    "restaurant",
    "scissors",
    "shop",
    "tools",
    "wine",
]


class ThemeSpec(BaseModel):
    primary_color: str = "#2C1A12"
    background_color: str = "#FAF6F0"
    accent_color: str = "#C87D44"
    heading_font: Literal["serif", "sans-serif"] = "serif"
    icon: Icon = "shop"


class NavLinkSpec(BaseModel):
    label: str
    href: str


class SectionSpec(BaseModel):
    id: str
    heading: str
    purpose: str = ""
    required_keywords: list[str] = Field(default_factory=list)


class WebsiteSpecification(BaseModel):
    schema_version: str = "v1"
    site_slug: str
    operation: Literal["create", "modify"] = "create"
    category: str = "Local Business"
    language: str = Field(default="en", pattern=r"^[a-z]{2}$")
    business_name: str = Field(min_length=1)
    page_title: str = Field(min_length=1)
    tagline: str = ""
    theme: ThemeSpec = Field(default_factory=ThemeSpec)
    navigation: list[NavLinkSpec] = Field(min_length=1)
    sections: list[SectionSpec] = Field(min_length=3, max_length=8)
    footer_text: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_invariants(self) -> WebsiteSpecification:
        validate_site_slug(self.site_slug)
        if not self.page_title.strip():
            raise ValueError("page_title must not be empty")
        for color in (
            self.theme.primary_color,
            self.theme.background_color,
            self.theme.accent_color,
        ):
            if not HEX_COLOR_RE.match(color):
                raise ValueError(f"theme color {color!r} must be a 6-digit hex code")
        seen: set[str] = set()
        for sec in self.sections:
            if not SLUG_RE.match(sec.id):
                raise ValueError(f"invalid section id {sec.id!r}: must be lowercase kebab-case")
            if sec.id in seen:
                raise ValueError(f"duplicate section id {sec.id!r}")
            seen.add(sec.id)
            if not sec.heading.strip():
                raise ValueError(f"section {sec.id!r} heading must not be empty")
        for link in self.navigation:
            if link.href.removeprefix("#") not in seen:
                raise ValueError(f"navigation link {link.href!r} must be # and the id of a section")
        return self


class PMDecisionOutput(BaseModel):
    status: Literal["ready", "needs_clarification", "rejected"]
    rejection_reason: str = ""
    clarification_questions: list[str] = Field(default_factory=list)
    spec: WebsiteSpecification | None = None

    @model_validator(mode="after")
    def validate_decision(self) -> PMDecisionOutput:
        if self.status == "ready" and self.spec is None:
            raise ValueError("status is ready but spec is None")
        if self.status == "needs_clarification" and not self.clarification_questions:
            raise ValueError("status is needs_clarification but clarification_questions is empty")
        if self.status == "rejected" and not self.rejection_reason.strip():
            raise ValueError("status is rejected but rejection_reason is empty")
        return self


class Item(BaseModel):
    """A product, a service, a person or anything else that gets a card."""

    name: str
    description: str
    price: str = Field(description="With the currency, or empty")


class Row(BaseModel):
    """A line of a table, such as a day with its opening hours or a service with its price."""

    label: str
    value: str


class SectionContent(BaseModel):
    """The texts below the heading of a section. The page shows them in this order."""

    id: str = Field(description="The id of the section in the specification")
    paragraphs: list[str] = Field(max_length=5)
    items: list[Item] = Field(max_length=12)
    rows: list[Row] = Field(max_length=20)
    address: str = Field(description="Street and city, separated by a comma, or empty")
    phone: str
    email: str

    def texts(self) -> list[str]:
        """Return every text of the section that is not empty."""
        items = [text for item in self.items for text in (item.name, item.description, item.price)]
        rows = [text for row in self.rows for text in (row.label, row.value)]
        texts = [*self.paragraphs, *items, *rows, self.address, self.phone, self.email]
        return [text for text in texts if text.strip()]


class SiteContent(BaseModel):
    """What the developer agent writes: plain texts. The page template makes the HTML."""

    sections: list[SectionContent] = Field(max_length=8)

    def section(self, section_id: str) -> SectionContent:
        return next(section for section in self.sections if section.id == section_id)


class DeveloperTask(BaseModel):
    """What the developer agent works from. On a repair it holds the last content and findings."""

    issue: CustomerIssueInput
    spec: WebsiteSpecification
    content: SiteContent | None = None
    findings: list[str] = Field(default_factory=list)


class SiteDraft(BaseModel):
    """One version of a site, to be written to the folder of its build and checked there."""

    build_id: str
    spec: WebsiteSpecification
    content: SiteContent


class CheckReport(BaseModel):
    """The result of the browser checks."""

    passed: list[str] = Field(default_factory=list)
    findings: list[str] = Field(default_factory=list)


class ReviewTask(BaseModel):
    issue: CustomerIssueInput
    draft: SiteDraft


class Review(BaseModel):
    """The verdict of the reviewer agent. The model describes the page first, then decides."""

    summary: str
    findings: list[str]
    approved: bool

    @model_validator(mode="after")
    def validate_findings(self) -> Review:
        if self.approved == bool(self.findings):
            raise ValueError("reject a page with findings, and approve one without")
        return self


class BuildResult(BaseModel):
    """How a build ended. Only `verified` means that the checks passed and the reviewer agreed."""

    status: Literal["verified", "failed", "needs_clarification", "rejected"]
    decision: PMDecisionOutput
    attempts: int = 0
    site_dir: str = ""
    checks: CheckReport | None = None
    review: Review | None = None
    developer_error: str = Field(default="", description="Why the last answer was unusable")
