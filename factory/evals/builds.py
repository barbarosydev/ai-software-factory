"""Whole builds: is every fact of the request on the page, and nothing else changed?"""

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field
from pydantic_evals import Dataset
from pydantic_evals.evaluators import EvaluationReason, Evaluator, EvaluatorContext
from temporalio.client import Client

from evals.sites import load_site, site_names
from factory.cli import run_build
from factory.contracts import CustomerRequest, SiteContent
from factory.settings import Settings

Status = Literal["verified", "failed", "needs_clarification", "rejected"]


class BuildCase(BaseModel, extra="forbid"):
    request: str
    replies: list[str] = Field(default_factory=list)
    site: str = Field(default="", description="The site to change, or empty for a new one")


class Expected(BaseModel, extra="forbid"):
    status: Status = "verified"
    shows: list[str] = Field(default_factory=list, description="Patterns that are on the page")
    hides: list[str] = Field(default_factory=list, description="Patterns that are not")
    replaces: list[str] = Field(default_factory=list, description="Texts that may change")


class Outcome(BaseModel):
    status: Status
    texts: list[str] = Field(default_factory=list)
    replaced_texts: list[str] = Field(default_factory=list)


type Context = EvaluatorContext[BuildCase, Outcome, Expected]


def _expected(ctx: Context) -> Expected:
    return ctx.metadata or Expected()


@dataclass
class RightStatus(Evaluator[BuildCase, Outcome, Expected]):
    def evaluate(self, ctx: Context) -> EvaluationReason:
        return EvaluationReason(ctx.output.status == _expected(ctx).status, ctx.output.status)


@dataclass
class RightFacts(Evaluator[BuildCase, Outcome, Expected]):
    def evaluate(self, ctx: Context) -> EvaluationReason:
        page = "\n".join(ctx.output.texts)

        def found(pattern: str) -> bool:
            return bool(re.search(pattern, page, re.IGNORECASE))

        wrong = [f"missing: {p}" for p in _expected(ctx).shows if not found(p)]
        wrong += [f"still there: {p}" for p in _expected(ctx).hides if found(p)]
        return EvaluationReason(not wrong, "; ".join(wrong) or None)


@dataclass
class NothingElseChanged(Evaluator[BuildCase, Outcome, Expected]):
    def evaluate(self, ctx: Context) -> EvaluationReason:
        allowed = _expected(ctx).replaces
        lost = [text for text in ctx.output.replaced_texts if text not in allowed]
        return EvaluationReason(not lost, "; ".join(lost) or None)


def load_builds() -> Dataset[BuildCase, Outcome, Expected]:
    dataset = Dataset[BuildCase, Outcome, Expected].from_file(Path(__file__).with_suffix(".yaml"))
    for evaluator in (RightStatus(), RightFacts(), NothingElseChanged()):
        dataset.add_evaluator(evaluator)
    return dataset


def build_task(
    client: Client, settings: Settings, task_queue: str
) -> Callable[[BuildCase], Awaitable[Outcome]]:
    async def build(case: BuildCase) -> Outcome:
        request = CustomerRequest(
            title="Change the website" if case.site else "New website",
            body=case.request,
            replies=case.replies,
            target_slug=case.site,
            existing_sites=site_names(),
            current_site=load_site(case.site) if case.site else None,
        )
        result = await run_build(client, request, f"eval-{uuid4().hex[:8]}", task_queue)
        if not result.checks:
            return Outcome(status=result.status)
        stored = settings.builds_dir / result.site_dir / "content.json"
        return Outcome(
            status=result.status,
            texts=SiteContent.model_validate_json(stored.read_text("utf-8")).texts(),
            replaced_texts=result.replaced_texts,
        )

    return build
