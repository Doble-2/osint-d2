"""Foundation gate tests: token generation parity, contrast, assets, and evidence contract."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from adapters.evidence_presentation import format_confidence_provenance, present_profile_evidence
from core.domain.models import AnalysisReport, SocialProfile

ROOT = Path(__file__).resolve().parent.parent
BRAND_JSON = ROOT / "brand" / "tokens" / "brand.json"
ASSETS_DIR = ROOT / "brand" / "assets"
TEMPLATES_DIR = ROOT / "src" / "adapters" / "templates"


def _rel_lum(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def _contrast_ratio(fg: str, bg: str) -> float:
    l1, l2 = _rel_lum(fg), _rel_lum(bg)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


def test_generated_brand_artifacts_have_zero_drift():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "generate_brand_tokens", ROOT / "scripts" / "generate_brand_tokens.py"
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.main(["--check"]) == 0


def test_brand_token_contrast_meets_wcag_aa():
    tokens = json.loads(BRAND_JSON.read_text(encoding="utf-8"))
    for mode in ("dark", "light"):
        t = tokens["theme"][mode]
        assert _contrast_ratio(t["text"], t["bg"]) >= 4.5, mode
        assert _contrast_ratio(t["text"], t["surface"]) >= 4.5, mode
        assert _contrast_ratio(t["text-muted"], t["bg"]) >= 4.5, mode
        assert _contrast_ratio(t["text-muted"], t["surface"]) >= 4.5, mode
        assert _contrast_ratio(t["link"], t["bg"]) >= 4.5, mode
        assert _contrast_ratio(t["on-accent"], t["accent"]) >= 4.5, mode
        assert _contrast_ratio(t["success"], t["bg"]) >= 4.5, mode
        assert _contrast_ratio(t["warning"], t["bg"]) >= 4.5, mode
        assert _contrast_ratio(t["danger"], t["bg"]) >= 4.5, mode
        assert _contrast_ratio(t["border"], t["surface"]) >= 3.0, mode


def test_svg_marks_preserve_canonical_geometry_and_transparency():
    master = (ASSETS_DIR / "mark-ice.svg").read_text(encoding="utf-8")
    assert 'viewBox="0 0 200 200"' in master
    assert "<rect" not in master
    assert "A31 31 0 1 1" in master
    assert "translate(0 -63.508530)" in master

    micro = (ASSETS_DIR / "mark-micro-ice.svg").read_text(encoding="utf-8")
    assert 'viewBox="0 0 200 200"' in micro
    assert "<rect" not in micro
    assert "A36 36 0 1 1" in micro
    assert "translate(0 -57.735027)" in micro


def test_lockups_and_heroes_use_outlined_paths_without_text_tags():
    for name in (
        "lockup-dark.svg",
        "lockup-light.svg",
        "lockup-vertical-dark.svg",
        "lockup-vertical-light.svg",
        "readme-dark.svg",
        "readme-light.svg",
        "social-preview.svg",
    ):
        svg = (ASSETS_DIR / name).read_text(encoding="utf-8")
        assert "<text" not in svg, f"{name} must outline typography to paths"
        assert "<path" in svg, name


def test_required_runtime_brand_assets_and_font_licenses_exist():
    fonts_dir = TEMPLATES_DIR / "vendor" / "fonts"
    for lic in ("LICENSE-SpaceGrotesk.txt", "LICENSE-IBMPlexMono.txt", "LICENSE-Inter.txt", "LICENSE-NotoSansArabic.txt"):
        assert (fonts_dir / lic).is_file(), lic

    brand_dir = TEMPLATES_DIR / "vendor" / "brand"
    for asset in ("favicon.ico", "favicon-32.png", "mark-ice.svg", "mark-ink.svg", "lockup-dark.svg", "lockup-light.svg"):
        assert (brand_dir / asset).is_file(), asset


def test_no_external_google_fonts_in_templates_or_docs():
    for path in [
        TEMPLATES_DIR / "dashboard.html",
        TEMPLATES_DIR / "report.html",
        ROOT / "docs" / "stylesheets" / "extra.css",
    ]:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"fonts\.googleapis\.com|fonts\.gstatic\.com", text), str(path)


@pytest.mark.parametrize(
    ("exists", "metadata", "expected_op", "expected_ep"),
    [
        (True, {"scan_status": "found", "identity_status": "anchored"}, "OBS", "ANC"),
        (True, {"scan_status": "found", "identity_status": "corroborated"}, "OBS", "COR"),
        (True, {"scan_status": "found"}, "OBS", "REV"),
        (False, {"scan_status": "absent"}, "ABS", "N/A"),
        (False, {"scan_status": "blocked"}, "LIM", "N/A"),
        (False, {"error": "timeout", "scan_status": "error"}, "ERR", "N/A"),
        (False, {"trust_discarded": True}, "OBS", "DISC"),
    ],
)
def test_evidence_presentation_contract(exists, metadata, expected_op, expected_ep):
    prof = SocialProfile(url="https://example.com/u", username="demo", network_name="github", exists=exists, metadata=metadata)
    pres = present_profile_evidence(prof)
    assert pres.operational_code == expected_op
    assert pres.epistemic_code == expected_ep


def test_confidence_provenance_never_hides_heuristic():
    assert format_confidence_provenance(None) == "Not evaluated"
    assert "heuristic" in format_confidence_provenance(AnalysisReport(summary="x", confidence=0.5, model="heuristic"))
    assert "model estimate" in format_confidence_provenance(AnalysisReport(summary="x", confidence=0.82, model="deepseek-chat"))
