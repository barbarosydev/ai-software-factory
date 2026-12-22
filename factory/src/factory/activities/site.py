"""The two activities on a site version: write and check it, then review it."""

from pathlib import Path

from temporalio import activity

from factory.activities.checks import run_browser_checks
from factory.agents.reviewer.agent import reviewer_agent, reviewer_task
from factory.contracts import CheckReport, Review, ReviewTask, SiteDraft
from factory.settings import get_settings
from factory.sites.sandbox import SiteSandbox, site_dir_for_worktree
from factory.sites.structure import outline_page


def _site_dir(draft: SiteDraft) -> Path:
    worktree = get_settings().builds_dir / draft.build_id
    return site_dir_for_worktree(str(worktree), draft.spec.site_slug)


@activity.defn
async def check_site(draft: SiteDraft) -> CheckReport:
    """Write the files to the folder of the build and run the browser checks on them."""
    settings = get_settings()
    site_dir = _site_dir(draft)
    sandbox = SiteSandbox(site_dir)
    for name, text in draft.files.items():
        sandbox.write_file(name, text)
    sandbox.write_file("spec.json", draft.spec.model_dump_json(indent=2) + "\n")

    worktree = site_dir.parents[1]
    return await run_browser_checks(settings.websites_repo, worktree, draft.spec.site_slug)


@activity.defn
async def review_site(task: ReviewTask) -> Review:
    """Show the page and its screenshots to the reviewer agent."""
    draft = task.draft
    evidence = _site_dir(draft) / "evidence"
    prompt = reviewer_task(
        task.issue,
        draft.spec,
        outline_page(draft.files["index.html"]),
        (evidence / "desktop.png").read_bytes(),
        (evidence / "mobile.png").read_bytes(),
    )
    return (await reviewer_agent.run(prompt)).output
