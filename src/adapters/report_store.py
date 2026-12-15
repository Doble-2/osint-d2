"""Finds and deletes saved dossiers, which hold personal data about third parties."""

from __future__ import annotations

import hashlib
import time
from uuid import uuid4
from pathlib import Path

from core.services.identity_pipeline import sanitize_target_for_filename

REPORTS_DIR = Path("reports")

_CASE_MARKER = ".osint-d2-target"
_ARTIFACT_ENDINGS = (
    ".pdf", ".html", ".json", ".canvas", "_graph.html", "_dossier.pdf", "_grafo.svg", "_grafo.png",
)


def _target_id(target: str) -> str:
    return hashlib.sha256(target.strip().encode("utf-8")).hexdigest()


def new_report_dir(target: str, *, reports_dir: Path = REPORTS_DIR) -> Path:
    """Reserve a private directory for one export, without claiming existing files."""
    managed = reports_dir / "osint-d2"
    managed.mkdir(mode=0o700, parents=True, exist_ok=True)
    if managed.is_symlink():
        raise OSError("The managed reports directory must not be a symlink.")
    folder = managed / f"{sanitize_target_for_filename(target)}_{uuid4().hex[:12]}"
    folder.mkdir(mode=0o700)
    (folder / _CASE_MARKER).write_text(_target_id(target), encoding="ascii")
    return folder


def find_reports(
    *,
    reports_dir: Path = REPORTS_DIR,
    target: str | None = None,
    older_than_days: int | None = None,
) -> list[Path]:
    """Return saved reports matching every given filter."""
    managed = reports_dir / "osint-d2"
    if managed.is_symlink() or not managed.is_dir():
        return []
    cutoff = None if older_than_days is None else time.time() - older_than_days * 86_400
    target_id = None if target is None else _target_id(target)
    matches = []
    for folder in managed.iterdir():
        if folder.is_symlink() or not folder.is_dir():
            continue
        marker = folder / _CASE_MARKER
        if marker.is_symlink() or not marker.is_file():
            continue
        try:
            owner = marker.read_text(encoding="ascii")
        except (FileNotFoundError, UnicodeError):
            continue
        if len(owner) != 64 or (target_id is not None and owner != target_id):
            continue
        stem, _, suffix = folder.name.rpartition("_")
        if len(suffix) != 12 or any(ch not in "0123456789abcdef" for ch in suffix):
            continue
        for ending in _ARTIFACT_ENDINGS:
            path = folder / f"{stem}{ending}"
            if not path.is_symlink() and path.is_file():
                try:
                    if cutoff is None or path.stat().st_mtime < cutoff:
                        matches.append(path)
                except FileNotFoundError:
                    continue
    return sorted(matches)


def purge_expired(retention_days: int | None, *, reports_dir: Path = REPORTS_DIR) -> int:
    """Delete reports past the retention period; no period means keep everything."""
    if retention_days is None:
        return 0
    expired = find_reports(reports_dir=reports_dir, older_than_days=retention_days)
    for path in expired:
        path.unlink(missing_ok=True)
    return len(expired)
