"""SSRF protection for agent-controlled URL fetching.

Blocks requests to private/internal networks, loopback addresses,
link-local ranges, and known cloud IMDS endpoints to prevent
Server-Side Request Forgery when the LLM is influenced by
attacker-controlled profile data (e.g. a GitHub bio containing
``http://169.254.169.254/latest/meta-data/``).

See: https://github.com/Doble-2/osint-d2/issues/25
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

# ── Blocked hostnames (case-insensitive) ──────────────────────────────────

_BLOCKED_HOSTS: frozenset[str] = frozenset({
    "localhost",
    "0.0.0.0",
    # Cloud IMDS endpoints
    "metadata.google.internal",         # GCP
    "metadata.goog",                    # GCP alternative
    "169.254.169.254",                  # AWS / Azure / most clouds
    "metadata.azure.com",              # Azure
})

# ── Private / reserved IP ranges ──────────────────────────────────────────

_PRIVATE_RANGES: tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...] = (
    ipaddress.ip_network("0.0.0.0/8"),        # "this" network
    ipaddress.ip_network("10.0.0.0/8"),       # RFC 1918
    ipaddress.ip_network("100.64.0.0/10"),    # carrier-grade NAT
    ipaddress.ip_network("127.0.0.0/8"),      # loopback
    ipaddress.ip_network("169.254.0.0/16"),   # link-local / IMDS
    ipaddress.ip_network("172.16.0.0/12"),    # RFC 1918
    ipaddress.ip_network("192.0.0.0/24"),     # IETF protocol assignments
    ipaddress.ip_network("192.168.0.0/16"),   # RFC 1918
    ipaddress.ip_network("198.18.0.0/15"),    # benchmarking
    # IPv6
    ipaddress.ip_network("::1/128"),          # loopback
    ipaddress.ip_network("fc00::/7"),         # unique local
    ipaddress.ip_network("fe80::/10"),        # link-local
)

_NAT64_RANGE = ipaddress.ip_network("64:ff9b::/96")


def _is_private_ip(host: str) -> bool:
    """Return True if *host* is a literal IP in a private/reserved range."""
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False

    # IPv6 can embed an IPv4 target: ::ffff:127.0.0.1, 2002:7f00:1::, 64:ff9b::7f00:1
    if isinstance(addr, ipaddress.IPv6Address):
        embedded = addr.ipv4_mapped or addr.sixtofour
        if embedded is None and addr in _NAT64_RANGE:
            embedded = ipaddress.IPv4Address(int(addr) & 0xFFFFFFFF)
        if embedded is not None:
            addr = embedded

    return any(addr in net for net in _PRIVATE_RANGES) or not addr.is_global or addr.is_multicast


class SSRFBlockedError(Exception):
    """Raised when a request targets a blocked destination."""


def resolve_public_addresses(url: str) -> tuple[str, ...]:
    """Validate the destination and return only numeric, public addresses."""
    if "\\" in url or any(ord(char) <= 32 or ord(char) == 127 for char in url):
        raise ValueError("Invalid character in URL")
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Unsupported URL scheme")
    if parsed.username is not None or parsed.password is not None:
        raise SSRFBlockedError("URL credentials are blocked")
    if parsed.port == 0:
        raise ValueError("Invalid URL port")
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        raise ValueError("URL has no hostname")
    if "%" in host:
        raise ValueError("Invalid character in hostname")
    if host in _BLOCKED_HOSTS or host.endswith((".localhost", ".local", ".internal")):
        raise SSRFBlockedError(f"Blocked: {host!r} is an internal/IMDS hostname")
    if _is_private_ip(host):
        raise SSRFBlockedError(f"Blocked: {host!r} is in a private/reserved IP range")

    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        results = socket.getaddrinfo(host, None, socket.AF_UNSPEC, socket.SOCK_STREAM)
        addresses = tuple(dict.fromkeys(str(ipaddress.ip_address(item[4][0])) for item in results))
        if not addresses:
            raise OSError("No addresses found for destination")
        if any(_is_private_ip(address) for address in addresses):
            raise SSRFBlockedError(f"Blocked: {host!r} resolves to a private/reserved IP address")
        return addresses
    return (str(literal),)


def validate_url(url: str) -> str:
    """Validate one URL. Use guarded_request for HTTP with redirects and DNS pinning."""
    resolve_public_addresses(url)
    return url
