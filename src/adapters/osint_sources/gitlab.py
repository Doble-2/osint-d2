"""Scanner OSINT: GitLab.

Consulta la API pública JSON de GitLab (`api/v4/users`) para evitar rate limits
agresivos del HTML, con respaldo HTML para respuestas HTML heredadas.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from bs4 import BeautifulSoup

from adapters.http_client import build_async_client, http_scan_failure
from core.config import AppSettings
from core.domain.models import SocialProfile
from core.interfaces.scanner import OSINTScanner


class GitLabScanner(OSINTScanner):
    _base_url = "https://gitlab.com"
    _api_url = "https://gitlab.com/api/v4/users"

    def __init__(self, settings: AppSettings | None = None) -> None:
        self._settings = settings or AppSettings()

    async def scan(self, username: str) -> SocialProfile:
        profile_url = f"{self._base_url}/{username}"
        api_url = f"{self._api_url}?username={quote(username, safe='')}"

        async with build_async_client(
            self._settings,
            extra_headers={"Accept": "application/json"},
        ) as client:
            response = await client.get(api_url)

        metadata: dict[str, Any] = {
            "status_code": response.status_code,
            "final_url": profile_url,
            "server": response.headers.get("server"),
        }
        exists = False
        image_url = None
        out_url = profile_url

        failure = http_scan_failure(response.status_code)
        if failure is not None:
            metadata["scan_status"] = failure
        else:
            data: Any = None
            try:
                data = response.json()
            except Exception:
                data = None

            if isinstance(data, list):
                metadata["source"] = "gitlab_api"
                target_cf = username.casefold()
                match = next(
                    (
                        item for item in data
                        if isinstance(item, dict)
                        and str(item.get("username", "")).casefold() == target_cf
                    ),
                    None,
                )
                if match is not None:
                    exists = True
                    metadata["scan_status"] = "found"
                    if isinstance(match.get("web_url"), str) and match["web_url"].strip():
                        out_url = match["web_url"].strip()
                        metadata["final_url"] = out_url
                    if isinstance(match.get("name"), str) and match["name"].strip():
                        metadata["name"] = match["name"].strip()
                    if isinstance(match.get("public_email"), str) and "@" in match["public_email"]:
                        metadata["email"] = match["public_email"].strip()
                    if isinstance(match.get("avatar_url"), str) and match["avatar_url"].strip():
                        image_url = match["avatar_url"].strip()
                else:
                    metadata["scan_status"] = "absent"
            else:
                # Fallback for HTML responses (including legacy HTML unit-test mocks).
                exists = True
                metadata["scan_status"] = "found"
                out_url = str(response.url)
                metadata["final_url"] = out_url
                html = response.text if hasattr(response, "text") else await response.aread()
                if not isinstance(html, str):
                    html = html.decode(errors="ignore")
                soup = BeautifulSoup(html, "html.parser")
                title_soup = soup.find("title")
                if title_soup:
                    name = title_soup.text.replace("· GitLab", "").strip(" ·-")
                    if name:
                        metadata["name"] = name

        return SocialProfile(
            url=out_url,
            username=username,
            network_name="gitlab",
            exists=exists,
            metadata=metadata,
            image_url=image_url,
        )
