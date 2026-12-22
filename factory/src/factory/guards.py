"""Guards at the trust boundaries: text from GitHub, and the environment of child processes."""

import os
import re


def wrap_untrusted_input(label: str, payload: str) -> str:
    """Wrap untrusted GitHub issue/comment data in explicit boundary tags."""
    safe_label = re.sub(r"[^a-zA-Z0-9_-]", "_", label)
    escaped_payload = payload.replace("<", "&lt;").replace(">", "&gt;")
    return (
        f"<untrusted_github_input source={safe_label!r}>\n"
        f"{escaped_payload}\n"
        "</untrusted_github_input>"
    )


def clean_exec_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    """Strip secret environment variables before spawning child verification processes."""
    candidate = dict(os.environ)
    if extra:
        candidate.update(extra)

    cleaned: dict[str, str] = {}
    for key, val in candidate.items():
        upper = key.upper()
        if (
            upper.startswith(
                (
                    "LITELLM_",
                    "GITHUB_APP_",
                    "GITHUB_INSTALLATION_",
                    "AI_FACTORY_GIT_",
                    "OTEL_",
                    "PHOENIX_",
                )
            )
            or upper.endswith(("_KEY", "_SECRET", "_TOKEN", "_PASSWORD", "_PEM"))
            or "PRIVATE_KEY" in upper
        ):
            continue
        cleaned[key] = val
    return cleaned
