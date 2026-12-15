"""Terminal tables, report exports, and the trust anchor prompt."""

from __future__ import annotations

from rich.console import Console
from rich.prompt import Confirm, Prompt
from rich.text import Text

from adapters.evidence_presentation import present_profile_evidence
from adapters.json_exporter import export_person_json
from adapters.report_exporter import export_person_html, export_person_pdf
from adapters.report_store import new_report_dir, purge_expired
from cli.shared import out_console
from cli.ui_components import build_breaches_table, build_profiles_table
from core.config import AppSettings
from core.domain.language import Language
from core.domain.models import PersonEntity
from core.services.identity_pipeline import sanitize_target_for_filename


def print_profiles_table(*, person: PersonEntity, primary_usernames: list[str]) -> None:
    main_set = {username.lower() for username in primary_usernames if username}
    main_profiles: list = []
    extra_profiles: list = []
    for profile in person.profiles:
        username_value = (profile.username or "").lower()
        if username_value and username_value in main_set:
            main_profiles.append(profile)
        else:
            extra_profiles.append(profile)

    main_profiles.sort(key=lambda p: (p.username or "").lower())
    extra_profiles.sort(key=lambda p: (p.username or "").lower())

    compact = out_console.width < 100
    if compact:
        out_console.print("[brand]Observed Profiles[/brand]")
        for profile in main_profiles + extra_profiles:
            err = ""
            if isinstance(profile.metadata, dict):
                maybe_err = profile.metadata.get("error")
                if isinstance(maybe_err, str):
                    err = maybe_err
            ev = present_profile_evidence(profile)
            out_console.print(
                f"  [brand]{profile.network_name}[/brand] · [brand.ink]{profile.username}[/brand.ink]"
            )
            out_console.print(
                f"    [{ev.operational_style}][{ev.operational_code}] {ev.operational_label}[/{ev.operational_style}]  "
                f"[{ev.epistemic_style}][{ev.epistemic_code}] {ev.epistemic_label}[/{ev.epistemic_style}]"
            )
            out_console.print(f"    [brand.link]{profile.url}[/brand.link]", overflow="fold")
            if err:
                out_console.print(f"    [status.error]Error: {err}[/status.error]", overflow="fold")
        return

    all_profiles = main_profiles + extra_profiles
    has_errors = any(
        isinstance(p.metadata, dict) and isinstance(p.metadata.get("error"), str) and p.metadata.get("error")
        for p in all_profiles
    )

    table = build_profiles_table(compact=False, show_error=has_errors)
    for profile in all_profiles:
        err = ""
        if isinstance(profile.metadata, dict):
            maybe_err = profile.metadata.get("error")
            if isinstance(maybe_err, str):
                err = maybe_err
        ev = present_profile_evidence(profile)
        op_cell = Text(f"[{ev.operational_code}] {ev.operational_label}", style=ev.operational_style)
        ep_cell = Text(f"[{ev.epistemic_code}] {ev.epistemic_label}", style=ev.epistemic_style)
        row: list[str | Text] = [
            profile.network_name,
            profile.username,
            op_cell,
            ep_cell,
            str(profile.url),
        ]
        if has_errors:
            row.append(err)
        table.add_row(*row)
    out_console.print(table)


def print_breaches_table(*, person: PersonEntity) -> None:
    hibp_profiles = [p for p in person.profiles if (p.network_name or "").lower() == "hibp"]
    if not hibp_profiles:
        return

    compact = out_console.width < 100
    table = build_breaches_table(compact=False)
    compact_entries: list[tuple[str, str, str, str]] = []
    printed_rows = 0

    for profile in sorted(hibp_profiles, key=lambda p: (p.username or "").lower()):
        md = profile.metadata if isinstance(profile.metadata, dict) else {}
        status_code = md.get("status_code")
        error = md.get("error")
        status_text = "" if status_code is None else str(status_code)
        error_text = str(error) if isinstance(error, str) else ""
        email_value = profile.username

        breaches_dump = md.get("breaches")
        breaches_list = []
        if isinstance(breaches_dump, dict):
            maybe = breaches_dump.get("breaches")
            if isinstance(maybe, list):
                breaches_list = [b for b in maybe if isinstance(b, dict)]

        if status_code != 200:
            err_msg = error_text or (f"hibp_http_{status_text}" if status_text else "hibp_no_response")
            compact_entries.append((email_value, "Unavailable", f"HTTP {status_text}" if status_text else "No response", err_msg))
            table.add_row(email_value, "-", "-", "-", "-", "-", status_text, err_msg)
            printed_rows += 1
            continue

        if not breaches_list:
            compact_entries.append((email_value, "None observed", f"HTTP {status_text}" if status_text else "", ""))
            table.add_row(email_value, "(none)", "", "", "0", "", status_text, "")
            printed_rows += 1
            continue

        for breach in breaches_list:
            title = str(breach.get("title") or "")
            domain = str(breach.get("domain") or "")
            date = str(breach.get("breach_date") or "")
            records = breach.get("pwn_count")
            records_text = str(records) if records is not None else ""
            data_classes = breach.get("data_classes")
            if isinstance(data_classes, list):
                classes_text = ", ".join(str(x) for x in data_classes if x is not None)
            else:
                classes_text = ""

            meta_bits = [bit for bit in (domain, date, f"{records_text} records" if records_text else "", classes_text) if bit]
            compact_entries.append((email_value, title, " · ".join(meta_bits), ""))
            table.add_row(email_value, title, domain, date, records_text, classes_text, status_text, "")
            printed_rows += 1

    if printed_rows:
        if compact:
            out_console.print("[brand]Breaches (HIBP)[/brand]")
            for email_val, label, meta, err_msg in compact_entries:
                out_console.print(f"  [brand]{email_val}[/brand] · [brand.ink]{label}[/brand.ink]")
                if meta:
                    out_console.print(f"    [brand.muted]{meta}[/brand.muted]", overflow="fold")
                if err_msg:
                    out_console.print(f"    [status.error]{err_msg}[/status.error]", overflow="fold")
        else:
            out_console.print(table)


def handle_exports(
    *,
    person: PersonEntity,
    console: Console,
    export_pdf: bool,
    export_json: bool,
    export_canvas: bool = False,
    export_html: bool = False,
    language: Language,
) -> None:
    if not export_pdf and not export_json and not export_canvas and not export_html:
        return

    purge_expired(AppSettings().report_retention_days)
    safe_name = sanitize_target_for_filename(person.target)
    reports_dir = new_report_dir(person.target)

    if export_canvas or export_html:
        try:
            from adapters.graph_exporter import GraphExporter

            graph = GraphExporter.build_graph(person)
            if export_canvas:
                canvas_path = reports_dir / f"{safe_name}.canvas"
                GraphExporter.export_canvas(graph, canvas_path)
                console.print(f"\n[status.success]Obsidian Canvas graph generated:[/status.success] {canvas_path}")
            if export_html:
                html_graph_path = reports_dir / f"{safe_name}_graph.html"
                GraphExporter.export_html(graph, html_graph_path, title=f"OSINT Graph — {person.target}")
                console.print(f"[status.success]Interactive HTML graph generated:[/status.success] {html_graph_path}")
        except Exception as exc:
            console.print(f"\n[status.error]Graph export failed:[/status.error] {exc}")

    if export_pdf:
        try:
            out_path = reports_dir / f"{safe_name}.pdf"
            export_person_pdf(person=person, output_path=out_path, language=language)
            console.print(f"\n[status.success]PDF generated:[/status.success] {out_path}")
        except Exception as exc:
            console.print(f"\n[status.error]PDF export failed:[/status.error] {exc}")
            html_path = reports_dir / f"{safe_name}.html"
            try:
                export_person_html(person=person, output_path=html_path, language=language)
                console.print(f"[status.warning]Fallback HTML generated:[/status.warning] {html_path}")
            except Exception as html_exc:
                console.print(f"[status.error]HTML export failed:[/status.error] {html_exc}")

    if export_json:
        try:
            json_path = reports_dir / f"{safe_name}.json"
            export_person_json(person=person, output_path=json_path)
            console.print(f"\n[status.success]JSON generated:[/status.success] {json_path}")
        except Exception as exc:
            console.print(f"\n[status.error]JSON export failed:[/status.error] {exc}")


def ask_trust_anchors(console: Console) -> list[str]:
    """Interactive prompt to collect trust anchors.

    Handles multiple anchors per line (comma or space separated).
    """
    anchors: list[str] = []
    use_trust = Confirm.ask(
        "Add trusted identity sources? (e.g. instagram:user, email:user@mail.com)",
        default=False,
    )
    if not use_trust:
        return anchors

    console.print(
        "  [brand.muted]Format: network:username or email:user@domain.com[/brand.muted]\n"
        "  [brand.muted]Examples: github:johndoe  email:john@example.com[/brand.muted]\n"
        "  [brand.muted]You can enter multiple per line (comma or space separated).[/brand.muted]\n"
        "  [brand.muted]Empty line to finish.[/brand.muted]"
    )
    while True:
        raw = Prompt.ask("  Trust anchor(s)", default="").strip()
        if not raw:
            break
        parts = [p.strip() for p in raw.replace(",", " ").split() if p.strip()]
        for part in parts:
            if ":" not in part:
                console.print(f"  [status.warning]Skipped '{part}' — invalid format. Use network:username[/status.warning]")
                continue
            anchors.append(part)
            console.print(f"  [status.success]  + {part}[/status.success]")

    if anchors:
        console.print(f"  [status.success]✓ {len(anchors)} trust anchor(s) registered[/status.success]")
    return anchors
