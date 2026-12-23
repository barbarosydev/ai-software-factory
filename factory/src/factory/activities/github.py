"""The connection to GitHub, signed in as the factory's GitHub App."""

from functools import cache
from typing import Any

from githubkit import AppInstallationAuthStrategy, GitHub

from factory.settings import get_github_settings


@cache
def get_client() -> GitHub[AppInstallationAuthStrategy]:
    settings = get_github_settings()
    auth = AppInstallationAuthStrategy(
        settings.app_id, settings.private_key.get_secret_value(), settings.installation_id
    )
    return GitHub(auth, http_cache=False)  # a cached list would show issues that are done


async def call(method: str, path: str, json: Any = None, **params: str | int) -> Any:
    """Send one request about the repo with the websites and return the answer.

    The paths are those of https://docs.github.com/rest, after `/repos/{owner}/{repo}/`.
    """
    url = f"/repos/{get_github_settings().repo}/{path}"
    return (await get_client().arequest(method, url, json=json, params=params)).json()
