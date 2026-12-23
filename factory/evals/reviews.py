"""The reviewer agent: does it find a planted mistake, and stay quiet about a page without one?"""

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, Field
from pydantic_evals import Dataset
from pydantic_evals.evaluators import EvaluationReason, Evaluator, EvaluatorContext

from evals.sites import load_site
from factory.agents.reviewer.agent import review, reviewer_agent
from factory.contracts import ContentEdit, CustomerRequest, Review, ReviewTask, SiteDraft
from factory.sites.edit import apply_edit


class ReviewCase(BaseModel, extra="forbid"):
    site: str
    request: str
    edit: ContentEdit = Field(
        default=ContentEdit(replace=[], add=[]),
        description="Plants a mistake, or makes the change that was asked for",
    )
    is_change: bool = Field(default=False, description="The request changes the site as it is")

    def customer_request(self) -> CustomerRequest:
        return CustomerRequest(
            title="Change the website" if self.is_change else "New website",
            body=self.request,
            current_site=load_site(self.site) if self.is_change else None,
        )


class Mistake(BaseModel, extra="forbid"):
    pattern: str = Field(description="What a finding about the mistake says")


type Context = EvaluatorContext[ReviewCase, Review, Mistake]


@dataclass
class RightFindings(Evaluator[ReviewCase, Review, Mistake]):
    """A page with a mistake needs a finding about it, and a page without one needs none."""

    def evaluate(self, ctx: Context) -> EvaluationReason:
        findings = ctx.output.findings
        if ctx.metadata is None:
            return EvaluationReason(not findings, "; ".join(findings) or None)
        found = re.search(ctx.metadata.pattern, "\n".join(findings), re.IGNORECASE)
        return EvaluationReason(bool(found), "; ".join(findings) or "no findings")


def load_reviews() -> Dataset[ReviewCase, Review, Mistake]:
    dataset = Dataset[ReviewCase, Review, Mistake].from_file(Path(__file__).with_suffix(".yaml"))
    dataset.add_evaluator(RightFindings())
    return dataset


def review_task(route: str) -> Callable[[ReviewCase], Awaitable[Review]]:
    async def compare(case: ReviewCase) -> Review:
        site = load_site(case.site)
        draft = SiteDraft(
            build_id="eval",
            spec=site.spec,
            content=apply_edit(site.content, case.edit, site.spec),
        )
        with reviewer_agent.override(model=route):
            return await review(ReviewTask(request=case.customer_request(), draft=draft))

    return compare
