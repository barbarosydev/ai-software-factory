"""Where the services are and the keys to reach them, read from the environment."""

from functools import cache
from pathlib import Path

from pydantic import DirectoryPath, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Every field is one `FACTORY_` variable. `scripts/factory.sh` sets the keys from the cluster."""

    model_config = SettingsConfigDict(env_prefix="FACTORY_", frozen=True)

    pm_agent_key: SecretStr
    dev_agent_key: SecretStr
    review_agent_key: SecretStr
    websites_repo: DirectoryPath
    builds_dir: Path
    litellm_url: str = "http://litellm.localhost:8080/v1"
    temporal_address: str = "127.0.0.1:7233"
    temporal_namespace: str = "default"
    phoenix_url: str = "http://phoenix.localhost:8080"

    def route_key(self, route: str) -> str:
        """Return the LiteLLM key of a model route. Each key opens only its own route."""
        keys = {
            "pm-agent": self.pm_agent_key,
            "dev-agent": self.dev_agent_key,
            "review-agent": self.review_agent_key,
        }
        return keys[route].get_secret_value()


@cache
def get_settings() -> Settings:
    return Settings()
