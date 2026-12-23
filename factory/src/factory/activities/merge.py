"""Merges the websites a person approved."""

from typing import Any

from factory.activities.github import call
from factory.settings import get_github_settings

Json = dict[str, Any]


async def merge_approved() -> list[int]:
    """Merge every pull request of the factory that is approved and ready. Return the numbers."""
    merged = []
    for listed in await call("GET", "pulls", state="open", base="main", per_page=100):
        number = listed["number"]
        if not _is_from_factory(listed) or not await _is_approved(listed):
            continue
        # Only the full answer has this. "clean" means no conflict and no check that failed or runs.
        if (await call("GET", f"pulls/{number}"))["mergeable_state"] != "clean":
            continue
        # GitHub refuses the merge if the branch has moved since the approval.
        approved = {"merge_method": "squash", "sha": listed["head"]["sha"]}
        await call("PUT", f"pulls/{number}/merge", approved)
        merged.append(number)
    return merged


def _is_from_factory(pull_request: Json) -> bool:
    """Tell if the branch is one of the factory's, and not of a fork with the same name."""
    head = pull_request["head"]
    own_repo = bool(head["repo"]) and head["repo"]["full_name"] == get_github_settings().repo
    return own_repo and head["ref"].startswith("factory/issue-") and not pull_request["draft"]


async def _is_approved(pull_request: Json) -> bool:
    """Tell if the last word of our people on exactly this version is a yes."""
    last_word = {}
    path = f"pulls/{pull_request['number']}/reviews"
    for review in await call("GET", path, per_page=100):
        author = review["user"]["login"] if review["user"] else ""
        if author in get_github_settings().requesters and review["state"] != "COMMENTED":
            last_word[author] = review
    return bool(last_word) and all(
        review["state"] == "APPROVED" and review["commit_id"] == pull_request["head"]["sha"]
        for review in last_word.values()
    )
