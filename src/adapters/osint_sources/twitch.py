"""Scanner OSINT: Twitch.

Verifica la existencia de un canal público descartando el shell SPA genérico
que Twitch devuelve con HTTP 200 para canales inexistentes.
"""

from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup

from adapters.http_client import build_async_client, http_scan_failure
from core.config import AppSettings
from core.domain.models import SocialProfile
from core.interfaces.scanner import OSINTScanner


class TwitchScanner(OSINTScanner):
    _base_url = "https://www.twitch.tv"

    def __init__(self, settings: AppSettings | None = None) -> None:
        self._settings = settings or AppSettings()

    async def scan(self, username: str) -> SocialProfile:
        url = f"{self._base_url}/{username}"

        async with build_async_client(self._settings) as client:
            response = await client.get(url)

        metadata: dict[str, Any] = {
            "status_code": response.status_code,
            "final_url": str(response.url),
        }
        exists = False
        bio = None
        image_url = None

        failure = http_scan_failure(response.status_code)
        if failure is not None:
            metadata["scan_status"] = failure
        else:
            html = response.text if hasattr(response, "text") else await response.aread()
            if not isinstance(html, str):
                html = html.decode(errors="ignore")
            soup = BeautifulSoup(html, "html.parser")
            title_soup = soup.find("meta", {"property": "og:title"})
            desc_soup = soup.find("meta", {"name": "description"})
            has_ld_json = soup.find("script", {"type": "application/ld+json"}) is not None

            raw_title = (title_soup.get("content", "") if title_soup else "") or ""
            name = raw_title.replace("Twitch", "").strip(" ·-|")
            desc = (desc_soup.get("content", "") if desc_soup else "") or ""

            # Twitch returns HTTP 200 with og:title="Twitch" (no ld+json, no description)
            # for nonexistent channels. Require a channel-specific title plus structured/desc signal.
            if name and (has_ld_json or desc.strip()):
                exists = True
                metadata["name"] = name
                metadata["scan_status"] = "found"
                if desc.strip():
                    metadata["description"] = desc.strip()
                    bio = desc.strip()
                avatar_soup = soup.find("meta", {"property": "og:image"})
                if avatar_soup and isinstance(avatar_soup.get("content"), str):
                    avatar_url = avatar_soup.get("content")
                    metadata["avatar_url"] = avatar_url
                    image_url = avatar_url
            else:
                metadata["scan_status"] = "absent"

        return SocialProfile(
            url=str(response.url),
            username=username,
            network_name="twitch",
            exists=exists,
            metadata=metadata,
            bio=bio,
            image_url=image_url,
        )
