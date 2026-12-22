"""How every agent reaches its model: a LiteLLM route by name, durable inside a workflow."""

from datetime import timedelta
from typing import Any

from openai import AsyncOpenAI
from pydantic_ai.capabilities import AbstractCapability, ResolveModelId
from pydantic_ai.durable_exec.temporal import TemporalDurability
from pydantic_ai.models import Model, ModelResolutionContext
from pydantic_ai.models.openai import OpenAIChatModel, OpenAIChatModelSettings
from pydantic_ai.providers.litellm import LiteLLMProvider
from temporalio.common import RetryPolicy
from temporalio.workflow import ActivityConfig

from factory.settings import get_settings

# A local model can take minutes to write a whole page.
MODEL_REQUEST = ActivityConfig(
    start_to_close_timeout=timedelta(minutes=10),
    retry_policy=RetryPolicy(maximum_attempts=3),
)


def route_model(route: str) -> Model:
    """Return the model behind a LiteLLM route, opened with the key of that route."""
    settings = get_settings()
    client = AsyncOpenAI(
        base_url=settings.litellm_url,
        api_key=settings.route_key(route),
        # Only Temporal retries. Retries in every layer would multiply.
        max_retries=0,
        default_headers={"x-litellm-num-retries": "0"},
    )
    return OpenAIChatModel(route, provider=LiteLLMProvider(openai_client=client))


def direct_answer(*, temperature: float, max_tokens: int) -> OpenAIChatModelSettings:
    """Settings for an answer that must fit a schema: without a thinking phase first.

    Ollama enforces the schema while it generates. Tool calls and thinking made gemma4 lose
    parts of nested answers.
    """
    return OpenAIChatModelSettings(
        temperature=temperature, max_tokens=max_tokens, openai_reasoning_effort="none"
    )


def litellm_route(_: ModelResolutionContext[Any], route: str) -> Model:
    """Resolve a route on the worker. Temporal stores only its name, never the key."""
    return route_model(route)


def durable_route() -> list[AbstractCapability[Any]]:
    """The capabilities of an agent whose model requests run as Temporal activities."""
    return [ResolveModelId(litellm_route), TemporalDurability(activity_config=MODEL_REQUEST)]
