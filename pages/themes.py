"""Poster themes. A theme is three inks: the paper, the ink, and one loud accent."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Theme:
    key: str
    name: str
    paper: str
    ink: str
    accent: str

    @property
    def on_accent(self):
        return readable_on(self.accent, self.ink, self.paper)


THEMES = {
    theme.key: theme
    for theme in (
        Theme("poster", "Poster", "#F5EAD6", "#21130F", "#F4461F"),
        Theme("flood", "Red flood", "#F4461F", "#21130F", "#FBEFD9"),
        Theme("butter", "Butter", "#FFCF3D", "#2B1507", "#2447C9"),
        Theme("riso", "Blue riso", "#ECEBDD", "#1D2C78", "#FF8FA8"),
        Theme("allotment", "Allotment", "#C7DE9B", "#16301F", "#FF6A3D"),
        Theme("lateshow", "Late show", "#2A1230", "#F8E6CF", "#FFB52E"),
    )
}
DEFAULT_THEME = "poster"
CUSTOM = "custom"
THEME_CHOICES = [(t.key, t.name) for t in THEMES.values()] + [(CUSTOM, "Mix your own")]


def _luminance(hex_color):
    def channel(value):
        value /= 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    r, g, b = (int(hex_color[i : i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast(a, b):
    """WCAG contrast ratio between two #RRGGBB colours."""
    light, dark = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def readable_on(background, *candidates):
    """The most readable text colour on `background`, preferring the theme's own inks."""
    best = max(candidates, key=lambda color: contrast(background, color))
    if contrast(background, best) >= 4.5:
        return best
    return max(("#1A0F0C", "#FFF9EF"), key=lambda color: contrast(background, color))
