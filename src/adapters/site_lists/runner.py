"""Run data-driven username and email checks with bounded concurrency."""

from __future__ import annotations

import logging
from collections import Counter

from adapters.http_client import build_async_client, extract_html_metadata, scan_exception_status
from adapters.osint_sources.evidence import page_status
from adapters.rate_limiter import DomainRateLimiter, bounded_checks, request_with_retry
from adapters.site_lists.models import EmailSite, UsernameSite
from adapters.site_lists.operations import apply_input_operation
from core.config import AppSettings
from core.domain.models import SocialProfile

logger = logging.getLogger(__name__)


def _slug(name: str) -> str:
    slug = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in name.strip().lower())
    return slug.strip("-")[:60] or "site"


async def _run_sites(
    *,
    values: list[str],
    sites: list[UsernameSite] | list[EmailSite],
    settings: AppSettings,
    max_concurrency: int,
    categories: set[str] | None,
    no_nsfw: bool,
    status_counts: dict[str, int] | None,
) -> tuple[list[SocialProfile], int]:
    rate_limiter = DomainRateLimiter(
        per_domain_concurrency=settings.per_domain_concurrency,
        delay_ms=settings.request_delay_ms,
        jitter_ms=settings.request_jitter_ms,
        retry_max_attempts=settings.retry_max_attempts,
    )
    filtered = []
    for site in sites:
        category = site.cat.lower() if site.cat else None
        if category and ((no_nsfw and "nsfw" in category) or (categories and category not in categories)):
            continue
        filtered.append(site)

    found: list[SocialProfile] = []
    counts: Counter[str] = Counter()
    async with build_async_client(settings, guard_destinations=True) as client:

        async def check(site: UsernameSite | EmailSite, value: str) -> tuple[str, SocialProfile | None]:
            is_email = isinstance(site, EmailSite)
            operation = site.input_operation if is_email else None
            account = apply_input_operation(value, operation)
            url = site.uri_check.replace("{account}", account)
            data = site.data.replace("{account}", account) if is_email and site.data else None
            try:
                response = await request_with_retry(
                    client, (site.method or "GET") if is_email else "GET", url, rate_limiter,
                    headers=site.headers if is_email else None, content=data, timeout=settings.http_timeout_seconds,
                )
                status = page_status(response, url, account)
                if status in {"found", "unverified"} and (
                    response.status_code == site.m_code or (site.m_string and site.m_string in response.text)
                ):
                    return "absent", None
                if status != "found":
                    return status, None
                if response.status_code != site.e_code or site.e_string not in response.text:
                    return "unverified", None

                final_url = str(response.url)
                html_meta = extract_html_metadata(html=response.text, base_url=final_url)
                profile = SocialProfile(
                    url=final_url,
                    username=value,
                    network_name=_slug(site.name),
                    exists=True,
                    metadata={
                        "status_code": response.status_code,
                        "final_url": final_url,
                        "category": site.cat,
                        "source": "email_site_list" if is_email else "site_list",
                        "site_name": site.name,
                        "scan_status": "found",
                        **({"input_operation": operation} if is_email else {}),
                        **html_meta,
                    },
                    bio=html_meta.get("meta_description"),
                    image_url=html_meta.get("og_image"),
                )
                return "found", profile
            except Exception as exc:
                logger.debug("Site-list check failed on %s (%s)", site.name, type(exc).__name__)
                return scan_exception_status(exc), None

        checks = (check(site, value) for site in filtered for value in values)
        async for status, profile in bounded_checks(checks, max_concurrency):
            counts[status] += 1
            if profile is not None:
                found.append(profile)

    if status_counts is not None:
        for status, count in counts.items():
            status_counts[status] = status_counts.get(status, 0) + count
    error_count = sum(counts[state] for state in ("blocked", "limited", "error", "unverified"))
    if error_count:
        logger.info("Site-list scan outcomes: %s", dict(counts))
    return found, error_count


async def run_username_sites(
    *,
    usernames: list[str],
    sites: list[UsernameSite],
    settings: AppSettings,
    max_concurrency: int,
    categories: set[str] | None,
    no_nsfw: bool,
    status_counts: dict[str, int] | None = None,
) -> tuple[list[SocialProfile], int]:
    """Return confirmed username profiles and the number of inconclusive checks."""
    return await _run_sites(
        values=usernames, sites=sites, settings=settings, max_concurrency=max_concurrency,
        categories=categories, no_nsfw=no_nsfw, status_counts=status_counts,
    )


async def run_email_sites(
    *,
    emails: list[str],
    sites: list[EmailSite],
    settings: AppSettings,
    max_concurrency: int,
    categories: set[str] | None,
    no_nsfw: bool,
    status_counts: dict[str, int] | None = None,
) -> tuple[list[SocialProfile], int]:
    """Return confirmed email profiles and the number of inconclusive checks."""
    return await _run_sites(
        values=emails, sites=sites, settings=settings, max_concurrency=max_concurrency,
        categories=categories, no_nsfw=no_nsfw, status_counts=status_counts,
    )
