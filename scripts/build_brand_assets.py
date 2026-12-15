#!/usr/bin/env python3
"""Generate finalized UNSEEN / ARCTIC brand SVGs and raster assets.

Preserves the canonical Kanizsa geometry:
- Master: r=31, d=110 (63.508530 from centroid), 60-degree inner cutout.
- Micro:  r=36, d=100 (57.735027 from centroid), 60-degree inner cutout.

Replaces provisional substitution wordmarks with Space Grotesk Bold/Semibold
outlined to SVG paths using fontTools with -0.035em base tracking and optical
pair adjustments.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from PIL import Image
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
BRAND_DIR = ROOT / "brand"
ASSETS_DIR = BRAND_DIR / "assets"
TOKENS_PATH = BRAND_DIR / "tokens" / "brand.json"
FONTS_DIR = ROOT / "src" / "adapters" / "templates" / "vendor" / "fonts"
DOCS_ASSETS_DIR = ROOT / "docs" / "assets"
VENDOR_BRAND_DIR = ROOT / "src" / "adapters" / "templates" / "vendor" / "brand"


def _load_primitives() -> dict[str, str]:
    data = json.loads(TOKENS_PATH.read_text(encoding="utf-8"))
    return data["primitive"]


def _master_mark_group(fill: str) -> str:
    return (
        f'<g fill="{fill}">'
        '<g transform="translate(100 115.877132) rotate(0) translate(0 -63.508530)">'
        '<path d="M0 0 L-15.5 26.846788 A31 31 0 1 1 15.5 26.846788 Z"/></g>'
        '<g transform="translate(100 115.877132) rotate(120) translate(0 -63.508530)">'
        '<path d="M0 0 L-15.5 26.846788 A31 31 0 1 1 15.5 26.846788 Z"/></g>'
        '<g transform="translate(100 115.877132) rotate(240) translate(0 -63.508530)">'
        '<path d="M0 0 L-15.5 26.846788 A31 31 0 1 1 15.5 26.846788 Z"/></g>'
        "</g>"
    )


def _micro_mark_group(fill: str) -> str:
    return (
        f'<g fill="{fill}">'
        '<g transform="translate(100 114.433757) rotate(0) translate(0 -57.735027)">'
        '<path d="M0 0 L-18 31.176915 A36 36 0 1 1 18 31.176915 Z"/></g>'
        '<g transform="translate(100 114.433757) rotate(120) translate(0 -57.735027)">'
        '<path d="M0 0 L-18 31.176915 A36 36 0 1 1 18 31.176915 Z"/></g>'
        '<g transform="translate(100 114.433757) rotate(240) translate(0 -57.735027)">'
        '<path d="M0 0 L-18 31.176915 A36 36 0 1 1 18 31.176915 Z"/></g>'
        "</g>"
    )


def _text_to_svg_paths(
    font_path: Path,
    text: str,
    *,
    font_size: float,
    tracking_em: float = 0.0,
    pair_adjust_em: dict[tuple[str, str], float] | None = None,
) -> tuple[str, float]:
    """Outline *text* to SVG path commands in upright top-left coordinates (y down)."""
    font = TTFont(font_path)
    upm = font["head"].unitsPerEm
    cmap = font.getBestCmap()
    glyph_set = font.getGlyphSet()
    hmtx = font["hmtx"]
    scale = font_size / upm

    cursor_x = 0.0
    paths: list[str] = []
    pair_adjust_em = pair_adjust_em or {}

    for idx, ch in enumerate(text):
        gname = cmap[ord(ch)]
        adv, _ = hmtx[gname]
        if ch != " ":
            pen = SVGPathPen(glyph_set)
            glyph_set[gname].draw(pen)
            cmd = pen.getCommands()
            if cmd:
                # Flip font Y-up to SVG Y-down and translate by cursor_x
                paths.append(
                    f'<path transform="translate({cursor_x:.3f} 0) scale({scale:.6f} {-scale:.6f})" d="{cmd}"/>'
                )
        cursor_x += adv * scale
        if idx < len(text) - 1:
            nxt = text[idx + 1]
            adj = pair_adjust_em.get((ch, nxt), 0.0)
            cursor_x += (tracking_em + adj) * font_size

    return "".join(paths), cursor_x


def build_svgs() -> None:
    p = _load_primitives()
    sg_bold = FONTS_DIR / "space-grotesk-latin-700.woff2"
    sg_semi = FONTS_DIR / "space-grotesk-latin-600.woff2"
    sg_med = FONTS_DIR / "space-grotesk-latin-500.woff2"

    # Optical kerning for "OSINT-D2" at -0.035em base tracking
    wordmark_kern = {
        ("O", "S"): 0.005,
        ("S", "I"): 0.005,
        ("I", "N"): 0.005,
        ("N", "T"): -0.015,
        ("T", "-"): -0.030,
        ("-", "D"): -0.015,
        ("D", "2"): -0.005,
    }

    # 1. Master & Micro symbol variants (preserved verbatim)
    for name, fill, fn in (
        ("mark-ice.svg", p["ice-signal"], _master_mark_group),
        ("mark-ink.svg", p["deep-ink"], _master_mark_group),
        ("mark-frost.svg", p["frost"], _master_mark_group),
        ("mark-white.svg", "#FFFFFF", _master_mark_group),
        ("mark-black.svg", "#000000", _master_mark_group),
        ("mark-micro-ice.svg", p["ice-signal"], _micro_mark_group),
        ("mark-micro-ink.svg", p["deep-ink"], _micro_mark_group),
    ):
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200" '
            f'viewBox="0 0 200 200">{fn(fill)}</svg>\n'
        )
        (ASSETS_DIR / name).write_text(svg, encoding="utf-8")

    # 2. App icons (rounded Deep Ink / Frost square + Master mark)
    for name, bg, fg in (
        ("icon-dark.svg", p["deep-ink"], p["ice-signal"]),
        ("icon-light.svg", p["frost"], p["deep-ink"]),
    ):
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200" viewBox="0 0 200 200">'
            f'<rect width="200" height="200" rx="24" fill="{bg}"/>'
            f'{_master_mark_group(fg)}</svg>\n'
        )
        (ASSETS_DIR / name).write_text(svg, encoding="utf-8")

    # 3. Horizontal lockups (Space Grotesk Bold, -0.035em tracking, optical kerning)
    wm_paths, wm_width = _text_to_svg_paths(
        sg_bold,
        "OSINT-D2",
        font_size=50.0,
        tracking_em=-0.035,
        pair_adjust_em=wordmark_kern,
    )
    lockup_w = int(round(142 + wm_width + 24))
    for name, mark_fill, text_fill in (
        ("lockup-dark.svg", p["ice-signal"], p["frost"]),
        ("lockup-light.svg", p["deep-ink"], p["deep-ink"]),
    ):
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{lockup_w}" height="130" '
            f'viewBox="0 0 {lockup_w} 130">'
            f'<g transform="translate(0 0) scale(.65)">{_master_mark_group(mark_fill)}</g>'
            f'<g fill="{text_fill}" transform="translate(142 83)">{wm_paths}</g>'
            f'</svg>\n'
        )
        (ASSETS_DIR / name).write_text(svg, encoding="utf-8")

    # 4. Vertical lockups (symbol top, Space Grotesk Bold wordmark bottom)
    v_paths, v_width = _text_to_svg_paths(
        sg_bold,
        "OSINT-D2",
        font_size=38.0,
        tracking_em=-0.035,
        pair_adjust_em=wordmark_kern,
    )
    v_w = 240
    v_x = (v_w - v_width) / 2.0
    for name, mark_fill, text_fill in (
        ("lockup-vertical-dark.svg", p["ice-signal"], p["frost"]),
        ("lockup-vertical-light.svg", p["deep-ink"], p["deep-ink"]),
    ):
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{v_w}" height="240" viewBox="0 0 {v_w} 240">'
            f'<g transform="translate(45 10) scale(.75)">{_master_mark_group(mark_fill)}</g>'
            f'<g fill="{text_fill}" transform="translate({v_x:.2f} 206)">{v_paths}</g>'
            f'</svg>\n'
        )
        (ASSETS_DIR / name).write_text(svg, encoding="utf-8")

    # 5. README Hero Banners (1280 x 640) + Social Preview (1280 x 640)
    hero_wm_paths, _ = _text_to_svg_paths(
        sg_bold,
        "OSINT-D2",
        font_size=92.0,
        tracking_em=-0.035,
        pair_adjust_em=wordmark_kern,
    )
    tagline_paths, _ = _text_to_svg_paths(
        sg_semi,
        "Discover the unseen.",
        font_size=34.0,
        tracking_em=-0.015,
    )
    desc_paths, _ = _text_to_svg_paths(
        sg_med,
        "OPEN-SOURCE INTELLIGENCE",
        font_size=20.0,
        tracking_em=0.06,
    )

    for name, bg, line_color, mark_fill, wm_fill, tag_fill, desc_fill in (
        ("readme-dark.svg", p["deep-ink"], p["mist"], p["ice-signal"], p["frost"], p["ice-signal"], p["mist"]),
        ("readme-light.svg", p["frost"], p["ink-link"], p["deep-ink"], p["deep-ink"], p["ink-link"], p["slate"]),
    ):
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="640" viewBox="0 0 1280 640">'
            f'<rect width="1280" height="640" fill="{bg}"/>'
            f'<path d="M72 90H1208M72 550H1208" stroke="{line_color}" stroke-opacity="0.35"/>'
            f'<g transform="translate(760 100) scale(2.1)">{_master_mark_group(mark_fill)}</g>'
            f'<g fill="{wm_fill}" transform="translate(72 315)">{hero_wm_paths}</g>'
            f'<g fill="{tag_fill}" transform="translate(75 379)">{tagline_paths}</g>'
            f'<g fill="{desc_fill}" transform="translate(75 436)">{desc_paths}</g>'
            f'</svg>\n'
        )
        (ASSETS_DIR / name).write_text(svg, encoding="utf-8")

    # Social preview (1280 x 640) — editorial dark composition with subtle Slate geometric framing
    sub_paths, _ = _text_to_svg_paths(
        sg_med,
        "OPEN-SOURCE INTELLIGENCE TOOLKIT",
        font_size=19.0,
        tracking_em=0.07,
    )
    social_svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="640" viewBox="0 0 1280 640">'
        f'<rect width="1280" height="640" fill="{p["deep-ink"]}"/>'
        f'<rect x="40" y="40" width="1200" height="560" rx="12" fill="none" stroke="{p["slate"]}" stroke-width="2"/>'
        f'<g transform="translate(770 110) scale(2.05)">{_master_mark_group(p["ice-signal"])}</g>'
        f'<g fill="{p["frost"]}" transform="translate(88 308)">{hero_wm_paths}</g>'
        f'<g fill="{p["ice-signal"]}" transform="translate(91 372)">{tagline_paths}</g>'
        f'<g fill="{p["mist"]}" transform="translate(91 428)">{sub_paths}</g>'
        f'</svg>\n'
    )
    (ASSETS_DIR / "social-preview.svg").write_text(social_svg, encoding="utf-8")


async def rasterize_all() -> None:
    p = _load_primitives()
    tasks: list[tuple[str, int, int, str | None]] = [
        ("readme-dark.svg", 1280, 640, None),
        ("readme-light.svg", 1280, 640, None),
        ("social-preview.svg", 1280, 640, None),
        ("icon-dark.svg", 512, 512, None),
        ("icon-light.svg", 512, 512, None),
    ]
    # Micro 16/24/32 and Master 48/64 favicons
    micro_ice = (ASSETS_DIR / "mark-micro-ice.svg").read_text(encoding="utf-8")
    micro_ink = (ASSETS_DIR / "mark-micro-ink.svg").read_text(encoding="utf-8")
    master_ice = (ASSETS_DIR / "mark-ice.svg").read_text(encoding="utf-8")
    master_ink = (ASSETS_DIR / "mark-ink.svg").read_text(encoding="utf-8")

    favicon_jobs = [
        ("favicon-dark-16.png", 16, micro_ice, p["deep-ink"], 2),
        ("favicon-dark-24.png", 24, micro_ice, p["deep-ink"], 3),
        ("favicon-dark-32.png", 32, micro_ice, p["deep-ink"], 4),
        ("favicon-dark-48.png", 48, master_ice, p["deep-ink"], 6),
        ("favicon-dark-64.png", 64, master_ice, p["deep-ink"], 8),
        ("favicon-light-16.png", 16, micro_ink, p["frost"], 2),
        ("favicon-light-24.png", 24, micro_ink, p["frost"], 3),
        ("favicon-light-32.png", 32, micro_ink, p["frost"], 4),
        ("favicon-light-48.png", 48, master_ink, p["frost"], 6),
        ("favicon-light-64.png", 64, master_ink, p["frost"], 8),
    ]

    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        for svg_name, w, h, _ in tasks:
            svg_text = (ASSETS_DIR / svg_name).read_text(encoding="utf-8")
            html = (
                f'<!DOCTYPE html><html><body style="margin:0;padding:0;overflow:hidden;">'
                f'{svg_text}</body></html>'
            )
            page = await browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
            await page.set_content(html, wait_until="load")
            out_png = ASSETS_DIR / svg_name.replace(".svg", ".png").replace("icon-dark", "icon-dark-512").replace("icon-light", "icon-light-512")
            await page.screenshot(path=str(out_png), omit_background=True)
            await page.close()

        for png_name, size, svg_text, bg, radius in favicon_jobs:
            pad = max(1, round(size * 0.10))
            inner = size - pad * 2
            html = (
                f'<!DOCTYPE html><html><body style="margin:0;padding:0;background:transparent;overflow:hidden;">'
                f'<div style="width:{size}px;height:{size}px;border-radius:{radius}px;background:{bg};'
                f'display:flex;align-items:center;justify-content:center;">'
                f'<div style="width:{inner}px;height:{inner}px;display:flex;">{svg_text}</div>'
                f'</div></body></html>'
            )
            page = await browser.new_page(viewport={"width": size, "height": size}, device_scale_factor=1)
            await page.set_content(html, wait_until="load")
            await page.evaluate(f"""() => {{
                const s = document.querySelector('svg');
                s.setAttribute('width', '{inner}');
                s.setAttribute('height', '{inner}');
            }}""")
            await page.screenshot(path=str(ASSETS_DIR / png_name), omit_background=True)
            await page.close()

        await browser.close()

    # Build multi-resolution favicon.ico (16, 24, 32, 48, 64) from dark variants
    imgs = [Image.open(ASSETS_DIR / f"favicon-dark-{s}.png").convert("RGBA") for s in (16, 24, 32, 48, 64)]
    imgs[0].save(ASSETS_DIR / "favicon.ico", format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64)], append_images=imgs[1:])


def sync_runtime_assets() -> None:
    DOCS_ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    VENDOR_BRAND_DIR.mkdir(parents=True, exist_ok=True)

    for name in ("mark-ice.svg", "mark-ink.svg", "mark-micro-ice.svg", "mark-micro-ink.svg", "lockup-dark.svg", "lockup-light.svg", "favicon.ico"):
        (VENDOR_BRAND_DIR / name).write_bytes((ASSETS_DIR / name).read_bytes())
    (VENDOR_BRAND_DIR / "favicon-32.png").write_bytes((ASSETS_DIR / "favicon-dark-32.png").read_bytes())

    for src_name, dst_name in (
        ("mark-ice.svg", "mark-ice.svg"),
        ("mark-ink.svg", "mark-ink.svg"),
        ("mark-micro-ice.svg", "mark-micro-ice.svg"),
        ("lockup-dark.svg", "lockup-dark.svg"),
        ("lockup-light.svg", "lockup-light.svg"),
        ("favicon.ico", "favicon.ico"),
        ("favicon-dark-32.png", "favicon.png"),
        ("social-preview.png", "social-preview.png"),
    ):
        (DOCS_ASSETS_DIR / dst_name).write_bytes((ASSETS_DIR / src_name).read_bytes())


if __name__ == "__main__":
    build_svgs()
    asyncio.run(rasterize_all())
    sync_runtime_assets()
    print("Brand assets finalized and synced.")
