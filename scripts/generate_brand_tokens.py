#!/usr/bin/env python3
"""Deterministic generator from brand/tokens/brand.json to CSS and Python adapters.

Usage:
    python scripts/generate_brand_tokens.py          # Write generated files
    python scripts/generate_brand_tokens.py --check  # Exit non-zero if any file drifted
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKENS_PATH = ROOT / "brand" / "tokens" / "brand.json"

CSS_TARGETS = (
    ROOT / "brand" / "tokens" / "brand.css",
    ROOT / "src" / "adapters" / "templates" / "vendor" / "brand.css",
    ROOT / "docs" / "stylesheets" / "brand.css",
)
MATERIAL_CSS_TARGET = ROOT / "docs" / "stylesheets" / "material-arctic.css"
CLI_THEME_TARGET = ROOT / "src" / "cli" / "theme.py"
ADAPTER_TOKENS_TARGET = ROOT / "src" / "adapters" / "brand_tokens.py"


def load_tokens() -> dict:
    return json.loads(TOKENS_PATH.read_text(encoding="utf-8"))


def render_brand_css(tokens: dict) -> str:
    lines = ["/* GENERATED FROM brand/tokens/brand.json — DO NOT EDIT MANUALLY. */", ":root {"]
    for k, v in tokens["primitive"].items():
        lines.append(f"  --brand-{k}: {v};")
    for k, v in tokens["space"].items():
        lines.append(f"  --space-{k}: {v};")
    for k, v in tokens["radius"].items():
        lines.append(f"  --radius-{k}: {v};")
    for k, v in tokens["font"].items():
        lines.append(f"  --font-{k}: {v};")
    for k, v in tokens["motion"].items():
        lines.append(f"  --motion-{k}: {v};")
    lines.append("}")

    lines.append(':root, [data-theme="dark"] {')
    lines.append("  color-scheme: dark;")
    for k, v in tokens["theme"]["dark"].items():
        lines.append(f"  --ui-{k}: {v};")
    lines.append("}")

    lines.append('[data-theme="light"] {')
    lines.append("  color-scheme: light;")
    for k, v in tokens["theme"]["light"].items():
        lines.append(f"  --ui-{k}: {v};")
    lines.append("}")

    lines.append(
        "@media (prefers-reduced-motion: reduce) { "
        ":root { --motion-fast: 0ms; --motion-normal: 0ms; --motion-reveal: 0ms; } "
        "}"
    )
    return "\n".join(lines) + "\n"


def render_material_css(tokens: dict) -> str:
    dark = tokens["theme"]["dark"]
    light = tokens["theme"]["light"]
    return f"""/* GENERATED FROM brand/tokens/brand.json — DO NOT EDIT MANUALLY. */
[data-md-color-scheme="slate"] {{
  --md-default-bg-color: {dark["bg"]};
  --md-default-fg-color: {dark["text"]};
  --md-default-fg-color--light: {dark["text-muted"]};
  --md-default-fg-color--lighter: {dark["text-muted"]};
  --md-primary-fg-color: {dark["bg"]};
  --md-primary-bg-color: {dark["text"]};
  --md-accent-fg-color: {dark["accent"]};
  --md-typeset-a-color: {dark["link"]};
  --md-code-bg-color: {dark["surface"]};
  --md-code-fg-color: {dark["text"]};
  --md-footer-bg-color: {dark["bg"]};
  --md-footer-bg-color--dark: {dark["bg"]};
}}

[data-md-color-scheme="default"] {{
  --md-default-bg-color: {light["surface"]};
  --md-default-fg-color: {light["text"]};
  --md-default-fg-color--light: {light["text-muted"]};
  --md-default-fg-color--lighter: {light["text-muted"]};
  --md-primary-fg-color: {dark["bg"]};
  --md-primary-bg-color: {light["bg"]};
  --md-accent-fg-color: {light["accent"]};
  --md-typeset-a-color: {light["link"]};
  --md-code-bg-color: {light["bg"]};
  --md-code-fg-color: {light["text"]};
  --md-footer-bg-color: {dark["bg"]};
  --md-footer-bg-color--dark: {dark["bg"]};
}}
"""


def render_cli_theme(tokens: dict) -> str:
    dark = tokens["theme"]["dark"]
    light = tokens["theme"]["light"]
    return f'''"""GENERATED FROM brand/tokens/brand.json — DO NOT EDIT MANUALLY.

Rich Theme adapter for the UNSEEN / ARCTIC identity.
"""

from __future__ import annotations

import os
from rich.theme import Theme

DARK_PALETTE = {json.dumps(dark, indent=4)}

LIGHT_PALETTE = {json.dumps(light, indent=4)}

DARK_STYLES: dict[str, str] = {{
    "brand": "bold {dark["accent"]}",
    "brand.ink": "{dark["text"]}",
    "brand.muted": "{dark["text-muted"]}",
    "brand.border": "{dark["border"]}",
    "brand.link": "underline {dark["link"]}",
    "status.running": "bold {dark["accent"]}",
    "status.success": "bold {dark["success"]}",
    "status.warning": "bold {dark["warning"]}",
    "status.error": "bold {dark["danger"]}",
    "status.neutral": "{dark["neutral"]}",
    "evidence.anchored": "bold {dark["success"]}",
    "evidence.corroborated": "bold {dark["success"]}",
    "evidence.observed": "{dark["accent"]}",
    "evidence.candidate": "{dark["warning"]}",
    "evidence.unconfirmed": "{dark["warning"]}",
    "evidence.absent": "{dark["neutral"]}",
    "evidence.contradictory": "bold {dark["danger"]}",
    "evidence.error": "bold {dark["danger"]}",
    "evidence.unknown": "{dark["neutral"]}",
}}

LIGHT_STYLES: dict[str, str] = {{
    "brand": "bold {light["accent"]}",
    "brand.ink": "{light["text"]}",
    "brand.muted": "{light["text-muted"]}",
    "brand.border": "{light["border"]}",
    "brand.link": "underline {light["link"]}",
    "status.running": "bold {light["accent"]}",
    "status.success": "bold {light["success"]}",
    "status.warning": "bold {light["warning"]}",
    "status.error": "bold {light["danger"]}",
    "status.neutral": "{light["neutral"]}",
    "evidence.anchored": "bold {light["success"]}",
    "evidence.corroborated": "bold {light["success"]}",
    "evidence.observed": "{light["accent"]}",
    "evidence.candidate": "{light["warning"]}",
    "evidence.unconfirmed": "{light["warning"]}",
    "evidence.absent": "{light["neutral"]}",
    "evidence.contradictory": "bold {light["danger"]}",
    "evidence.error": "bold {light["danger"]}",
    "evidence.unknown": "{light["neutral"]}",
}}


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
'''


def render_adapter_tokens(tokens: dict) -> str:
    return f'''"""GENERATED FROM brand/tokens/brand.json — DO NOT EDIT MANUALLY.

Canonical UNSEEN / ARCTIC design tokens for Python adapters (graphs, PDF, web).
"""

from __future__ import annotations

TOKEN_VERSION = {json.dumps(tokens["version"])}
PRIMITIVE: dict[str, str] = {json.dumps(tokens["primitive"], indent=4)}
DARK: dict[str, str] = {json.dumps(tokens["theme"]["dark"], indent=4)}
LIGHT: dict[str, str] = {json.dumps(tokens["theme"]["light"], indent=4)}
SPACE: dict[str, str] = {json.dumps(tokens["space"], indent=4)}
RADIUS: dict[str, str] = {json.dumps(tokens["radius"], indent=4)}
FONT: dict[str, str] = {json.dumps(tokens["font"], indent=4)}
MOTION: dict[str, str] = {json.dumps(tokens["motion"], indent=4)}
'''


def desired_outputs() -> dict[Path, str]:
    tokens = load_tokens()
    brand_css = render_brand_css(tokens)
    outputs = {path: brand_css for path in CSS_TARGETS}
    outputs[MATERIAL_CSS_TARGET] = render_material_css(tokens)
    outputs[CLI_THEME_TARGET] = render_cli_theme(tokens)
    outputs[ADAPTER_TOKENS_TARGET] = render_adapter_tokens(tokens)
    return outputs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate or verify UNSEEN / ARCTIC brand artifacts.")
    parser.add_argument("--check", action="store_true", help="Fail if any generated file differs from brand.json.")
    args = parser.parse_args(argv)

    outputs = desired_outputs()
    drifted: list[Path] = []
    for path, content in outputs.items():
        if args.check:
            current = path.read_text(encoding="utf-8") if path.exists() else None
            if current != content:
                drifted.append(path)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")

    if drifted:
        for p in drifted:
            print(f"DRIFT: {p.relative_to(ROOT)}", file=sys.stderr)
        return 1
    if not args.check:
        print(f"Generated {len(outputs)} files from {TOKENS_PATH.relative_to(ROOT)}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
