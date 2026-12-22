"""Delivers a finished site as a pull request.

The commit is made through GitHub's API. That needs no checkout, no git and no push credentials,
and always starts from the newest version of the main branch.
"""

import base64
from pathlib import Path

from githubkit.exception import RequestFailed
from jinja2 import Environment, PackageLoader, StrictUndefined
from temporalio import activity

from factory.activities.github import call
from factory.contracts import PullRequestTask
from factory.settings import get_github_settings, get_settings

_templates = Environment(
    loader=PackageLoader("factory", "activities"),
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
    autoescape=False,  # the output is Markdown
)


@activity.defn
async def open_pull_request(task: PullRequestTask) -> str:
    """Put the site of a build on a branch, open its pull request and return the address."""
    spec = task.result.decision.spec
    assert spec, "a verified build always has a specification"
    folder = f"sites/{spec.site_slug}"
    verb = "update" if spec.operation == "modify" else "create"
    title = f"feat({spec.site_slug}): {verb} website for #{task.issue_number}"
    commit = await _commit_site(get_settings().builds_dir / task.result.site_dir, folder, title)
    branch = f"factory/issue-{task.issue_number}"
    await _point_branch(branch, commit)

    repo = get_github_settings().repo
    body = _templates.get_template("pull_request.md.j2").render(
        issue_number=task.issue_number,
        result=task.result,
        spec=spec,
        folder_url=f"https://github.com/{repo}/blob/{commit}/{folder}",
    )
    text = {"title": title, "body": body}
    owner = repo.split("/")[0]
    existing = await call("GET", "pulls", head=f"{owner}:{branch}", state="open")
    if existing:  # from an earlier build of the same issue
        pull_request = await call("PATCH", f"pulls/{existing[0]['number']}", text)
    else:
        pull_request = await call("POST", "pulls", {**text, "head": branch, "base": "main"})
    return str(pull_request["html_url"])


async def _commit_site(source: Path, folder: str, message: str) -> str:
    """Commit a site on top of main, in place of the folder that is there. Return the hash."""
    files = []
    for path in sorted(file for file in source.rglob("*") if file.is_file()):
        content = base64.b64encode(path.read_bytes()).decode()
        blob = await call("POST", "git/blobs", {"content": content, "encoding": "base64"})
        name = path.relative_to(source).as_posix()
        files.append({"path": name, "mode": "100644", "type": "blob", "sha": blob["sha"]})
    site = await call("POST", "git/trees", {"tree": files})

    main = (await call("GET", "git/ref/heads/main"))["object"]["sha"]
    entry = {"path": folder, "mode": "040000", "type": "tree", "sha": site["sha"]}
    tree = await call("POST", "git/trees", {"base_tree": main, "tree": [entry]})
    commit = {"message": message, "tree": tree["sha"], "parents": [main]}
    return str((await call("POST", "git/commits", commit))["sha"])


async def _point_branch(branch: str, commit: str) -> None:
    """Create the branch, or move the one of an earlier build."""
    try:
        await call("GET", f"git/ref/heads/{branch}")
    except RequestFailed as error:
        if error.response.status_code != 404:
            raise
        await call("POST", "git/refs", {"ref": f"refs/heads/{branch}", "sha": commit})
    else:
        await call("PATCH", f"git/refs/heads/{branch}", {"sha": commit, "force": True})
