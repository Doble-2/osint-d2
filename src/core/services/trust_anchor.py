"""Compare account observations with identity anchors supplied by the caller.

A successful lookup establishes that a source found an account. Attribution
requires a declared anchor or corroborating evidence from the anchored sources.
"""

from __future__ import annotations

import hashlib
import logging
import re
import unicodedata
from dataclasses import dataclass, field

from core.domain.models import SocialProfile

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data types
# ---------------------------------------------------------------------------

@dataclass
class TrustAnchor:
    """A single user-declared source of truth."""
    network: str
    username: str

    @classmethod
    def parse(cls, raw: str) -> "TrustAnchor":
        """Parse ``network:username`` or ``email:user@domain`` string.

        Examples::

            TrustAnchor.parse("instagram:xjanelle")
            TrustAnchor.parse("github:doble-2")
            TrustAnchor.parse("email:janellerivera@gmail.com")
        """
        if ":" not in raw:
            raise ValueError(
                f"Invalid trust anchor '{raw}'. Expected format: network:username"
            )
        network, username = (part.strip() for part in raw.split(":", 1))
        if not network or not username or any(c.isspace() for c in network + username):
            raise ValueError("Expected format: network:username")
        if network.lower() == "email" and not re.fullmatch(r"[^@]+@[^@]+\.[^@]+", username):
            raise ValueError("Expected a complete email address after email:")
        return cls(network=network.lower(), username=username)

    @property
    def is_email(self) -> bool:
        return self.network == "email" and "@" in self.username


@dataclass
class ReferenceIdentity:
    """Identity signals extracted from trusted profiles."""
    names: set[str] = field(default_factory=set)
    bio_keywords: set[str] = field(default_factory=set)
    avatar_hashes: set[str] = field(default_factory=set)
    emails: set[str] = field(default_factory=set)
    locations: set[str] = field(default_factory=set)
    trusted_networks: dict[str, str] = field(default_factory=dict)
    trusted_accounts: set[tuple[str, str]] = field(default_factory=set)

    def is_empty(self) -> bool:
        return not any((
            self.names, self.bio_keywords, self.avatar_hashes, self.emails,
            self.locations, self.trusted_networks, self.trusted_accounts,
        ))


# ---------------------------------------------------------------------------
# Reference builder
# ---------------------------------------------------------------------------

def _normalize(text: str) -> str:
    """Normalize names without dropping letters from non-Latin scripts."""
    text = unicodedata.normalize("NFKD", text.casefold())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return " ".join(re.findall(r"[^\W_]+", text))


def _extract_keywords(text: str, *, min_len: int = 3) -> set[str]:
    """Extract meaningful keywords from a bio/description."""
    words = _normalize(text).split()
    # Filter out very short words and common stop words
    stop_words = {
        "the", "and", "for", "are", "but", "not", "you", "all",
        "can", "her", "was", "one", "our", "out", "has", "see",
        "from", "this", "that", "with", "have", "been", "more",
        "its", "also", "into", "will", "del", "las", "los", "una",
        "por", "con", "que", "para", "como", "est", "son",
    }
    return {w for w in words if len(w) >= min_len and w not in stop_words}


def _hash_image_url(url: str) -> str:
    """Create a stable hash of an image URL for comparison."""
    return hashlib.md5(url.encode()).hexdigest()[:12]


def _profile_name(profile: SocialProfile) -> str:
    for key in ("name", "display_name"):
        value = profile.metadata.get(key)
        if isinstance(value, str) and value.strip():
            return _normalize(value)
    return ""


def build_reference_from_profiles(
    profiles: list[SocialProfile],
    anchors: list[TrustAnchor],
) -> ReferenceIdentity:
    """Extract corroborating signals from accounts the user explicitly anchored."""
    ref = ReferenceIdentity(
        trusted_accounts={
            (a.network, a.username.casefold()) for a in anchors if not a.is_email
        },
        emails={a.username.casefold() for a in anchors if a.is_email},
    )
    for profile in profiles:
        key = (profile.network_name.casefold(), profile.username.casefold())
        if not profile.exists or key not in ref.trusted_accounts:
            continue

        ref.trusted_networks[key[0]] = profile.username
        if name := _profile_name(profile):
            ref.names.add(name)
        if profile.bio:
            ref.bio_keywords.update(_extract_keywords(profile.bio))
        if profile.image_url:
            ref.avatar_hashes.add(_hash_image_url(profile.image_url))
        email = profile.metadata.get("email")
        if isinstance(email, str) and "@" in email:
            ref.emails.add(email.strip().casefold())
        location = profile.metadata.get("location")
        if isinstance(location, str) and (normalized := _normalize(location)):
            ref.locations.add(normalized)
    return ref


@dataclass
class VerificationResult:
    """Attribution heuristic. Confidence indicates the evidence tier, not a probability."""
    verified: bool
    confidence: float
    reasons: list[str] = field(default_factory=list)


def verify_profile(
    profile: SocialProfile,
    reference: ReferenceIdentity,
) -> VerificationResult:
    """Require a declared account, a shared email, or a name plus corroboration."""
    if not profile.exists:
        return VerificationResult(False, 0.0, ["Account was not found"])
    network = profile.network_name.casefold()
    username = profile.username.casefold()
    if (
        (network, username) in reference.trusted_accounts
        or reference.trusted_networks.get(network, "").casefold() == username
    ):
        return VerificationResult(True, 1.0, ["Trust anchor"])

    # These sources report on an email address. Other networks need an explicit
    # public email field: a username that happens to look like an email is not it.
    email = profile.metadata.get("email")
    if network in {"hibp", "gravatar", "gravatar_profile", "openpgp_keys", "ubuntu_keyserver"}:
        email = profile.username
    if isinstance(email, str) and email.strip().casefold() in reference.emails:
        return VerificationResult(True, 0.5, ["Exact email match"])

    name = _profile_name(profile)
    if len(name.split()) < 2 or name not in reference.names:
        return VerificationResult(False, 0.0, ["No matching full name or email"])

    reasons = ["Full name match"]
    if profile.image_url and _hash_image_url(profile.image_url) in reference.avatar_hashes:
        reasons.append("Avatar URL match")
    location = profile.metadata.get("location")
    if isinstance(location, str) and _normalize(location) in reference.locations:
        reasons.append("Location match")
    if profile.bio and len(_extract_keywords(profile.bio) & reference.bio_keywords) >= 2:
        reasons.append("Shared bio terms")

    corroborated = len(reasons) > 1
    return VerificationResult(corroborated, 0.5 if corroborated else 0.0, reasons)


def filter_profiles_by_trust(
    profiles: list[SocialProfile],
    reference: ReferenceIdentity,
    *,
    remove: bool = False,
) -> list[SocialProfile]:
    """Filter/annotate profiles based on trust verification.

    Parameters
    ----------
    profiles:
        All scanned profiles.
    reference:
        Reference identity built from trust anchors.
    remove:
        If True, non-verified profiles with exists=True are set to
        exists=False.  If False, they are annotated but kept.

    Returns
    -------
    The (potentially modified) list of profiles.
    """
    if reference.is_empty():
        return profiles

    for p in profiles:
        if not p.exists:
            continue

        result = verify_profile(p, reference)

        # Annotate metadata
        if isinstance(p.metadata, dict):
            p.metadata["identity_status"] = (
                "anchored" if result.confidence == 1.0
                else "corroborated" if result.verified
                else "unconfirmed"
            )
            p.metadata["trust_verified"] = result.verified
            p.metadata["trust_confidence"] = result.confidence
            p.metadata["trust_reasons"] = result.reasons

        if not result.verified:
            logger.info(
                "Profile %s/%s has no corroborating identity evidence: %s",
                p.network_name, p.username,
                "; ".join(result.reasons),
            )
            if remove:
                p.exists = False
                if isinstance(p.metadata, dict):
                    p.metadata["trust_discarded"] = True

    return profiles
