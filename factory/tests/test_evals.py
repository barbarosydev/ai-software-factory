"""Tests that the cases of the evals fit the contracts, without a model."""

from pydantic_evals.evaluators import EvaluationReason, Evaluator, EvaluatorContext

from evals.builds import BuildCase, Expected, NothingElseChanged, Outcome, RightFacts, load_builds
from evals.reviews import load_reviews
from evals.sites import load_site
from factory.contracts import CustomerRequest
from factory.sites.content import check_content, unknown_prices
from factory.sites.edit import apply_edit


def judge(evaluator: Evaluator[BuildCase, Outcome, Expected], outcome: Outcome) -> bool:
    expected = Expected(shows=["9\\.50"], hides=["old"], replaces=["8.90 €"])
    context = EvaluatorContext(
        name="case",
        inputs=BuildCase(request="Toast"),
        metadata=expected,
        expected_output=None,
        output=outcome,
        duration=0,
        _span_tree=None,  # type: ignore[arg-type]
        attributes={},
        metrics={},
    )
    result = evaluator.evaluate(context)
    assert isinstance(result, EvaluationReason)
    return bool(result.value)


def test_page_is_judged_by_its_facts_and_by_what_was_lost() -> None:
    right = Outcome(status="verified", texts=["Toast 9.50 €"], replaced_texts=["8.90 €"])
    wrong = Outcome(status="verified", texts=["old toast"], replaced_texts=["Closed on Monday"])
    for evaluator in (RightFacts(), NothingElseChanged()):
        assert judge(evaluator, right)
        assert not judge(evaluator, wrong)


def test_every_change_names_texts_of_its_site() -> None:
    for case in load_builds().cases:
        if case.inputs.site and case.metadata:
            assert set(case.metadata.replaces) <= set(load_site(case.inputs.site).content.texts())


def test_every_planted_mistake_fits_its_site() -> None:
    for case in load_reviews().cases:
        site = load_site(case.inputs.site)
        content = apply_edit(site.content, case.inputs.edit, site.spec)
        assert (content != site.content) == (case.metadata is not None)
        assert not check_content(site.content, site.spec, "\n".join(site.content.texts()))
        request = CustomerRequest(title="", body=case.inputs.request)
        planted = ["4.90 €"] if case.name == "wrong-price" else []
        planted += ["480 €"] if case.name == "invented-offer" else []
        assert unknown_prices(content, request.known_facts) == planted
