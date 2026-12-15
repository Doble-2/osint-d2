"""Scanner OSINT: Hacker News.

Consulta la API pública Firebase de Hacker News (`v0/user/<id>.json`).
"""

from __future__ import annotations

from datetime import datetime, timezone
import html
import re
from typing import Any
from urllib.parse import quote

from bs4 import BeautifulSoup

from adapters.http_client import build_async_client, http_scan_failure
from core.config import AppSettings
from core.domain.models import SocialProfile
from core.interfaces.scanner import OSINTScanner

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_URL_RE = re.compile(r"https?://[^\s<>\"')]+")


class HackerNewsScanner(OSINTScanner):
    _base_url = "https://news.ycombinator.com/user"
    _api_url = "https://hacker-news.firebaseio.com/v0/user"

    def __init__(self, settings: AppSettings | None = None) -> None:
        self._settings = settings or AppSettings()

    async def scan(self, username: str) -> SocialProfile:
        profile_url = f"{self._base_url}?id={quote(username, safe='')}"
        api_url = f"{self._api_url}/{quote(username, safe='')}.json"

        async with build_async_client(
            self._settings,
            extra_headers={"Accept": "application/json"},
        ) as client:
            response = await client.get(api_url)

        metadata: dict[str, Any] = {
            "status_code": response.status_code,
            "final_url": profile_url,
            "source": "hackernews_api",
        }
        exists = False
        bio = None

        failure = http_scan_failure(response.status_code)
        if failure is not None:
            metadata["scan_status"] = failure
        else:
            try:
                data = response.json()
            except Exception:
                data = None

            if isinstance(data, dict) and isinstance(data.get("id"), str):
                exists = True
                metadata["scan_status"] = "found"
                if isinstance(data.get("karma"), int):
                    metadata["karma"] = data["karma"]
                submitted = data.get("submitted")
                if isinstance(submitted, list):
                    metadata["submitted_count"] = len(submitted)
                created = data.get("created")
                if isinstance(created, (int, float)):
                    metadata["created_at"] = datetime.fromtimestamp(
                        float(created), tz=timezone.utc
                    ).isoformat()

                about = data.get("about")
                if isinstance(about, str) and about.strip():
                    clean_bio = BeautifulSoup(html.unescape(about), "html.parser").get_text(" ", strip=True)
                    if clean_bio:
                        bio = clean_bio
                        email_m = _EMAIL_RE.search(clean_bio)
                        if email_m:
                            metadata["email"] = email_m.group(0)
                        urls = _URL_RE.findall(clean_bio)
                        if urls:
                            metadata["other_websites"] = list(dict.fromkeys(urls))[:5]
            else:
                metadata["scan_status"] = "absent"

        return SocialProfile(
            url=profile_url,
            username=username,
            network_name="hackernews",
            exists=exists,
            metadata=metadata,
            bio=bio,
        )
