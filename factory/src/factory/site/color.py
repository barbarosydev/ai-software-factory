"""WCAG 2.1 contrast maths for 6-digit hex colors."""

import re

HEX6_COLOR_RE = re.compile(r"^#([0-9A-Fa-f]{6})$")


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    m = HEX6_COLOR_RE.match(hex_color.strip())
    if not m:
        raise ValueError(f"invalid 6-digit hex color: {hex_color!r}")
    raw = m.group(1)
    return int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16)


def relative_luminance(hex_color: str) -> float:
    """Compute WCAG 2.1 relative luminance for a 6-digit sRGB hex color."""

    def _chan(v: int) -> float:
        s = v / 255.0
        return s / 12.92 if s <= 0.04045 else float(((s + 0.055) / 1.055) ** 2.4)

    r, g, b = _hex_to_rgb(hex_color)
    return 0.2126 * _chan(r) + 0.7152 * _chan(g) + 0.0722 * _chan(b)


def contrast_ratio(hex_a: str, hex_b: str) -> float:
    """Compute WCAG 2.1 contrast ratio (1.0 to 21.0) between two 6-digit hex colors."""
    la = relative_luminance(hex_a)
    lb = relative_luminance(hex_b)
    lighter, darker = (la, lb) if la >= lb else (lb, la)
    return (lighter + 0.05) / (darker + 0.05)


def ensure_accessible_primary(
    primary_color: str,
    background_color: str,
    min_ratio: float = 4.5,
) -> str:
    """Adjust primary_color brightness deterministically if its contrast against background_color < min_ratio."""
    if not HEX6_COLOR_RE.match(primary_color) or not HEX6_COLOR_RE.match(background_color):
        return primary_color
    if contrast_ratio(primary_color, background_color) >= min_ratio:
        return primary_color

    bg_lum = relative_luminance(background_color)
    r, g, b = _hex_to_rgb(primary_color)
    darken = bg_lum >= 0.45
    for step in range(1, 21):
        factor = step / 20.0
        if darken:
            nr = max(0, round(r * (1.0 - factor)))
            ng = max(0, round(g * (1.0 - factor)))
            nb = max(0, round(b * (1.0 - factor)))
        else:
            nr = min(255, round(r + (255 - r) * factor))
            ng = min(255, round(g + (255 - g) * factor))
            nb = min(255, round(b + (255 - b) * factor))
        candidate = f"#{nr:02X}{ng:02X}{nb:02X}"
        if contrast_ratio(candidate, background_color) >= min_ratio:
            return candidate
    return "#1A1A1A" if darken else "#FFFFFF"
