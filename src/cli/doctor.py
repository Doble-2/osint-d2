"""Doctor command for environment diagnostics."""

from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from adapters.browser import can_install_chromium, chromium_install_hint, chromium_path, install_chromium
from adapters.http_client import build_async_client
from adapters.report_exporter import export_person_pdf
from cli.theme import make_theme
from core.config import AI_PROVIDER_PRESETS, AppSettings, write_user_env_vars
from core.domain.language import Language
from core.domain.models import PersonEntity

app = typer.Typer(no_args_is_help=True, help="Environment diagnostics and configuration checks.")

_console = Console(theme=make_theme())


async def _check_http(url: str) -> tuple[bool, str]:
    try:
        async with build_async_client() as client:
            response = await client.get(url)
        return True, f"HTTP {response.status_code}"
    except Exception as exc:
        return False, str(exc)


def _check_pdf() -> tuple[bool, str]:
    """Attempt to generate a minimal PDF to detect WeasyPrint issues."""

    try:
        with tempfile.TemporaryDirectory() as tmp:
            person = PersonEntity(target="doctor", profiles=[])
            export_person_pdf(person=person, output_path=Path(tmp) / "doctor.pdf", language=Language.ENGLISH)
        return True, "OK"
    except Exception as exc:
        return False, str(exc)


def _check_chromium() -> tuple[bool, str]:
    """Check that Playwright's browser, used for dashboard PDFs and graphs, exists."""

    try:
        path = chromium_path()
    except Exception as exc:
        return False, str(exc)
    return Path(path).exists(), path


@app.command()
def run() -> None:
    """Run baseline diagnostics and show how to fix what fails."""

    settings = AppSettings()
    fixes: list[str] = []
    failed = False

    table = Table(title="OSINT-D2 Doctor", title_style="brand", border_style="brand.border")
    table.add_column("Check", style="brand", no_wrap=True)
    table.add_column("Status", style="brand.ink")
    table.add_column("Details", style="brand.muted")

    # Config
    table.add_row("AI provider", "CONFIGURED", settings.ai_provider)
    if settings.ai_api_key:
        table.add_row("AI key", "CONFIGURED", "Saved; credentials were not tested")
    elif settings.ai_provider.lower() == "ollama":
        table.add_row("AI key", "OK", "Not needed for Ollama")
    else:
        table.add_row("AI key", "[status.warning]MISSING[/status.warning]", "`agent` fails; AI analysis uses a local heuristic.")
        fixes.append("AI key: run `osint-d2 doctor setup-ai` or set OSINT_D2_AI_API_KEY.")
    table.add_row("AI base_url", "CONFIGURED", settings.ai_base_url)
    table.add_row("AI model", "CONFIGURED", settings.ai_model)

    if settings.hibp_api_key:
        table.add_row("HIBP key", "OK", "Configured")
    else:
        table.add_row("HIBP key", "OFF", "Breach checks are unavailable. Set OSINT_D2_HIBP_API_KEY to use them.")

    # Connectivity (best-effort)
    ok_http, detail_http = asyncio.run(_check_http("https://github.com"))
    table.add_row("HTTP (github.com)", "OK" if ok_http else "[status.error]FAIL[/status.error]", detail_http)
    if not ok_http:
        failed = True
        fixes.append("HTTP: check your network connection and proxy settings.")

    # PDF
    ok_pdf, detail_pdf = _check_pdf()
    table.add_row("CLI PDFs (optional)", "OK" if ok_pdf else "[status.warning]NOT INSTALLED[/status.warning]", detail_pdf)
    if not ok_pdf:
        fixes.append(
            "Optional, for --export-pdf: install Pango (see the installation guide). "
            "Scans work without it, and --export-pdf falls back to HTML."
        )

        if sys.platform == "darwin":
            fixes.append('macOS with Homebrew: export DYLD_FALLBACK_LIBRARY_PATH="$(brew --prefix)/lib:$HOME/lib:/usr/local/lib:/usr/lib"')

    # Chromium
    ok_chromium, detail_chromium = _check_chromium()
    table.add_row("Chromium (optional)", "DETECTED" if ok_chromium else "[status.warning]NOT INSTALLED[/status.warning]", detail_chromium)
    if not ok_chromium:
        fixes.append(f"Optional, for dashboard PDFs and graph images: {chromium_install_hint()}")

    # Proxy (ScrapingAnt)
    proxy_mode = settings.effective_proxy_mode
    if proxy_mode:
        raw_key = settings.proxy_api_key.get_secret_value() if settings.proxy_api_key else ""
        key_masked = "****" + raw_key[-4:] if raw_key else "(none)"
        country = settings.proxy_country.upper() if settings.proxy_country else "auto"
        table.add_row("Proxy mode", "OK", f"{proxy_mode} (ScrapingAnt)")
        table.add_row("Proxy API key", "OK", key_masked)
        table.add_row("Proxy country", "OK", country)
    else:
        table.add_row("Proxy mode", "OFF", "Direct connections (no proxy)")

    _console.print(table)

    if fixes:
        _console.print("\n[bold]How to fix:[/bold]")
        for fix in fixes:
            _console.print(f"  - {fix}", markup=False)

    if failed:
        raise typer.Exit(code=1)


@app.command(name="install-browser")
def install_browser() -> None:
    """Download Chromium, used for dashboard PDFs and graph images."""

    if not can_install_chromium():
        _console.print(chromium_install_hint(), markup=False)
        raise typer.Exit(code=1)
    if not install_chromium():
        _console.print("[status.error]Chromium could not be installed.[/status.error] Check your connection and try again.")
        raise typer.Exit(code=1)
    _console.print("[status.success]Chromium is installed.[/status.success]")


@app.command(name="setup-ai")
def setup_ai() -> None:
    """Interactive AI setup (stores config in the user config .env).

    Designed for PyInstaller/non-Python users: no manual .env editing.
    """

    provider = typer.prompt(
        f"AI provider ({', '.join(AI_PROVIDER_PRESETS)})",
        default="deepseek",
        show_default=True,
    ).strip().lower()

    preset = AI_PROVIDER_PRESETS.get(provider, {})
    if not preset:
        _console.print("[status.warning]Unknown provider preset. You can still enter custom values.[/status.warning]")

    base_url = typer.prompt("AI base URL", default=preset.get("base_url", ""), show_default=True).strip()
    model = typer.prompt("AI model", default=preset.get("model", ""), show_default=True).strip()
    api_key = typer.prompt("AI API key (blank keeps it only for the same provider and URL)", hide_input=True, default="", show_default=False).strip()

    if not base_url or not model:
        raise typer.BadParameter("base_url and model are required")

    values = {
        "OSINT_D2_AI_PROVIDER": provider,
        "OSINT_D2_AI_BASE_URL": base_url,
        "OSINT_D2_AI_MODEL": model,
    }
    if api_key:
        values["OSINT_D2_AI_API_KEY"] = api_key
    env_path = write_user_env_vars(values)

    _console.print(f"[status.success]Saved AI config to:[/status.success] {env_path}")
    active = AppSettings()
    if (active.ai_provider.lower(), active.ai_base_url, active.ai_model) != (provider, base_url, model) or (
        api_key and (not active.ai_api_key or active.ai_api_key.get_secret_value() != api_key)
    ):
        _console.print("[status.warning]The active configuration differs. Environment variables and the project .env take priority.[/status.warning]")
    elif provider != "ollama" and not active.ai_api_key:
        _console.print("[status.warning]This provider needs an API key before you can start an agent investigation.[/status.warning]")
