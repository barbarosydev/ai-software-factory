"""Tests that every theme becomes readable."""

import pytest

from factory.contracts import ThemeSpec
from factory.sites.color import contrast_ratio, readable_palette


def test_contrast_ratio() -> None:
    assert contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21)
    assert contrast_ratio("#FFFFFF", "#FFFFFF") == pytest.approx(1)


@pytest.mark.parametrize(
    ("primary", "background", "accent"),
    [
        ("#2C1A12", "#FAF6F0", "#D97706"),
        ("#D4AF37", "#F5F5F5", "#D4AF37"),
        ("#222222", "#111111", "#333333"),
        ("#777777", "#808080", "#7A7A7A"),
        ("#FFFFFF", "#6B8E23", "#FFFF00"),
    ],
)
def test_text_is_readable_in_every_theme(primary: str, background: str, accent: str) -> None:
    palette = readable_palette(
        ThemeSpec(primary_color=primary, background_color=background, accent_color=accent)
    )
    for color in (palette.text, palette.accent):
        assert contrast_ratio(color, palette.surface) >= 4.5
        assert contrast_ratio(color, palette.background) >= 4.5
    assert contrast_ratio(palette.on_accent, palette.accent) >= 4.5


def test_readable_colors_stay_as_they_are() -> None:
    theme = ThemeSpec(primary_color="#2C1A12", background_color="#FAF6F0", accent_color="#8A3B12")
    palette = readable_palette(theme)
    assert (palette.text, palette.accent) == ("#2C1A12", "#8A3B12")
