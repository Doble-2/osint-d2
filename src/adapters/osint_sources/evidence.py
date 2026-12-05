"""Conservative evidence shared by profile page scanners."""

import re
import httpx
from bs4 import BeautifulSoup, SoupStrainer

from adapters.http_client import http_scan_failure


_LOGIN_SEGMENTS = {"login", "signin", "sign-in", "sign_in", "checkpoint", "authwall"}
_BLOCKED_TITLES = ("access denied", "just a moment", "request blocked", "log in", "sign in", "verify you are human")
_ABSENT_TITLES = ("page not found", "profile not found", "user not found", "account not found", "this account doesn't exist")


def page_status(
    response: httpx.Response,
    expected_url: str,
    identity: str,
    *,
    require_identity: bool = True,
) -> str:
    """Classify a page from its route and profile-specific head metadata."""
    status = http_scan_failure(response.status_code)
    if status:
        return status

    final = response.url
    expected = httpx.URL(expected_url)
    actual_path = final.path.rstrip("/").casefold()
    expected_path = expected.path.rstrip("/").casefold()
    if _LOGIN_SEGMENTS.intersection(actual_path.split("/")) and actual_path != expected_path:
        return "blocked"
    if response.headers.get("cf-mitigated") == "challenge":
        return "blocked"
    if (
        final.host.removeprefix("www.") != expected.host.removeprefix("www.")
        or final.port != expected.port
        or actual_path != expected_path
        or (expected.query and final.query != expected.query)
    ):
        return "unverified"

    head = BeautifulSoup(response.text[:128_000], "html.parser", parse_only=SoupStrainer(("meta", "title")))
    title = head.title.get_text(strip=True) if head.title else ""
    og_title = head.find("meta", property="og:title")
    title_values = [title.casefold(), str(og_title.get("content", "")).casefold() if og_title else ""]
    if any(value.startswith(_BLOCKED_TITLES) for value in title_values):
        return "blocked"
    if any(value.startswith(_ABSENT_TITLES) for value in title_values):
        return "absent"
    if not require_identity:
        return "unverified"

    # Only profile-specific tags or an exact handle token in a title count.
    og_type = head.find("meta", property="og:type")
    if og_type and str(og_type.get("content", "")).casefold() == "profile" and any(title_values):
        return "found"
    handle = identity.lstrip("@").casefold()
    if not handle:
        return "unverified"
    token = rf"(?<![\w.-])@?{re.escape(handle)}(?![\w.-])"
    if all(not re.search(token, value) for value in title_values):
        return "unverified"
    # A generic brand title alone is ambiguous when it equals the target.
    site = expected.host.removeprefix("www.").split(".")[0]
    if any(value and value != site for value in title_values):
        return "found"
    return "unverified"
