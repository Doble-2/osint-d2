"""Scanner OSINT: Bluesky.

Consulta el endpoint público `app.bsky.actor.getProfile` sin autenticación.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from adapters.http_client import build_async_client, http_scan_failure
from core.config import AppSettings
from core.domain.models import SocialProfile
from core.interfaces.scanner import OSINTScanner


class BlueskyScanner(OSINTScanner):
    _base_url = "https://bsky.app/profile"
    _api_url = "https://public.api.bsky.app/xrpc/app.bsky.actor.getProfile"

    def __init__(self, settings: AppSettings | None = None) -> None:
        self._settings = settings or AppSettings()

    async def scan(self, username: str) -> SocialProfile:
        actor = username if "." in username else f"{username}.bsky.social"
        profile_url = f"{self._base_url}/{actor}"
        api_url = f"{self._api_url}?actor={quote(actor, safe='')}"

        async with build_async_client(
            self._settings,
            extra_headers={"Accept": "application/json"},
        ) as client:
            response = await client.get(api_url)

        metadata: dict[str, Any] = {
            "status_code": response.status_code,
            "final_url": profile_url,
            "source": "bluesky_api",
        }
        exists = False
        bio = None
        image_url = None

        if response.status_code in (400, 404):
            metadata["scan_status"] = "absent"
        else:
            failure = http_scan_failure(response.status_code)
            if failure is not None:
                metadata["scan_status"] = failure
            else:
                try:
                    data = response.json()
                except Exception:
                    data = {}

                if isinstance(data, dict) and isinstance(data.get("handle"), str):
                    exists = True
                    metadata["scan_status"] = "found"
                    handle = data["handle"].strip()
                    profile_url = f"{self._base_url}/{handle}"
                    metadata["final_url"] = profile_url
                    metadata["handle"] = handle
                    if isinstance(data.get("displayName"), str) and data["displayName"].strip():
                        metadata["name"] = data["displayName"].strip()
                    if isinstance(data.get("description"), str) and data["description"].strip():
                        bio = data["description"].strip()
                    if isinstance(data.get("avatar"), str) and data["avatar"].strip():
                        image_url = data["avatar"].strip()
                    for src_key, dst_key in (
                        ("followersCount", "followers"),
                        ("followsCount", "following"),
                        ("postsCount", "posts_count"),
                    ):
                        val = data.get(src_key)
                        if isinstance(val, int):
                            metadata[dst_key] = val
                    if isinstance(data.get("createdAt"), str) and data["createdAt"].strip():
                        metadata["created_at"] = data["createdAt"].strip()
                else:
                    metadata["scan_status"] = "absent"

        return SocialProfile(
            url=profile_url,
            username=username,
            network_name="bluesky",
            exists=exists,
            metadata=metadata,
            bio=bio,
            image_url=image_url,
        )
