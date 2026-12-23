"""Reads what customers ask for in GitHub issues, and answers them."""

import base64
from typing import Any

from temporalio import activity
from temporalio.exceptions import ApplicationError

from factory.activities.github import call
from factory.activities.issue_form import chosen_text, is_change, target_slug
from factory.contracts import (
    CurrentSite,
    CustomerRequest,
    IssueUpdate,
    SiteContent,
    WebsiteSpecification,
)
from factory.errors import UNKNOWN_SITE
from factory.settings import get_github_settings

LABEL_PREFIX = "factory:"
READY = "factory:ready"
WAITING = "factory:waiting"

Json = dict[str, Any]


def _labels(issue: Json) -> list[str]:
    return [label["name"] for label in issue["labels"]]


def _is_requester(item: Json) -> bool:
    """Tell if an issue or a comment is from somebody the factory works for."""
    return bool(item["user"]) and item["user"]["login"] in get_github_settings().requesters


async def _comments(number: int) -> list[Json]:
    comments: list[Json] = await call("GET", f"issues/{number}/comments", per_page=100)
    return comments


async def _is_due(issue: Json) -> bool:
    """Tell if it is the factory's turn: the issue is ready, or our question was answered."""
    if issue["state"] != "open" or "pull_request" in issue or not _is_requester(issue):
        return False
    if READY in _labels(issue):
        return True
    comments = await _comments(issue["number"]) if WAITING in _labels(issue) else []
    return bool(comments) and _is_requester(comments[-1])


async def due_issues() -> list[int]:
    """Return the numbers of the issues to work on, oldest first."""
    due = []
    for label in (READY, WAITING):
        issues = await call("GET", "issues", labels=label, direction="asc", per_page=100)
        due += [issue["number"] for issue in issues if await _is_due(issue)]
    return due


async def _read_file(path: str) -> str:
    return base64.b64decode((await call("GET", f"contents/{path}"))["content"]).decode()


async def _site_names() -> list[str]:
    folders = [
        item["name"] for item in await call("GET", "contents/sites") if item["type"] == "dir"
    ]
    return [name for name in folders if not name.startswith("_")]


async def _current_site(slug: str) -> CurrentSite:
    folder = f"sites/{slug}"
    if "content.json" not in [item["name"] for item in await call("GET", f"contents/{folder}")]:
        raise ApplicationError(
            f"{folder} has no content.json, so its texts cannot be changed", non_retryable=True
        )
    return CurrentSite(
        spec=WebsiteSpecification.model_validate_json(await _read_file(f"{folder}/spec.json")),
        content=SiteContent.model_validate_json(await _read_file(f"{folder}/content.json")),
    )


@activity.defn
async def read_request(issue_number: int) -> CustomerRequest | None:
    """Return what the customer wants, or nothing when it is not the factory's turn any more."""
    issue = await call("GET", f"issues/{issue_number}")
    if not await _is_due(issue):
        return None
    body = issue["body"] or ""
    slug, sites = target_slug(body), await _site_names()
    if is_change(body) and slug not in sites:
        raise ApplicationError(
            f"There is no site {slug!r}. Sites: {', '.join(sites)}",
            type=UNKNOWN_SITE,
            non_retryable=True,
        )
    replies = [c["body"] for c in await _comments(issue_number) if _is_requester(c)]
    return CustomerRequest(
        title=issue["title"],
        body=chosen_text(body),
        replies=replies,
        target_slug=slug,
        existing_sites=sites,
        current_site=await _current_site(slug) if is_change(body) else None,
    )


@activity.defn
async def update_issue(update: IssueUpdate) -> None:
    """Move an issue to its next state and tell the customer why."""
    path = f"issues/{update.issue_number}"
    others = [x for x in _labels(await call("GET", path)) if not x.startswith(LABEL_PREFIX)]
    await call("PUT", f"{path}/labels", {"labels": [*others, LABEL_PREFIX + update.label]})
    if update.comment:
        await call("POST", f"{path}/comments", {"body": update.comment})
    if update.close:
        await call("PATCH", path, {"state": "closed", "state_reason": "not_planned"})
