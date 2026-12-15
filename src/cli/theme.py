"""GENERATED FROM brand/tokens/brand.json — DO NOT EDIT MANUALLY.

Rich Theme adapter for the UNSEEN / ARCTIC identity.
"""

from __future__ import annotations

import os
from rich.theme import Theme

DARK_PALETTE = {
    "bg": "#101820",
    "surface": "#253745",
    "surface-raised": "#304657",
    "text": "#EFF6FA",
    "text-muted": "#92A7B5",
    "accent": "#A7DDF5",
    "on-accent": "#101820",
    "link": "#A7DDF5",
    "border": "#7390A3",
    "focus": "#A7DDF5",
    "success": "#79D6AA",
    "warning": "#F1C36F",
    "danger": "#FFA4A4",
    "neutral": "#92A7B5"
}

LIGHT_PALETTE = {
    "bg": "#EFF6FA",
    "surface": "#FFFFFF",
    "surface-raised": "#E0EBF1",
    "text": "#101820",
    "text-muted": "#456071",
    "accent": "#245B7A",
    "on-accent": "#FFFFFF",
    "link": "#245B7A",
    "border": "#687F8E",
    "focus": "#245B7A",
    "success": "#166344",
    "warning": "#80530C",
    "danger": "#9C303B",
    "neutral": "#456071"
}

DARK_STYLES: dict[str, str] = {
    "brand": "bold #A7DDF5",
    "brand.ink": "#EFF6FA",
    "brand.muted": "#92A7B5",
    "brand.border": "#7390A3",
    "brand.link": "underline #A7DDF5",
    "status.running": "bold #A7DDF5",
    "status.success": "bold #79D6AA",
    "status.warning": "bold #F1C36F",
    "status.error": "bold #FFA4A4",
    "status.neutral": "#92A7B5",
    "evidence.anchored": "bold #79D6AA",
    "evidence.corroborated": "bold #79D6AA",
    "evidence.observed": "#A7DDF5",
    "evidence.candidate": "#F1C36F",
    "evidence.unconfirmed": "#F1C36F",
    "evidence.absent": "#92A7B5",
    "evidence.contradictory": "bold #FFA4A4",
    "evidence.error": "bold #FFA4A4",
    "evidence.unknown": "#92A7B5",
}

LIGHT_STYLES: dict[str, str] = {
    "brand": "bold #245B7A",
    "brand.ink": "#101820",
    "brand.muted": "#456071",
    "brand.border": "#687F8E",
    "brand.link": "underline #245B7A",
    "status.running": "bold #245B7A",
    "status.success": "bold #166344",
    "status.warning": "bold #80530C",
    "status.error": "bold #9C303B",
    "status.neutral": "#456071",
    "evidence.anchored": "bold #166344",
    "evidence.corroborated": "bold #166344",
    "evidence.observed": "#245B7A",
    "evidence.candidate": "#80530C",
    "evidence.unconfirmed": "#80530C",
    "evidence.absent": "#456071",
    "evidence.contradictory": "bold #9C303B",
    "evidence.error": "bold #9C303B",
    "evidence.unknown": "#456071",
}


def resolve_light_mode(light: bool | None = None) -> bool:
    """Detect explicit light mode request via OSINT_D2_THEME=light."""
    if light is not None:
        return light
    env = os.environ.get("OSINT_D2_THEME", "").strip().lower()
    if env == "light":
        return True
    if env == "dark":
        return False
    return False


def make_theme(light: bool | None = None) -> Theme:
    """Return a Rich Theme derived from brand/tokens/brand.json."""
    return Theme(LIGHT_STYLES if resolve_light_mode(light) else DARK_STYLES)
