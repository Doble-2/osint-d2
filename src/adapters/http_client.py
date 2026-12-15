"""Wrapper de httpx.

Por qué un wrapper:
- Estandariza timeouts, headers, retries, logging y políticas de proxy/Tor.
- Facilita testeo: se puede sustituir por un stub/mocked client.
- Centraliza la configuración de proxy (ScrapingAnt) en un solo punto.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager, nullcontext
from typing import Any
from urllib.parse import urljoin

import httpx

from core.config import AppSettings
from core.services.url_guard import SSRFBlockedError, resolve_public_addresses

try:
    from bs4 import BeautifulSoup
except Exception:  # pragma: no cover
    BeautifulSoup = None  # type: ignore


MAX_BODY_BYTES = 5_000_000
MAX_REDIRECTS = 5
DEFAULT_TOTAL_TIMEOUT = 20.0


class ResponseLimitError(Exception):
    """The body cannot be read within the guarded request's limits."""


def http_scan_failure(status_code: int) -> str | None:
    """Classify an HTTP response before the scanner evaluates evidence."""
    if status_code in (404, 410):
        return "absent"
    if status_code in (401, 403, 407, 451):
        return "blocked"
    if status_code in (429, 503):
        return "limited"
    if not 200 <= status_code < 300:
        return "error"
    return None


def scan_exception_status(exc: Exception) -> str:
    if isinstance(exc, SSRFBlockedError):
        return "blocked"
    if isinstance(exc, ResponseLimitError):
        return "limited"
    return "error"


class _PinnedTransport(httpx.AsyncHTTPTransport):
    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        # HTTPX retains the logical origin while the transport dials a vetted IP.
        addresses = request.extensions.get("public_addresses")
        if not addresses:
            raise SSRFBlockedError("No validated addresses for request")
        for address in addresses:
            wire_request = httpx.Request(
                request.method,
                request.url.copy_with(host=address),
                headers=request.headers,
                stream=request.stream,
                extensions={**request.extensions, "sni_hostname": request.url.raw_host.decode("ascii")},
            )
            try:
                return await super().handle_async_request(wire_request)
            except httpx.ConnectError:
                if address == addresses[-1]:
                    raise
        raise AssertionError("No addresses to connect to")


# ---------------------------------------------------------------------------
# ScrapingAnt Proxy
# ---------------------------------------------------------------------------

_PROXY_ENDPOINTS: dict[str, str] = {
    "residential": "residential.scrapingant.com:8080",
    "datacenter": "datacenter.scrapingant.com:8080",
}

# Fallback for Web Scraping API Proxy Mode (when no username is provided).
_API_PROXY_ENDPOINT = "proxy.scrapingant.com:8080"


def _build_proxy_url(
    settings: AppSettings,
) -> tuple[str, tuple[str, str]] | tuple[None, None]:
    """Build a ScrapingAnt proxy URL from settings.

    Supports two modes:

    1. **Standalone proxies** (when ``proxy_username`` is set):
       ``http://residential.scrapingant.com:8080`` + auth tuple
    2. **API Proxy Mode** (fallback, when only ``proxy_api_key`` is set):
       ``http://proxy.scrapingant.com:8080`` + auth tuple

    Returns ``(base_url, (username, password))`` — credentials are **never**
    embedded in the URL string — or ``(None, None)`` when proxy is disabled.
    """
    mode = settings.effective_proxy_mode
    if not mode or not settings.proxy_api_key:
        return None, None

    if mode not in ("residential", "datacenter"):
        return None, None

    password = settings.proxy_api_key.get_secret_value()

    if settings.proxy_username:
        # ── Standalone residential/datacenter proxy product ──
        # Format: customer-USERNAME[-country-CC][-sessionid-ID]
        username = f"customer-{settings.proxy_username}"
        if settings.proxy_country:
            username += f"-country-{settings.proxy_country}"
        endpoint = _PROXY_ENDPOINTS[mode]
    else:
        # ── API Proxy Mode (legacy / no username) ──
        username = f"scrapingant&browser=false&proxy_type={mode}"
        if settings.proxy_country:
            username += f"&proxy_country={settings.proxy_country}"
        endpoint = _API_PROXY_ENDPOINT

    return f"http://{endpoint}", (username, password)


# ---------------------------------------------------------------------------
# Async HTTP Client Builder
# ---------------------------------------------------------------------------

def build_async_client(
    settings: AppSettings | None = None,
    *,
    extra_headers: dict[str, str] | None = None,
    guard_destinations: bool = False,
) -> httpx.AsyncClient:
    """Crea un ``httpx.AsyncClient`` con defaults seguros.

    Por qué un builder:
    - Centraliza timeouts/headers para que todas las fuentes se comporten igual.
    - Inyecta proxy ScrapingAnt de forma transparente si está configurado.

    Security: proxy credentials are passed via ``httpx.Proxy(auth=...)``
    instead of being embedded in the URL, so they never leak into exception
    messages, debug logs, or tracebacks.
    """

    settings = settings or AppSettings()
    headers: dict[str, str] = {
        "User-Agent": settings.user_agent,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
    if extra_headers:
        headers.update(extra_headers)

    proxy_base, proxy_auth = _build_proxy_url(settings)

    proxy = None
    if proxy_base and proxy_auth:
        proxy = httpx.Proxy(proxy_base, auth=proxy_auth)

    transport = None
    if guard_destinations and proxy is None:
        # The pool keys by IP, which may be shared by unrelated TLS origins.
        transport = _PinnedTransport(
            limits=httpx.Limits(max_keepalive_connections=0),
            trust_env=False,
        )
    return httpx.AsyncClient(
        timeout=httpx.Timeout(settings.http_timeout_seconds),
        follow_redirects=not guard_destinations,
        headers=headers,
        proxy=proxy,
        transport=transport,
        trust_env=not guard_destinations,
    )


async def get_limited(client: httpx.AsyncClient, url: str, **kwargs: Any) -> httpx.Response:
    """GET *url* keeping at most ``MAX_BODY_BYTES`` of the decoded body.

    For URLs chosen by third parties: ``client.get`` would load any size into memory.
    """
    body = bytearray()
    async with client.stream("GET", url, **kwargs) as resp:
        async for chunk in resp.aiter_bytes():
            body += chunk
            if len(body) >= MAX_BODY_BYTES:
                break
        # The body is already decoded, so these headers no longer describe it.
        headers = {k: v for k, v in resp.headers.items() if k.lower() not in ("content-encoding", "content-length", "transfer-encoding")}
        return httpx.Response(resp.status_code, headers=headers, content=bytes(body[:MAX_BODY_BYTES]), request=resp.request)


async def guarded_request(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    *,
    timeout: float = DEFAULT_TOTAL_TIMEOUT,
    max_body_bytes: int = MAX_BODY_BYTES,
    max_redirects: int = MAX_REDIRECTS,
    headers: dict[str, str] | None = None,
    content: str | None = None,
    throttle: Callable[[str], AbstractAsyncContextManager[None]] | None = None,
) -> httpx.Response:
    """Fetch a public URL under one deadline covering DNS, redirects and body.

    Build production clients with ``build_async_client(..., guard_destinations=True)``.
    Direct transports connect only to vetted IPs. An explicitly configured
    proxy resolves its own destination and must enforce public-only egress.
    Oversized or compressed bodies raise ResponseLimitError. The total deadline
    raises TimeoutError, and blocked destinations raise SSRFBlockedError.
    Non-success responses carry status and headers with an empty body.
    """
    method = method.upper()
    if method not in {"GET", "HEAD", "POST"}:
        raise ValueError("Unsupported method for guarded request")
    if max_body_bytes < 0 or max_redirects < 0:
        raise ValueError("Request limits must be non-negative")
    request_headers = httpx.Headers(headers)
    for name in ("host", "authorization", "proxy-authorization", "cookie", "content-length", "transfer-encoding"):
        request_headers.pop(name, None)
    request_headers["Accept-Encoding"] = "identity"

    async with asyncio.timeout(timeout):
        for hop in range(max_redirects + 1):
            async with throttle(url) if throttle else nullcontext():
                addresses = await asyncio.to_thread(resolve_public_addresses, url)
                async with client.stream(
                    method, url, headers=request_headers, content=content,
                    follow_redirects=False, auth=None, extensions={"public_addresses": addresses},
                ) as response:
                    if not response.has_redirect_location:
                        body = b""
                        if method != "HEAD" and response.is_success:
                            body = await _read_guarded_body(response, max_body_bytes)
                        headers_out = response.headers.copy()
                        for name in ("content-encoding", "content-length", "transfer-encoding"):
                            headers_out.pop(name, None)
                        return httpx.Response(
                            response.status_code, headers=headers_out, content=body, request=response.request,
                        )
                    if hop == max_redirects:
                        raise httpx.TooManyRedirects("Guarded redirect limit exceeded", request=response.request)

                    location = response.headers["location"]
                    if "\\" in location or any(ord(char) <= 32 or ord(char) == 127 for char in location):
                        raise ValueError("Invalid character in redirect URL")
                    next_url = response.url.join(location)
                    if response.url.scheme == "https" and next_url.scheme == "http":
                        raise SSRFBlockedError("HTTPS downgrade redirect is blocked")

                    if method == "POST" and response.status_code in (301, 302, 303):
                        method, content = "GET", None
                        request_headers.pop("content-type", None)
                    if (next_url.scheme, next_url.host, next_url.port) != (
                        response.url.scheme, response.url.host, response.url.port
                    ):
                        if method == "POST":
                            raise SSRFBlockedError("Cross-origin POST redirect is blocked")
                        request_headers = httpx.Headers({"Accept-Encoding": "identity"})
                    url = str(next_url)

    raise AssertionError("Redirect loop exhausted without a response")


async def guarded_get(client: httpx.AsyncClient, url: str, **kwargs: Any) -> httpx.Response:
    """GET shortcut for guarded_request with the same limits and exceptions."""
    return await guarded_request(client, "GET", url, **kwargs)


async def _read_guarded_body(response: httpx.Response, limit: int) -> bytes:
    # Reject unsolicited encoding before decoding to avoid unbounded expansion.
    if response.headers.get("content-encoding", "identity").lower().strip() != "identity":
        raise ResponseLimitError("Unexpected compressed response")
    length = response.headers.get("content-length", "")
    if length.isascii() and length.isdecimal() and (len(length) > 20 or int(length) > limit):
        raise ResponseLimitError("Response exceeds body limit")
    if response.is_stream_consumed:  # e.g. an in-memory transport
        if len(response.content) > limit:
            raise ResponseLimitError("Response exceeds body limit")
        return response.content
    body = bytearray()
    async for chunk in response.aiter_raw():
        if len(chunk) > limit - len(body):
            raise ResponseLimitError("Response exceeds body limit")
        body.extend(chunk)
    return bytes(body)


# ---------------------------------------------------------------------------
# HTML Metadata Extraction
# ---------------------------------------------------------------------------

def extract_html_metadata(*, html: str, base_url: str | None = None) -> dict[str, Any]:
    """Extrae metadata ligera de HTML.

    Requisitos:
    - ``beautifulsoup4`` instalado.

    Devuelve keys opcionales:
    - title
    - meta_description
    - og_image
    - emails           (list[str])
    - social_links     (list[dict] con {network, url, username})
    - external_links   (list[str])
    """

    if not html:
        return {}
    if BeautifulSoup is None:
        return {}

    soup = BeautifulSoup(html, "html.parser")

    title = None
    if soup.title and soup.title.string:
        title = soup.title.string.strip()

    meta_description = None
    tag = soup.find("meta", attrs={"name": "description"})
    if tag and tag.get("content"):
        meta_description = str(tag.get("content")).strip()

    og_image = None
    og = soup.find("meta", attrs={"property": "og:image"})
    if og and og.get("content"):
        og_image = str(og.get("content")).strip()
        if base_url:
            og_image = urljoin(base_url, og_image)

    # ── Extract emails from full page text ──
    import re as _re  # noqa: E402 — lazy import to keep top-level light
    page_text = soup.get_text(" ", strip=True) + " "
    # Also scan href="mailto:..." links.
    for a in soup.find_all("a", href=True):
        href = str(a["href"])
        if href.startswith("mailto:"):
            page_text += " " + href.replace("mailto:", "") + " "
    # Bounded and anchored: an unbounded pattern takes quadratic time on hostile pages.
    email_pattern = _re.compile(r"(?<![a-zA-Z0-9._%+\-])[a-zA-Z0-9._%+\-]{1,64}@[a-zA-Z0-9.\-]{1,255}\.[a-zA-Z]{2,24}")
    emails_found = sorted(set(email_pattern.findall(page_text)))

    # ── Extract social media links ──
    _SOCIAL_PATTERNS: dict[str, _re.Pattern[str]] = {
        "github": _re.compile(r"github\.com/([a-zA-Z0-9_\-]+)"),
        "gitlab": _re.compile(r"gitlab\.com/([a-zA-Z0-9_\-]+)"),
        "twitter": _re.compile(r"(?:twitter|x)\.com/([a-zA-Z0-9_]+)"),
        "linkedin": _re.compile(r"linkedin\.com/in/([a-zA-Z0-9_\-]+)"),
        "instagram": _re.compile(r"instagram\.com/([a-zA-Z0-9_.]+)"),
        "youtube": _re.compile(r"youtube\.com/(?:@|channel/|c/)([a-zA-Z0-9_\-]+)"),
        "tiktok": _re.compile(r"tiktok\.com/@([a-zA-Z0-9_.]+)"),
        "facebook": _re.compile(r"facebook\.com/([a-zA-Z0-9_.]+)"),
        "medium": _re.compile(r"medium\.com/@([a-zA-Z0-9_.\-]+)"),
        "dev.to": _re.compile(r"dev\.to/([a-zA-Z0-9_]+)"),
        "behance": _re.compile(r"behance\.net/([a-zA-Z0-9_\-]+)"),
        "dribbble": _re.compile(r"dribbble\.com/([a-zA-Z0-9_\-]+)"),
        "soundcloud": _re.compile(r"soundcloud\.com/([a-zA-Z0-9_\-]+)"),
        "twitch": _re.compile(r"twitch\.tv/([a-zA-Z0-9_]+)"),
        "telegram": _re.compile(r"t\.me/([a-zA-Z0-9_]+)"),
        "reddit": _re.compile(r"reddit\.com/(?:u|user)/([a-zA-Z0-9_\-]+)"),
        "keybase": _re.compile(r"keybase\.io/([a-zA-Z0-9_]+)"),
        "mastodon": _re.compile(r"(@[a-zA-Z0-9_]+@[a-zA-Z0-9.\-]+)"),
    }

    social_links: list[dict[str, str]] = []
    seen_socials: set[tuple[str, str]] = set()

    all_links = [str(a.get("href", "")) for a in soup.find_all("a", href=True)]
    full_html = html  # also scan raw HTML for social references

    for network, pattern in _SOCIAL_PATTERNS.items():
        for source in all_links + [full_html]:
            for match in pattern.finditer(source):
                username = match.group(1)
                if (network, username.lower()) in seen_socials:
                    continue
                seen_socials.add((network, username.lower()))
                # Reconstruct URL from match.
                url_match = match.group(0)
                if not url_match.startswith("http"):
                    url_match = f"https://{url_match}"
                social_links.append({
                    "network": network,
                    "url": url_match,
                    "username": username,
                })

    # ── Collect external links (up to 20) ──
    external_links: list[str] = []
    for a in soup.find_all("a", href=True):
        href = str(a["href"])
        if href.startswith("http") and len(external_links) < 20:
            external_links.append(href)

    out: dict[str, Any] = {}
    if title:
        out["title"] = title
    if meta_description:
        out["meta_description"] = meta_description
    if og_image:
        out["og_image"] = og_image
    if emails_found:
        out["emails"] = emails_found
    if social_links:
        out["social_links"] = social_links
    if external_links:
        out["external_links"] = external_links
    return out

