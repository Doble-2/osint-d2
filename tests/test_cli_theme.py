"""Tests for CLI UNSEEN / ARCTIC theming, NO_COLOR/TERM=dumb, pipe JSON purity, and widths."""

from __future__ import annotations

import inspect
import io
import json
import re
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from rich.console import Console
from typer.testing import CliRunner

from cli.main import app
from cli.output import print_profiles_table
from cli.theme import make_theme, resolve_light_mode
from cli.ui_components import build_analysis_panel, print_banner
from core.domain.models import AnalysisReport, PersonEntity, SocialProfile


def _make_cli_runner() -> CliRunner:
    if "mix_stderr" in inspect.signature(CliRunner.__init__).parameters:
        return CliRunner(mix_stderr=False)
    return CliRunner()


runner = _make_cli_runner()
ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def test_make_theme_dark_and_light(monkeypatch):
    monkeypatch.delenv("OSINT_D2_THEME", raising=False)
    assert resolve_light_mode() is False
    dark = make_theme(light=False)
    light = make_theme(light=True)
    assert dark.styles["brand"] != light.styles["brand"]
    monkeypatch.setenv("OSINT_D2_THEME", "light")
    assert resolve_light_mode() is True


@pytest.mark.parametrize("width", [60, 80, 120])
def test_banner_and_profiles_table_render_across_widths(width: int, monkeypatch):
    buf = io.StringIO()
    console = Console(file=buf, width=width, theme=make_theme(), no_color=True)
    monkeypatch.setattr("cli.output.out_console", console)
    print_banner(console)
    person = PersonEntity(
        target="demo-user",
        profiles=[
            SocialProfile(
                url="https://example.com/demo-user",
                username="demo-user",
                network_name="github",
                exists=True,
                metadata={"scan_status": "found", "identity_status": "corroborated"},
            ),
        ],
    )
    print_profiles_table(person=person, primary_usernames=["demo-user"])
    out = buf.getvalue()
    assert "OSINT-D2" in out
    assert "demo-user" in out
    assert "Observed" in out
    assert "Corroborated" in out
    assert not ANSI_RE.search(out)


def test_no_color_and_term_dumb_emit_no_ansi():
    buf = io.StringIO()
    console = Console(file=buf, width=80, theme=make_theme(), no_color=True)
    print_banner(console)
    console.print(build_analysis_panel(AnalysisReport(summary="Demo", highlights=["h1"], confidence=0.5, model="heuristic")))
    out = buf.getvalue()
    assert not ANSI_RE.search(out)
    assert "heuristic score" in out


def test_json_pipe_has_no_ansi_or_banner():
    person = PersonEntity(
        target="demo-user",
        profiles=[SocialProfile(url="https://example.com/demo-user", username="demo-user", network_name="github", exists=True)],
    )
    fake = SimpleNamespace(person=person, usernames=["demo-user"], emails=[])
    with patch("cli.commands.scanning.run_hunt_pipeline", new=AsyncMock(return_value=fake)):
        result = runner.invoke(
            app,
            ["hunt", "-u", "demo-user", "--format", "json"],
            env={"NO_COLOR": "1", "TERM": "dumb"},
        )
    assert result.exit_code == 0
    assert not ANSI_RE.search(result.stdout)
    payload = json.loads(result.stdout)
    assert payload["target"] == "demo-user"
    assert "UNSEEN" not in result.stdout


def test_help_works_with_no_color_and_term_dumb():
    result = runner.invoke(app, ["--help"], env={"NO_COLOR": "1", "TERM": "dumb"})
    assert result.exit_code == 0
    assert not ANSI_RE.search(result.stdout)
    assert "osint-d2" in result.stdout
