"""Makes the theme of a site readable, with the contrast maths of WCAG 2.1."""

from typing import NamedTuple

from factory.contracts import ThemeSpec

Rgb = tuple[int, int, int]

BLACK: Rgb = (0, 0, 0)
WHITE: Rgb = (255, 255, 255)
MIN_CONTRAST = 4.5
# Black and white have the same contrast to a color of this luminance.
MIDDLE_LUMINANCE = 0.179


class Palette(NamedTuple):
    """The colors of a page. Every text color is readable on both `background` and `surface`."""

    text: str
    background: str
    surface: str
    border: str
    accent: str
    on_accent: str


def readable_palette(theme: ThemeSpec) -> Palette:
    """Derive all colors of a page from its theme, and correct the ones that are hard to read."""
    background = _parse(theme.background_color)
    text = _parse(theme.primary_color)
    surface = _mix(background, _strongest_on(background), 0.05)
    accent = _readable_on(surface, _parse(theme.accent_color))
    return Palette(
        text=_format(_readable_on(surface, text)),
        background=_format(background),
        surface=_format(surface),
        border=_format(_mix(background, text, 0.2)),
        accent=_format(accent),
        on_accent=_format(_strongest_on(accent)),
    )


def contrast_ratio(hex_a: str, hex_b: str) -> float:
    """Compute the contrast between two hex colors, from 1 to 21."""
    return _contrast(_parse(hex_a), _parse(hex_b))


def _parse(color: str) -> Rgb:
    red, green, blue = bytes.fromhex(color.removeprefix("#"))
    return red, green, blue


def _format(color: Rgb) -> str:
    return "#" + bytes(color).hex().upper()


def _mix(color: Rgb, other: Rgb, share: float) -> Rgb:
    """Blend `share` of another color into a color."""
    red, green, blue = (round(a + (b - a) * share) for a, b in zip(color, other, strict=True))
    return red, green, blue


def _luminance(color: Rgb) -> float:
    def linear(channel: int) -> float:
        value = channel / 255
        return value / 12.92 if value <= 0.04045 else float(((value + 0.055) / 1.055) ** 2.4)

    red, green, blue = map(linear, color)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _contrast(a: Rgb, b: Rgb) -> float:
    darker, lighter = sorted((_luminance(a), _luminance(b)))
    return (lighter + 0.05) / (darker + 0.05)


def _strongest_on(background: Rgb) -> Rgb:
    return BLACK if _luminance(background) > MIDDLE_LUMINANCE else WHITE


def _readable_on(background: Rgb, color: Rgb) -> Rgb:
    """Move a color toward black or white until it is readable on a background."""
    strongest = _strongest_on(background)
    steps = (_mix(color, strongest, step / 20) for step in range(20))
    return next((c for c in steps if _contrast(c, background) >= MIN_CONTRAST), strongest)
