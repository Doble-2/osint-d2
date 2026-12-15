"""Scanner OSINT: Docker Hub.

Consulta el endpoint público `hub.docker.com/v2/users/<username>/`.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from adapters.http_client import build_async_client, http_scan_failure
from core.config import AppSettings
from core.domain.models import SocialProfile
from core.interfaces.scanner import OSINTScanner


class DockerHubScanner(OSINTScanner):
    _base_url = "https://hub.docker.com"

    def __init__(self, settings: AppSettings | None = None) -> None:
        self._settings = settings or AppSettings()

    async def scan(self, username: str) -> SocialProfile:
        profile_url = f"{self._base_url}/u/{username}"
        api_url = f"{self._base_url}/v2/users/{quote(username, safe='')}/"

        async with build_async_client(
            self._settings,
            extra_headers={"Accept": "application/json"},
        ) as client:
            response = await client.get(api_url)

        metadata: dict[str, Any] = {
            "status_code": response.status_code,
            "final_url": profile_url,
            "source": "dockerhub_api",
        }
        exists = False
        image_url = None

        failure = http_scan_failure(response.status_code)
        if failure is not None:
            metadata["scan_status"] = failure
        else:
            try:
                data = response.json()
            except Exception:
                data = {}

            if isinstance(data, dict) and isinstance(data.get("username"), str):
                exists = True
                metadata["scan_status"] = "found"
                if isinstance(data.get("full_name"), str) and data["full_name"].strip():
                    metadata["name"] = data["full_name"].strip()
                if isinstance(data.get("location"), str) and data["location"].strip():
                    metadata["location"] = data["location"].strip()
                if isinstance(data.get("company"), str) and data["company"].strip():
                    metadata["company"] = data["company"].strip()
                if isinstance(data.get("profile_url"), str) and data["profile_url"].strip():
                    metadata["website"] = data["profile_url"].strip()
                if isinstance(data.get("date_joined"), str) and data["date_joined"].strip():
                    metadata["created_at"] = data["date_joined"].strip()
                if isinstance(data.get("gravatar_url"), str) and data["gravatar_url"].strip():
                    image_url = data["gravatar_url"].strip()
            else:
                metadata["scan_status"] = "absent"

        return SocialProfile(
            url=profile_url,
            username=username,
            network_name="dockerhub",
            exists=exists,
            metadata=metadata,
            image_url=image_url,
        )
