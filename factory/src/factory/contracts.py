"""Typed contracts passed between the workflow and the agents."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def validate_site_slug(slug: str) -> str:
    """Validate that a site slug is lowercase kebab-case and not reserved."""
    if not slug or slug == "_template":
        raise ValueError(f"invalid site_slug {slug!r}: reserved or empty")
    if not SLUG_RE.match(slug):
        raise ValueError(f"invalid site_slug {slug!r}: must match ^[a-z0-9]+(?:-[a-z0-9]+)*$")
    return slug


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
        headings = [section.heading for section in self.sections]
        labels = [link.label for link in self.navigation]
        for title in (self.business_name, self.page_title, *headings, *labels):
            if not any(character.isalnum() for character in title):
                raise ValueError(f"{title!r} is not a title a visitor can read")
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

    model_config = ConfigDict(str_strip_whitespace=True)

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

    def texts(self) -> list[str]:
        return [text for section in self.sections for text in section.texts()]


class Replacement(BaseModel):
    """One text of a section that becomes another one."""

    section_id: str
    old: str = Field(description="The complete current text, copied exactly")
    new: str = Field(description="The complete new text, or empty to remove it")


class ContentEdit(BaseModel):
    """What the editor agent changes. Code applies it, so every other text stays as it is."""

    replace: list[Replacement] = Field(max_length=30)
    add: list[SectionContent] = Field(
        max_length=8, description="New texts only, with the id of the section they belong to"
    )


class CurrentSite(BaseModel):
    """A site as it is on the main branch, before a change."""

    spec: WebsiteSpecification
    content: SiteContent


LATER_ANSWERS = "Later answers of the customer. They replace what is written above:"


class CustomerRequest(BaseModel):
    """What a customer wants: a new site, or a change to one that exists."""

    title: str
    body: str
    replies: list[str] = Field(default_factory=list, description="Answers to our questions")
    target_slug: str = Field(default="", description="The folder the customer asked for")
    existing_sites: list[str] = Field(default_factory=list)
    current_site: CurrentSite | None = None

    @property
    def text(self) -> str:
        """Everything the customer wrote."""
        answers = [LATER_ANSWERS, *self.replies] if self.replies else []
        return "\n\n".join([self.title, self.body, *answers])

    @property
    def known_facts(self) -> str:
        """Every text that contact data may be taken from."""
        if not self.current_site:
            return self.text
        spec, content = self.current_site.spec, self.current_site.content
        return "\n".join([self.text, spec.model_dump_json(), *content.texts()])


class DeveloperTask(BaseModel):
    """What the developer or the editor agent works from.

    The content is empty for a new site, the page that is online for a change, and the last
    version for a repair. Findings are what the browser checks said about that version.
    """

    request: CustomerRequest
    spec: WebsiteSpecification
    content: SiteContent = SiteContent(sections=[])
    findings: list[str] = Field(default_factory=list)


class SiteDraft(BaseModel):
    """One version of a site, to be written to the folder of its build and checked there."""

    build_id: str
    spec: WebsiteSpecification
    content: SiteContent

    def texts(self) -> list[str]:
        """Return everything a visitor can read."""
        headings = [section.heading for section in self.spec.sections]
        return [*headings, *self.content.texts(), self.spec.footer_text]


class CheckReport(BaseModel):
    """The result of the browser checks."""

    passed: list[str] = Field(default_factory=list)
    findings: list[str] = Field(default_factory=list)


class ReviewTask(BaseModel):
    request: CustomerRequest
    draft: SiteDraft


class Review(BaseModel):
    """What the reviewer agent noticed. A person reads it and decides."""

    summary: str
    findings: list[str]


class BuildResult(BaseModel):
    """How a build ended. `verified` means that all browser checks passed."""

    status: Literal["verified", "failed", "needs_clarification", "rejected"]
    decision: PMDecisionOutput
    attempts: int = 0
    site_dir: str = ""
    replaced_texts: list[str] = Field(
        default_factory=list, description="Texts of the current site that the new one has not"
    )
    checks: CheckReport | None = None
    review: Review | None = None
    developer_error: str = Field(default="", description="Why the last answer was unusable")


class IssueUpdate(BaseModel):
    """The next state of an issue. Its label is the only record of where a request stands."""

    issue_number: int
    label: Literal["running", "waiting", "review", "failed", "rejected"]
    comment: str = ""
    close: bool = False


class PullRequestTask(BaseModel):
    issue_number: int
    result: BuildResult
