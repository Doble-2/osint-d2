"""CLI UI components powered by Rich under the UNSEEN / ARCTIC identity."""

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from adapters.evidence_presentation import format_confidence_provenance
from core import __version__
from core.domain.models import AnalysisReport


def print_banner(console: Console) -> None:
    """Render a compact, sober UNSEEN / ARCTIC header for interactive sessions."""
    header = Text()
    header.append("OSINT-D2", style="brand")
    header.append("  /  ", style="brand.muted")
    header.append("UNSEEN", style="brand.ink")
    header.append(f"  v{__version__}", style="brand.muted")
    header.append("\nOpen-source intelligence toolkit", style="brand.muted")

    if console.width < 72:
        console.print(header)
        console.print("─" * min(console.width, 48), style="brand.border")
        return

    console.print(
        Panel(
            header,
            border_style="brand.border",
            padding=(0, 2),
            expand=False,
        )
    )


def build_profiles_table(*, compact: bool = False, show_error: bool = True) -> Table:
    """Create the Rich table used to display discovered profiles."""
    table = Table(
        title="Observed Profiles",
        title_style="brand",
        border_style="brand.border",
        show_lines=compact,
        expand=not compact,
    )
    table.add_column("Network", style="brand", no_wrap=True)
    table.add_column("Username", style="brand.ink")
    table.add_column("Scan", no_wrap=True)
    table.add_column("Attribution", no_wrap=not compact)
    if not compact:
        table.add_column("URL", style="brand.link", overflow="fold")
        if show_error:
            table.add_column("Error", style="status.error", overflow="fold")
    else:
        table.add_column("Details", style="brand.muted", overflow="fold")
    return table


def build_breaches_table(*, compact: bool = False) -> Table:
    """Create the Rich table used to display HIBP breach results."""
    table = Table(
        title="Breaches (HIBP)",
        title_style="brand",
        border_style="brand.border",
        show_lines=compact,
    )
    table.add_column("Email", style="brand", no_wrap=True)
    table.add_column("Breach", style="brand.ink")
    table.add_column("Domain", style="brand.ink", no_wrap=True)
    table.add_column("Date", style="brand.muted", no_wrap=True)
    table.add_column("Records", style="brand.ink", justify="right", no_wrap=True)
    table.add_column("Data classes", style="brand.muted")
    table.add_column("Status", style="status.warning", justify="right", no_wrap=True)
    table.add_column("Error", style="status.error")
    return table


def build_analysis_panel(report: AnalysisReport) -> Panel:
    """Render the AI analysis report in a Rich panel with explicit provenance."""
    title = Text("AI Analysis", style="brand")
    body = Text()
    body.append(report.summary.strip() + "\n")

    summary_lower = report.summary.lower()
    highlights_in_summary = (
        "highlight" in summary_lower
        or "puntos clave" in summary_lower
        or "hallazgos" in summary_lower
    )
    if report.highlights and not highlights_in_summary:
        body.append("\nHighlights:\n", style="brand")
        for h in report.highlights:
            body.append(f"- {h}\n")

    if report.confidence is not None:
        body.append(f"\nConfidence: {format_confidence_provenance(report)}", style="brand.muted")
    if report.model:
        body.append(f"\nModel: {report.model}", style="brand.muted")

    return Panel(body, title=title, border_style="brand.border")
