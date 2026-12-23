"""Run the evals and print a report: `task eval -- builds` or `task eval -- reviews`."""

import argparse
import asyncio
import logging
from typing import Any
from uuid import uuid4

from pydantic_evals.reporting import EvaluationReport

from evals.builds import build_task, load_builds
from evals.reviews import load_reviews, review_task
from factory.cli import running_worker
from factory.settings import get_settings


async def run_builds(only: str, repeat: int) -> EvaluationReport[Any, Any, Any]:
    settings = get_settings()
    dataset = load_builds()
    dataset.cases = [case for case in dataset.cases if only in str(case.name)]
    queue = f"eval-{uuid4().hex[:8]}"
    async with running_worker(settings, queue) as client:
        task = build_task(client, settings, queue)
        return await dataset.evaluate(
            task, name="builds", max_concurrency=1, progress=False, repeat=repeat
        )


async def run_reviews(only: str, repeat: int, route: str) -> EvaluationReport[Any, Any, Any]:
    dataset = load_reviews()
    dataset.cases = [case for case in dataset.cases if only in str(case.name)]
    return await dataset.evaluate(
        review_task(route),
        name=f"reviews with {route}",
        max_concurrency=1,
        progress=False,
        repeat=repeat,
    )


def main() -> int:
    parser = argparse.ArgumentParser(prog="evals", description=__doc__)
    parser.add_argument("dataset", choices=["builds", "reviews"])
    parser.add_argument("--only", default="", help="run the cases with this text in their name")
    parser.add_argument("--repeat", type=int, default=1, help="how often each case runs")
    parser.add_argument("--route", default="review-agent", help="model route for the reviews")
    args = parser.parse_args()

    logging.getLogger("temporalio").setLevel(logging.ERROR)
    if args.dataset == "builds":
        report = asyncio.run(run_builds(args.only, args.repeat))
    else:
        report = asyncio.run(run_reviews(args.only, args.repeat, args.route))
    report.print(width=160, include_reasons=True)
    averages = report.averages()
    passed = averages.assertions if averages else None
    return 0 if passed == 1 and not report.failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
