"""The sites that the cases start from. They are copies, so a merged change does not move the goal."""

from pathlib import Path

from factory.contracts import CurrentSite, SiteContent, WebsiteSpecification

SITES = Path(__file__).parent / "sites"


def load_site(slug: str) -> CurrentSite:
    folder = SITES / slug
    return CurrentSite(
        spec=WebsiteSpecification.model_validate_json((folder / "spec.json").read_text("utf-8")),
        content=SiteContent.model_validate_json((folder / "content.json").read_text("utf-8")),
    )


def site_names() -> list[str]:
    return sorted(folder.name for folder in SITES.iterdir())
