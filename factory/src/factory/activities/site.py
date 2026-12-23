"""The activity on a version of a site: write its files and check them in the browser."""

from temporalio import activity

from factory.activities.checks import run_browser_checks
from factory.contracts import CheckReport, SiteDraft
from factory.settings import get_settings
from factory.sites.page import render_site
from factory.sites.sandbox import SiteSandbox, site_dir_for_worktree


@activity.defn
async def check_site(draft: SiteDraft) -> CheckReport:
    """Write the files to the folder of the build and run the browser checks on them."""
    settings = get_settings()
    worktree = settings.builds_dir / draft.build_id
    sandbox = SiteSandbox(site_dir_for_worktree(str(worktree), draft.spec.site_slug))
    for name, text in render_site(draft.spec, draft.content).items():
        sandbox.write_file(name, text)
    # A later change starts from these two.
    sandbox.write_file("spec.json", draft.spec.model_dump_json(indent=2) + "\n")
    sandbox.write_file("content.json", draft.content.model_dump_json(indent=2) + "\n")

    return await run_browser_checks(settings.websites_repo, worktree, draft.spec.site_slug)
