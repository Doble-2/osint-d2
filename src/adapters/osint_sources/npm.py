"""Scanner OSINT: npm.

Consulta el registro público JSON de npm (`registry.npmjs.org/-/v1/search`)
para detectar mantenedores reales sin chocar con el bloqueo Cloudflare de
`www.npmjs.com/~<username>` y extraer correo público y paquetes mantenidos.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from adapters.http_client import build_async_client, http_scan_failure
from core.config import AppSettings
from core.domain.models import SocialProfile
from core.interfaces.scanner import OSINTScanner


class NpmScanner(OSINTScanner):
    _base_url = "https://www.npmjs.com"
    _registry_url = "https://registry.npmjs.org/-/v1/search"

    def __init__(self, settings: AppSettings | None = None) -> None:
        self._settings = settings or AppSettings()

    async def scan(self, username: str) -> SocialProfile:
        profile_url = f"{self._base_url}/~{username}"
        api_url = f"{self._registry_url}?text=maintainer:{quote(username, safe='')}&size=5"

        async with build_async_client(
            self._settings,
            extra_headers={"Accept": "application/json"},
        ) as client:
            response = await client.get(api_url)

        metadata: dict[str, Any] = {
            "status_code": response.status_code,
            "final_url": profile_url,
            "source": "npm_registry_api",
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
                data = {}
            objects = data.get("objects") if isinstance(data, dict) else None
            total = int(data.get("total", 0)) if isinstance(data, dict) else 0
            matched_maintainer: dict[str, Any] | None = None
            packages: list[str] = []

            if isinstance(objects, list):
                target_cf = username.casefold()
                for item in objects:
                    pkg = item.get("package") if isinstance(item, dict) else None
                    if not isinstance(pkg, dict):
                        continue
                    maintainers = pkg.get("maintainers") or []
                    is_match = False
                    for m in maintainers:
                        if isinstance(m, dict) and str(m.get("username", "")).casefold() == target_cf:
                            is_match = True
                            if matched_maintainer is None:
                                matched_maintainer = m
                            break
                    if is_match and isinstance(pkg.get("name"), str):
                        packages.append(pkg["name"])

            if matched_maintainer is not None:
                exists = True
                metadata["scan_status"] = "found"
                metadata["package_count"] = total or len(packages)
                if packages:
                    metadata["packages"] = packages[:5]
                    bio = f"npm maintainer ({metadata['package_count']} packages): {', '.join(packages[:4])}"
                email = matched_maintainer.get("email")
                if isinstance(email, str) and "@" in email:
                    metadata["email"] = email.strip()
            else:
                metadata["scan_status"] = "absent"

        return SocialProfile(
            url=profile_url,
            username=username,
            network_name="npm",
            exists=exists,
            metadata=metadata,
            bio=bio,
        )
