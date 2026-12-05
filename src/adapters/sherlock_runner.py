"""Runner para el manifest de Sherlock (400+ sitios).

- Descarga/carga del manifest: `core.resources_loader.load_sherlock_data()`.
- Este runner ejecuta checks concurrentes y devuelve SOLO hallazgos (FOUND).

Soporta un subset práctico de `errorType`:
- status_code
- message
- response_url

Nota: el manifest real tiene muchos detalles; este es un MVP conservador.
"""

from __future__ import annotations

import logging
from typing import Any
from collections import Counter
from collections.abc import Callable

from adapters.http_client import build_async_client, extract_html_metadata, scan_exception_status
from adapters.osint_sources.evidence import page_status
from adapters.rate_limiter import (
    DomainRateLimiter,
    bounded_checks,
    request_with_retry,
)
from core.config import AppSettings
from core.domain.models import SocialProfile

logger = logging.getLogger(__name__)


def _slug(name: str) -> str:
    out = []
    for ch in name.strip().lower():
        if ch.isalnum():
            out.append(ch)
        elif ch in ("-", "_"):
            out.append(ch)
        else:
            out.append("-")
    s = "".join(out).strip("-")
    return (s[:60] or "site")


def _is_nsfw(info: dict[str, Any]) -> bool:
    v = info.get("isNSFW")
    return bool(v)


def _interpolate(url_template: str, username: str) -> str:
    if "{}" in url_template:
        return url_template.replace("{}", username)
    try:
        return url_template.format(username)
    except Exception:
        return url_template


def _contains_any(text: str, needle: Any) -> bool:
    if not needle:
        return False
    if isinstance(needle, str):
        return needle in text
    if isinstance(needle, list):
        return any(isinstance(n, str) and n in text for n in needle)
    return False


async def run_sherlock_username(
    *,
    usernames: list[str],
    manifest: dict[str, Any],
    settings: AppSettings,
    max_concurrency: int,
    no_nsfw: bool,
    progress_callback: Callable[[int, int, str], None] | None = None,
    status_counts: dict[str, int] | None = None,
) -> tuple[list[SocialProfile], int]:
    """Return confirmed hits and the number of inconclusive checks."""

    # Rate limiter por dominio
    rate_limiter = DomainRateLimiter(
        per_domain_concurrency=settings.per_domain_concurrency,
        delay_ms=settings.request_delay_ms,
        jitter_ms=settings.request_jitter_ms,
        retry_max_attempts=settings.retry_max_attempts,
    )

    # Manifest es dict: site_name -> info
    items: list[tuple[str, dict[str, Any]]] = []

    for site_name, info in manifest.items():
        if site_name == "$schema":
            continue
        if not isinstance(info, dict):
            continue
        if no_nsfw and _is_nsfw(info):
            continue
        items.append((site_name, info))
    total = len(items) * len(usernames)
    if progress_callback:
        # Primer tick: permite inicializar la UI.
        try:
            progress_callback(0, total, "")
        except Exception:
            pass

    found: list[SocialProfile] = []
    counts: Counter[str] = Counter()
    async with build_async_client(settings, guard_destinations=True) as client:

        async def check(site_name: str, info: dict[str, Any], username: str) -> tuple[str, str, SocialProfile | None]:
            label = f"sherlock:{site_name}:{username}"
            url_t = info.get("url")
            if not isinstance(url_t, str) or not url_t:
                return label, "error", None
            url = _interpolate(url_t, username)
            error_types = info.get("errorType")
            if isinstance(error_types, str):
                error_types = [error_types]
            elif not isinstance(error_types, list):
                error_types = []
            error_codes = info.get("errorCode")
            if isinstance(error_codes, int):
                error_codes = [error_codes]
            elif not isinstance(error_codes, list):
                error_codes = []

            headers = info.get("headers") if isinstance(info.get("headers"), dict) else None
            method = info.get("request_method") or "GET"
            try:
                response = await request_with_retry(
                    client, method, url, rate_limiter, headers=headers,
                    timeout=settings.http_timeout_seconds,
                )
                status = page_status(response, url, username)
                if status in {"found", "unverified"} and (
                    ("status_code" in error_types and response.status_code in error_codes)
                    or ("message" in error_types and _contains_any(response.text, info.get("errorMsg")))
                ):
                    status = "absent"
                if status != "found":
                    return label, status, None

                final_url = str(response.url)
                html_meta = extract_html_metadata(html=response.text, base_url=final_url)
                profile = SocialProfile(
                    url=final_url,
                    username=username,
                    network_name=_slug(site_name),
                    exists=True,
                    metadata={
                        "source": "sherlock",
                        "site_name": site_name,
                        "url_main": info.get("urlMain"),
                        "errorType": error_types,
                        "status_code": response.status_code,
                        "final_url": final_url,
                        "scan_status": status,
                        **html_meta,
                    },
                    bio=html_meta.get("meta_description"),
                    image_url=html_meta.get("og_image"),
                )
                return label, status, profile
            except Exception as exc:
                logger.debug("Sherlock check failed on %s (%s)", site_name, type(exc).__name__)
                return label, scan_exception_status(exc), None

        checks = (check(name, info, username) for name, info in items for username in usernames)
        completed = 0
        async for label, status, profile in bounded_checks(checks, max_concurrency):
            counts[status] += 1
            if profile is not None:
                found.append(profile)
            completed += 1
            if progress_callback:
                try:
                    progress_callback(completed, total, label)
                except Exception:
                    pass

    if status_counts is not None:
        for status, count in counts.items():
            status_counts[status] = status_counts.get(status, 0) + count
    error_count = sum(counts[state] for state in ("blocked", "limited", "error", "unverified"))
    if error_count:
        logger.info("Sherlock scan outcomes: %s", dict(counts))
    return found, error_count
