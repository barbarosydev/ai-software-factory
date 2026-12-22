"""Tests for reading Playwright's JSON report. The browser itself runs in real builds only."""

import json

import pytest

from factory.activities.checks import parse_report


def test_report_with_a_failed_check() -> None:
    raw = "starting server\n" + json.dumps(
        {
            "errors": [],
            "suites": [
                {
                    "specs": [{"title": "gate-01", "ok": True, "tests": []}],
                    "suites": [
                        {
                            "specs": [
                                {
                                    "title": "gate-07",
                                    "ok": False,
                                    "tests": [
                                        {
                                            "results": [
                                                {"errors": [{"message": "\x1b[31mwide\x1b[0m"}]}
                                            ]
                                        }
                                    ],
                                }
                            ]
                        }
                    ],
                }
            ],
        }
    )
    report = parse_report(raw)
    assert report.passed == ["gate-01"]
    assert report.findings == ["gate-07: wide"]


def test_error_outside_a_check_is_a_finding() -> None:
    report = parse_report(json.dumps({"errors": [{"message": "spec.json is broken"}]}))
    assert report.findings == ["spec.json is broken"]


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "npm error",
        '{"suites": []}',
        '{"errors": [{"message": "browserType.launch: Executable doesn\'t exist"}]}',
    ],
)
def test_no_result_is_never_a_pass(raw: str) -> None:
    with pytest.raises(ValueError, match="Playwright"):
        parse_report(raw)
