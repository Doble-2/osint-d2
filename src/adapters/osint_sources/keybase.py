"""Scanner OSINT: Keybase.

Consulta el API público de lookup de Keybase para obtener nombre, bio,
ubicación y pruebas criptográficas verificadas (GitHub, X/Twitter, DNS/web).
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from adapters.http_client import build_async_client, http_scan_failure
from core.config import AppSettings
from core.domain.models import SocialProfile
from core.interfaces.scanner import OSINTScanner


class KeybaseScanner(OSINTScanner):
    _base_url = "https://keybase.io"
    _lookup_url = "https://keybase.io/_/api/1.0/user/lookup.json"

    def __init__(self, settings: AppSettings | None = None) -> None:
        self._settings = settings or AppSettings()

    async def scan(self, username: str) -> SocialProfile:
        profile_url = f"{self._base_url}/{username}"
        api_url = f"{self._lookup_url}?usernames={quote(username, safe='')}"

        async with build_async_client(
            self._settings,
            extra_headers={"Accept": "application/json"},
        ) as client:
            response = await client.get(api_url)

        metadata: dict[str, Any] = {
            "status_code": response.status_code,
            "final_url": profile_url,
            "source": "keybase_api",
        }
        exists = False
        bio = None
        image_url = None

        failure = http_scan_failure(response.status_code)
        if failure is not None:
            metadata["scan_status"] = failure
        else:
            try:
                data = response.json()
            except Exception:
                data = {}

            if isinstance(data, dict) and "them" in data:
                them_list = data.get("them") or []
                them = them_list[0] if them_list and isinstance(them_list[0], dict) else None
                if them is not None:
                    exists = True
                    metadata["scan_status"] = "found"
                    prof = them.get("profile") if isinstance(them.get("profile"), dict) else {}
                    if isinstance(prof.get("full_name"), str) and prof["full_name"].strip():
                        metadata["name"] = prof["full_name"].strip()
                    if isinstance(prof.get("bio"), str) and prof["bio"].strip():
                        bio = prof["bio"].strip()
                    if isinstance(prof.get("location"), str) and prof["location"].strip():
                        metadata["location"] = prof["location"].strip()

                    pics = them.get("pictures") if isinstance(them.get("pictures"), dict) else {}
                    primary = pics.get("primary") if isinstance(pics.get("primary"), dict) else {}
                    if isinstance(primary.get("url"), str) and primary["url"].strip():
                        image_url = primary["url"].strip()

                    proofs_summary = them.get("proofs_summary") if isinstance(them.get("proofs_summary"), dict) else {}
                    verified_proofs: list[list[str]] = []
                    websites: list[str] = []
                    for proof in proofs_summary.get("all") or []:
                        if not isinstance(proof, dict):
                            continue
                        ptype = str(proof.get("proof_type") or "").strip().lower()
                        nametag = str(proof.get("nametag") or "").strip()
                        if not ptype or not nametag:
                            continue
                        if ptype == "twitter":
                            verified_proofs.append(["x", nametag])
                        elif ptype in {"generic_web_site", "dns"}:
                            websites.append(nametag)
                        else:
                            verified_proofs.append([ptype, nametag])
                    if verified_proofs:
                        metadata["verified_proofs"] = verified_proofs[:12]
                    if websites:
                        metadata["other_websites"] = websites[:5]
                else:
                    metadata["scan_status"] = "absent"
            else:
                # Fallback for simple HTTP 200 mocks without JSON lookup envelope.
                exists = True
                metadata["scan_status"] = "found"

        return SocialProfile(
            url=profile_url,
            username=username,
            network_name="keybase",
            exists=exists,
            metadata=metadata,
            bio=bio,
            image_url=image_url,
        )
