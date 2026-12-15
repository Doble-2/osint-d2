"""Enriquecimiento genérico de perfiles (HTML).

Se usa como fallback cuando:
- El scanner solo verificó existencia (200) pero no extrajo bio/avatar.
- Queremos aportar texto a IA sin depender de scrapers específicos.

Extrae (si existe):
- <title>
- meta[name=description]
- meta[property=og:image]
"""

from __future__ import annotations

import asyncio

from adapters.http_client import build_async_client, extract_html_metadata, guarded_get, scan_exception_status
from core.config import AppSettings
from core.domain.models import SocialProfile


async def enrich_profiles_from_html(
    *,
    profiles: list[SocialProfile],
    settings: AppSettings,
    max_concurrency: int = 20,
) -> None:
    sem = asyncio.Semaphore(max(1, max_concurrency))

    async with build_async_client(settings, guard_destinations=True) as client:

        async def enrich_one(p: SocialProfile) -> None:
            if not p.exists:
                return
            # Si ya tenemos bio o imagen, no insistimos.
            if p.bio or p.image_url:
                return

            # Solo HTTP(S)
            url = str(p.url)
            if not (url.startswith("http://") or url.startswith("https://")):
                return

            async with sem:
                try:
                    resp = await guarded_get(client, url, timeout=settings.http_timeout_seconds)
                    if not resp.is_success:
                        return

                    html = resp.text or ""
                    meta = await asyncio.to_thread(extract_html_metadata, html=html, base_url=str(resp.url))
                    if not meta:
                        return

                    # Guarda todo en metadata para trazabilidad
                    if isinstance(p.metadata, dict):
                        p.metadata = {**p.metadata, **meta}

                    if not p.bio:
                        md = meta.get("meta_description")
                        if isinstance(md, str) and md.strip():
                            p.bio = md.strip()

                    if not p.image_url:
                        og = meta.get("og_image")
                        if isinstance(og, str) and og.strip():
                            p.image_url = og.strip()
                except Exception as exc:
                    p.metadata = {**p.metadata, "enrichment_status": scan_exception_status(exc)}

        await asyncio.gather(*(enrich_one(p) for p in profiles))
