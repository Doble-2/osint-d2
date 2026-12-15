"""Scanner OSINT: X (Twitter).

Implementación mínima:
- Verifica existencia por HTTP status al perfil.

Nota:
- X puede aplicar bloqueos/anti-bot. Este módulo es un placeholder funcional;
  más adelante añadiremos backoff, headers específicos y/o técnicas de evasión.
"""

from __future__ import annotations

from typing import Any

from adapters.http_client import build_async_client, get_limited
from adapters.osint_sources.evidence import page_status
from core.config import AppSettings
from core.domain.models import SocialProfile
from core.interfaces.scanner import OSINTScanner


class XScanner(OSINTScanner):
    _base_url = "https://x.com"

    def __init__(self, settings: AppSettings | None = None) -> None:
        self._settings = settings or AppSettings()

    async def scan(self, username: str) -> SocialProfile:
        url = f"{self._base_url}/{username}"

        async with build_async_client(self._settings) as client:
            response = await get_limited(client, url)

        status = page_status(response, url, username)
        metadata: dict[str, Any] = {
            "status_code": response.status_code,
            "final_url": str(response.url),
            "scan_status": status,
        }

        return SocialProfile(
            url=str(response.url),
            username=username,
            network_name="x",
            exists=status == "found",
            metadata=metadata,
        )
