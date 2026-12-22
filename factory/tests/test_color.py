"""Tests for the WCAG contrast maths."""

import pytest

from factory.sites.color import contrast_ratio, ensure_accessible_primary


def test_wcag_contrast_math_and_auto_adjustment() -> None:
    assert contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0, rel=1e-2)
    assert contrast_ratio("#FFFFFF", "#FFFFFF") == pytest.approx(1.0, rel=1e-2)
    # Sage #8A9A5B on off-white #FAF9F6 is below 4.5:1 -> must darken deterministically
    assert contrast_ratio("#8A9A5B", "#FAF9F6") < 4.5
    adjusted = ensure_accessible_primary("#8A9A5B", "#FAF9F6", min_ratio=4.5)
    assert contrast_ratio(adjusted, "#FAF9F6") >= 4.5
    # Already-accessible dark espresso on cream stays unchanged
    assert ensure_accessible_primary("#2C1A12", "#FAF6F0", min_ratio=4.5) == "#2C1A12"
