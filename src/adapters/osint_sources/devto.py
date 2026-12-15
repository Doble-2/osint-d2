"""Scanner OSINT: dev.to.

Verifica existencia del perfil público y extrae metadatos estructurados
(nombre, bio, ubicación, email público, sitio web y enlaces GitHub/X) del HTML.
"""

from __future__ import annotations

import re
from typing import Any

from bs4 import BeautifulSoup

from adapters.http_client import build_async_client, http_scan_failure
from core.config import AppSettings
from core.domain.models import SocialProfile
from core.interfaces.scanner import OSINTScanner


class DevToScanner(OSINTScanner):
    _base_url = "https://dev.to"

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
            exists = True
            metadata["scan_status"] = "found"
            html = getattr(response, "text", "") or ""
            if isinstance(html, str) and html.strip():
                soup = BeautifulSoup(html, "html.parser")
                h1 = soup.select_one("h1.crayons-title") or soup.select_one("h1")
                if h1:
                    name = h1.get_text(" ", strip=True)
                    if name and name.casefold() != "dev community":
                        metadata["name"] = name

                bio_el = soup.select_one(".profile-header__bio")
                if bio_el:
                    bio_txt = bio_el.get_text(" ", strip=True)
                    if bio_txt:
                        bio = bio_txt
                if not bio:
                    meta_desc = soup.select_one('meta[name="description"]')
                    if meta_desc and isinstance(meta_desc.get("content"), str) and meta_desc["content"].strip():
                        bio = meta_desc["content"].strip()

                og_img = soup.select_one('meta[property="og:image"]')
                if og_img and isinstance(og_img.get("content"), str) and og_img["content"].strip():
                    image_url = og_img["content"].strip()

                gh_link = soup.select_one('.profile-header__meta a[href*="github.com/"]')
                if gh_link and isinstance(gh_link.get("href"), str):
                    m = re.search(r"github\.com/([A-Za-z0-9-]+)(?:[/?#]|$)", gh_link["href"])
                    if m:
                        metadata["github_username"] = m.group(1)

                tw_link = soup.select_one(
                    '.profile-header__meta a[href*="twitter.com/"], '
                    '.profile-header__meta a[href*="x.com/"]'
                )
                if tw_link and isinstance(tw_link.get("href"), str):
                    m = re.search(r"(?:twitter\.com|x\.com)/([A-Za-z0-9_]{1,15})(?:[/?#]|$)", tw_link["href"])
                    if m:
                        metadata["twitter_username"] = m.group(1)

                for item in soup.select(".profile-header__meta__item"):
                    txt = item.get_text(" ", strip=True)
                    if txt.startswith("Location ") and len(txt) > 9:
                        metadata["location"] = txt[9:].strip()
                    elif txt.startswith("Email address ") and "@" in txt:
                        metadata["email"] = txt[14:].strip()
                    elif txt.startswith("Personal website "):
                        site_a = item.select_one("a[href]")
                        site = site_a["href"].strip() if site_a and isinstance(site_a.get("href"), str) else txt[17:].strip()
                        if site:
                            metadata["website"] = site

        return SocialProfile(
            url=str(response.url),
            username=username,
            network_name="devto",
            exists=exists,
            metadata=metadata,
            bio=bio,
            image_url=image_url,
        )
