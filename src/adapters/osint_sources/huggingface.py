"""Scanner OSINT: Hugging Face.

Consulta el endpoint público `huggingface.co/api/users/<username>/overview`.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from adapters.http_client import build_async_client, http_scan_failure
from core.config import AppSettings
from core.domain.models import SocialProfile
from core.interfaces.scanner import OSINTScanner


class HuggingFaceScanner(OSINTScanner):
    _base_url = "https://huggingface.co"

    def __init__(self, settings: AppSettings | None = None) -> None:
        self._settings = settings or AppSettings()

    async def scan(self, username: str) -> SocialProfile:
        profile_url = f"{self._base_url}/{username}"
        api_url = f"{self._base_url}/api/users/{quote(username, safe='')}/overview"

        async with build_async_client(
            self._settings,
            extra_headers={"Accept": "application/json"},
        ) as client:
            response = await client.get(api_url)

        metadata: dict[str, Any] = {
            "status_code": response.status_code,
            "final_url": profile_url,
            "source": "huggingface_api",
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

            if isinstance(data, dict) and (
                data.get("user") is not None or data.get("_id") or data.get("fullname")
            ):
                exists = True
                metadata["scan_status"] = "found"
                if isinstance(data.get("fullname"), str) and data["fullname"].strip():
                    metadata["name"] = data["fullname"].strip()
                if isinstance(data.get("details"), str) and data["details"].strip():
                    bio = data["details"].strip()
                if isinstance(data.get("avatarUrl"), str) and data["avatarUrl"].strip():
                    image_url = data["avatarUrl"].strip()
                for src_key, dst_key in (
                    ("numFollowers", "followers"),
                    ("numModels", "models_count"),
                    ("numDatasets", "datasets_count"),
                    ("numSpaces", "spaces_count"),
                ):
                    val = data.get(src_key)
                    if isinstance(val, int):
                        metadata[dst_key] = val
            else:
                metadata["scan_status"] = "absent"

        return SocialProfile(
            url=profile_url,
            username=username,
            network_name="huggingface",
            exists=exists,
            metadata=metadata,
            bio=bio,
            image_url=image_url,
        )
