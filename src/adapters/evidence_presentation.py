"""Canonical evidence presentation contract for UNSEEN / ARCTIC.

Maps real backend states (operational scan status, epistemological identity
attribution, and AI confidence provenance) to explicit text labels and semantic
style keys. Never elevates certainty by color alone or invents metadata.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from core.domain.models import AnalysisReport, SocialProfile


@dataclass(frozen=True)
class EvidencePresentation:
    """Explicitly separated operational and epistemological labels for a profile."""

    operational_code: str
    operational_label: str
    operational_style: str
    epistemic_code: str
    epistemic_label: str
    epistemic_style: str


def present_profile_evidence(profile: SocialProfile) -> EvidencePresentation:
    """Map a SocialProfile's real backend metadata to presentation states."""
    md: dict[str, Any] = profile.metadata if isinstance(profile.metadata, dict) else {}
    err = md.get("error") if isinstance(md.get("error"), str) else ""
    scan_status = str(md.get("scan_status") or "").strip().lower()
    identity_status = str(md.get("identity_status") or "").strip().lower()
    trust_discarded = bool(md.get("trust_discarded"))

    if err or scan_status in {"error"}:
        op_code, op_label, op_style = "ERR", "Error", "evidence.error"
    elif scan_status in {"blocked", "limited", "rate_limited"}:
        op_code, op_label, op_style = "LIM", "Blocked / Limited", "evidence.candidate"
    elif scan_status == "unverified" and not profile.exists:
        op_code, op_label, op_style = "UNV", "Unverified", "evidence.unknown"
    elif profile.exists or trust_discarded:
        # Filtering clears exists only after observing the account.
        op_code, op_label, op_style = "OBS", "Observed", "evidence.observed"
    else:
        op_code, op_label, op_style = "ABS", "Absent", "evidence.absent"

    if trust_discarded:
        ep_code, ep_label, ep_style = "DISC", "Discarded", "evidence.contradictory"
    elif identity_status == "anchored":
        ep_code, ep_label, ep_style = "ANC", "Declared account", "evidence.anchored"
    elif identity_status == "corroborated":
        ep_code, ep_label, ep_style = "COR", "Corroborated", "evidence.corroborated"
    elif profile.exists:
        ep_code, ep_label, ep_style = "REV", "Candidate · unconfirmed", "evidence.candidate"
    else:
        ep_code, ep_label, ep_style = "N/A", "Not evaluated", "evidence.unknown"

    return EvidencePresentation(
        operational_code=op_code,
        operational_label=op_label,
        operational_style=op_style,
        epistemic_code=ep_code,
        epistemic_label=ep_label,
        epistemic_style=ep_style,
    )


def format_confidence_provenance(report: AnalysisReport | None) -> str:
    """Format confidence strictly with its provenance (heuristic vs model estimate)."""
    if report is None or report.confidence is None:
        return "Not evaluated"
    pct = round(float(report.confidence) * 100)
    source = "heuristic score" if (report.model or "").lower() == "heuristic" else "model estimate"
    return f"{pct}% ({source})"
