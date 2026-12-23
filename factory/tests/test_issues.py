"""Tests for the GitHub loop, against a small GitHub in memory."""

import asyncio
import base64
import json
import re
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import httpx2
import pytest
from githubkit import GitHub

from factory.activities import github, issues, pull_request
from factory.activities.issue_form import chosen_text, is_change, target_slug
from factory.activities.merge import merge_approved
from factory.contracts import (
    BuildResult,
    CheckReport,
    IssueUpdate,
    PMDecisionOutput,
    PullRequestTask,
    Review,
    SiteContent,
    WebsiteSpecification,
)
from factory.settings import Settings

NEW_SITE = """### Site Slug (optional)

_No response_

### What should the website include?

A page for my café

### Desired Sections

- [X] Menu with prices
- [ ] Interactive FAQ
"""
CHANGE = "### Target Site Slug\n\ncafe-luna\n\n### Requested Changes\n\nOpen on Sunday"


class FakeGitHub:
    """Answers the requests of the factory and remembers what it changed."""

    def __init__(self, spec: WebsiteSpecification, content: SiteContent) -> None:
        self.labels = ["bug", "factory:ready"]
        self.author = "barbarosydev"
        self.body = NEW_SITE
        self.comments: list[tuple[str, str]] = []
        self.branch_exists = False
        self.open_pull_requests: list[dict[str, Any]] = []
        self.mergeable_state = "clean"
        self.reviews = [("barbarosydev", "APPROVED", "new")]
        self.files = {
            "sites/cafe-luna/spec.json": spec.model_dump_json(),
            "sites/cafe-luna/content.json": content.model_dump_json(),
        }
        self.changes: list[tuple[str, str, Any]] = []

    def wait_for_answer(self, answers: list[tuple[str, str]]) -> None:
        self.labels = ["factory:waiting"]
        self.comments = [("factory[bot]", "Which language?"), *answers]

    def issue(self) -> dict[str, Any]:
        labels = [{"name": name} for name in self.labels]
        user = {"login": self.author}
        return dict(number=7, state="open", title="Café", body=self.body, labels=labels, user=user)

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        path = re.sub("^/repos/barbarosydev/ai-factory-websites/", "", request.url.path)
        if request.method != "GET":
            data = json.loads(request.content)
            self.changes.append((request.method, path, data))
            return httpx2.Response(200, json=self.changed(path, data))
        if path == "issues":
            wanted = request.url.params["labels"]
            return httpx2.Response(200, json=[self.issue()] if wanted in self.labels else [])
        if path == "git/ref/heads/factory/issue-7" and not self.branch_exists:
            return httpx2.Response(404, json={})
        return httpx2.Response(200, json=self.read(path))

    def read(self, path: str) -> Any:
        if path == "issues/7":
            return self.issue()
        if path == "issues/7/comments":
            return [{"user": {"login": login}, "body": body} for login, body in self.comments]
        if path == "contents/sites":
            return [{"type": "dir", "name": name} for name in ("_template", "cafe-luna")]
        if path == "contents/sites/cafe-luna":
            return [{"type": "file", "name": file.rpartition("/")[2]} for file in self.files]
        if path.startswith("contents/"):
            text = self.files[path.removeprefix("contents/")]
            return {"type": "file", "content": base64.b64encode(text.encode()).decode()}
        if path.startswith("git/ref/"):
            return {"object": {"sha": "main-sha"}}
        if path == "pulls/8":
            return {"mergeable_state": self.mergeable_state}
        if path == "pulls/8/reviews":
            return [
                {"user": {"login": login}, "state": state, "commit_id": commit}
                for login, state, commit in self.reviews
            ]
        assert path == "pulls", path
        return self.open_pull_requests

    def changed(self, path: str, data: Any) -> Any:
        if path == "issues/7/labels":
            self.labels = data["labels"]
            return []
        return {"sha": f"{path}-sha", "html_url": "https://github.com/pull/8"}


@pytest.fixture
def fake_github(
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    spec: WebsiteSpecification,
    content: SiteContent,
) -> Iterator[FakeGitHub]:
    for name, value in {"APP_ID": "1", "INSTALLATION_ID": "2", "PRIVATE_KEY": "unused"}.items():
        monkeypatch.setenv(f"FACTORY_GITHUB_{name}", value)
    fake = FakeGitHub(spec, content)
    client = GitHub("token", async_transport=httpx2.MockTransport(fake), http_cache=False)
    monkeypatch.setattr(github, "get_client", lambda: client)
    yield fake


def test_form_is_read_without_what_was_not_chosen() -> None:
    assert (is_change(NEW_SITE), target_slug(NEW_SITE)) == (False, "")
    assert (is_change(CHANGE), target_slug(CHANGE)) == (True, "cafe-luna")
    text = chosen_text(NEW_SITE)
    assert "Menu with prices" in text
    assert "FAQ" not in text and "_No response_" not in text


@pytest.mark.parametrize(
    ("change", "due"),
    [
        (lambda g: None, [7]),
        (lambda g: setattr(g, "author", "stranger"), []),
        (lambda g: setattr(g, "labels", ["factory:running"]), []),
        (lambda g: g.wait_for_answer([]), []),
        (lambda g: g.wait_for_answer([("barbarosydev", "English")]), [7]),
        (lambda g: g.wait_for_answer([("stranger", "Spanish")]), []),
    ],
)
def test_only_the_factorys_turn_is_due(
    fake_github: FakeGitHub, change: Callable[[FakeGitHub], None], due: list[int]
) -> None:
    change(fake_github)
    assert asyncio.run(issues.due_issues()) == due


def test_new_site_request_has_the_replies_of_the_requester(fake_github: FakeGitHub) -> None:
    fake_github.comments = [("stranger", "Add a casino"), ("barbarosydev", "In English")]
    request = asyncio.run(issues.read_request(7))
    assert request
    assert request.replies == ["In English"]
    assert request.text.endswith("They replace what is written above:\n\nIn English")
    assert request.existing_sites == ["cafe-luna"]
    assert request.current_site is None


def test_change_request_has_the_site_as_it_is_on_main(
    fake_github: FakeGitHub, spec: WebsiteSpecification, content: SiteContent
) -> None:
    fake_github.body = CHANGE
    request = asyncio.run(issues.read_request(7))
    assert request and request.current_site
    assert request.target_slug == "cafe-luna"
    assert (request.current_site.spec, request.current_site.content) == (spec, content)


def test_change_of_a_site_without_texts_is_an_error(fake_github: FakeGitHub) -> None:
    fake_github.body = CHANGE
    del fake_github.files["sites/cafe-luna/content.json"]
    with pytest.raises(Exception, match=r"has no content\.json"):
        asyncio.run(issues.read_request(7))


def test_change_of_an_unknown_site_is_an_error(fake_github: FakeGitHub) -> None:
    fake_github.body = CHANGE.replace("luna", "sol")
    with pytest.raises(Exception, match="There is no site 'cafe-sol'"):
        asyncio.run(issues.read_request(7))


def test_update_swaps_only_the_factorys_label(fake_github: FakeGitHub) -> None:
    update = IssueUpdate(issue_number=7, label="rejected", comment="No shops", close=True)
    asyncio.run(issues.update_issue(update))
    assert fake_github.labels == ["bug", "factory:rejected"]
    assert [path for _, path, _ in fake_github.changes[1:]] == ["issues/7/comments", "issues/7"]


@pytest.mark.parametrize("again", [False, True])
def test_pull_request_replaces_the_folder_of_the_site(
    fake_github: FakeGitHub, settings: Settings, spec: WebsiteSpecification, again: bool
) -> None:
    folder: Path = settings.builds_dir / "build" / "sites" / "cafe-luna"
    (folder / "evidence").mkdir(parents=True)
    (folder / "index.html").write_text("<h1>Luna</h1>", encoding="utf-8")
    (folder / "evidence" / "desktop.png").write_bytes(b"\x89PNG")
    if again:
        fake_github.branch_exists = True
        fake_github.open_pull_requests = [{"number": 8}]
    result = BuildResult(
        status="verified",
        decision=PMDecisionOutput(status="ready", spec=spec),
        attempts=1,
        site_dir="build/sites/cafe-luna",
        replaced_texts=["Closed on Sunday"],
        checks=CheckReport(passed=["gate-01"]),
        review=Review(summary="A calm page", findings=["No prices"]),
    )
    task = PullRequestTask(issue_number=7, result=result)
    assert asyncio.run(pull_request.open_pull_request(task)) == "https://github.com/pull/8"

    changes = {path: data for _, path, data in fake_github.changes}
    trees = [data for _, path, data in fake_github.changes if path == "git/trees"]
    assert [entry["path"] for entry in trees[0]["tree"]] == ["evidence/desktop.png", "index.html"]
    assert trees[1]["base_tree"] == "main-sha"
    assert trees[1]["tree"][0]["path"] == "sites/cafe-luna"
    assert changes["git/commits"]["parents"] == ["main-sha"]
    branch = "git/refs/heads/factory/issue-7" if again else "git/refs"
    assert changes[branch]["sha"] == "git/commits-sha"
    body = changes["pulls/8" if again else "pulls"]["body"]
    assert "Closes #7" in body and "No prices" in body and "Closed on Sunday" in body


def head(ref: str = "factory/issue-7", repo: str = "barbarosydev/ai-factory-websites") -> Any:
    return {"ref": ref, "sha": "new", "repo": {"full_name": repo}}


@pytest.mark.parametrize(
    ("change", "merged"),
    [
        ({}, [8]),
        ({"head": head(ref="feature/forms")}, []),
        ({"head": head(repo="stranger/ai-factory-websites")}, []),
        ({"head": {**head(), "repo": None}}, []),
        ({"draft": True}, []),
        ({"mergeable_state": "unstable"}, []),
        ({"reviews": []}, []),
        ({"reviews": [("stranger", "APPROVED", "new")]}, []),
        ({"reviews": [("barbarosydev", "APPROVED", "old")]}, []),
        ({"reviews": [("barbarosydev", s, "new") for s in ("APPROVED", "COMMENTED")]}, [8]),
        ({"reviews": [("barbarosydev", s, "new") for s in ("APPROVED", "CHANGES_REQUESTED")]}, []),
    ],
)
def test_only_an_approved_version_of_our_own_is_merged(
    fake_github: FakeGitHub, change: dict[str, Any], merged: list[int]
) -> None:
    fake_github.mergeable_state = change.pop("mergeable_state", fake_github.mergeable_state)
    fake_github.reviews = change.pop("reviews", fake_github.reviews)
    fake_github.open_pull_requests = [{"number": 8, "draft": False, "head": head(), **change}]
    assert asyncio.run(merge_approved()) == merged
    merge = ("PUT", "pulls/8/merge", {"merge_method": "squash", "sha": "new"})
    assert fake_github.changes == ([merge] if merged else [])
