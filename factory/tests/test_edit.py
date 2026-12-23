"""Tests for the changes to a site that is online."""

from typing import Any

import pytest

from factory.contracts import ContentEdit, SiteContent, WebsiteSpecification
from factory.sites.edit import apply_edit, replaced_texts

EMPTY = {"paragraphs": [], "items": [], "rows": [], "address": "", "phone": "", "email": ""}


def edit(*replace: tuple[str, str, str], add: list[dict[str, Any]] | None = None) -> ContentEdit:
    changes = [dict(zip(("section_id", "old", "new"), change, strict=True)) for change in replace]
    return ContentEdit.model_validate(
        {"replace": changes, "add": [{**EMPTY, **new} for new in add or []]}
    )


def test_new_texts_leave_the_others_alone(spec: WebsiteSpecification, content: SiteContent) -> None:
    brunch = {"label": "Brunch, Sunday", "value": "10:00 to 14:00"}
    new = apply_edit(content, edit(add=[{"id": "hours", "rows": [brunch]}]), spec)
    assert new.sections[:2] == content.sections[:2]
    assert [row.label for row in new.section("hours").rows] == ["Daily", "Brunch, Sunday"]
    assert new.section("hours").phone == content.section("hours").phone
    assert replaced_texts(content, new) == []


def test_empty_text_removes_a_card_or_a_field(
    spec: WebsiteSpecification, content: SiteContent
) -> None:
    changes = edit(("menu", "Cake", ""), ("hours", "+49 (0)30 1234", ""))
    new = apply_edit(content, changes, spec)
    assert new.section("menu").items == []
    assert new.section("hours").phone == ""
    assert replaced_texts(content, new) == ["Cake", "Lemon cake", "4.50 €", "+49 (0)30 1234"]


def test_card_goes_away_in_one_piece_or_text_by_text(
    spec: WebsiteSpecification, content: SiteContent
) -> None:
    whole = apply_edit(content, edit(("menu", "Cake", "")), spec)
    texts = [("menu", text, "") for text in ("Cake", "Lemon cake", "4.50 €")]
    assert apply_edit(content, edit(*texts), spec) == whole
    assert apply_edit(content, edit(*reversed(texts)), spec) == whole


def test_sections_follow_the_specification(
    spec: WebsiteSpecification, content: SiteContent
) -> None:
    hero, _, hours = spec.sections
    team = hours.model_copy(update={"id": "team"})
    changed = spec.model_copy(update={"sections": [hero, team, hours]})
    new = apply_edit(content, edit(add=[{"id": "team", "paragraphs": ["Ana bakes"]}]), changed)
    assert [section.id for section in new.sections] == ["hero", "team", "hours"]


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        (edit(("menu", "Pie", "Tart")), "section 'menu' has no text 'Pie'"),
        (edit(("menu", "Cake", "Cake")), "replaced by the same text"),
        (edit(("team", "Ana", "Eva")), "section 'team' has no text 'Ana'"),
        (edit(add=[{"id": "team"}]), "there is no section 'team'"),
        (edit(add=[{"id": "hours", "phone": "110"}]), "use `replace` to change it"),
    ],
)
def test_edit_that_does_not_fit_is_an_error(
    spec: WebsiteSpecification, content: SiteContent, changes: ContentEdit, problem: str
) -> None:
    with pytest.raises(ValueError, match=problem):
        apply_edit(content, changes, spec)
