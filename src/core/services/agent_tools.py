"""Agent tool definitions and execution dispatcher.

Each tool wraps an existing OSINT scanner/pipeline and exposes it as
an OpenAI function-calling tool.  Results are compacted to fit within
the LLM context window.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any


from adapters.http_client import guarded_get
from adapters.breach_check import enrich_profiles_with_breach_data
from core.config import AppSettings
from core.domain.models import SocialProfile
from adapters.vector_store import VectorStore
from adapters.avatar_analyzer import AvatarAnalyzer
from adapters.phone_scanner import PhoneScanner
from core.services.identity_pipeline import (
    PipelineResult,
    scan_email,
    scan_username,
)
from core.services.url_guard import SSRFBlockedError

_MAX_HTML_CHARS = 2_000_000
_MAX_VECTOR_RESULTS = 20
_REFERENCE_NETWORKS = frozenset({"github_email", "github_user", "aboutme_social_link"})
_EMAIL_NETWORKS = frozenset({"hibp", "gravatar", "gravatar_profile", "openpgp_keys", "ubuntu_keyserver"})


# ---------------------------------------------------------------------------
# OpenAI tool schemas
# ---------------------------------------------------------------------------

AGENT_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "scan_username",
            "description": (
                "Scan a username across 24 native platforms (GitHub, GitLab, Bluesky, "
                "Hacker News, Docker Hub, Hugging Face, npm, Keybase, Dev.to, X, etc.). "
                "Returns account lookup results with metadata, bios, and avatar URLs. "
                "Account existence does not establish who owns it."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "username": {
                        "type": "string",
                        "description": "The username/handle to investigate.",
                    },
                },
                "required": ["username"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "scan_email",
            "description": (
                "Scan an email address across Gravatar, PGP keyservers, and "
                "Ubuntu keyserver.  Optionally pivots the local part as a "
                "username across social networks. A local-part match does not establish ownership."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "email": {
                        "type": "string",
                        "description": "The email address to investigate.",
                    },
                    "scan_localpart": {
                        "type": "boolean",
                        "description": (
                            "If true, also scan the local part (before @) as "
                            "a username on social networks."
                        ),
                        "default": True,
                    },
                },
                "required": ["email"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "breach_check",
            "description": (
                "Check an email with the official HaveIBeenPwned API to find data breaches. "
                "Returns breach names, dates, and compromised data types."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "email": {
                        "type": "string",
                        "description": "The email address to check for breaches.",
                    },
                },
                "required": ["email"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_url",
            "description": (
                "Fetch a URL (website, blog, portfolio) and extract intelligence: "
                "page title, meta description, emails found in the page, social "
                "media links with usernames (GitHub, Twitter, LinkedIn, Instagram, "
                "etc.), and external links. Use this when you find a personal "
                "website, blog, or portfolio URL in scan results."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "The full URL to fetch (e.g. https://example.com/portfolio).",
                    },
                },
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_avatars",
            "description": (
                "Compare two avatar image URLs using perceptual hashing (dHash). "
                "Returns image similarity metrics. Shared images do not establish account ownership."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "avatar_url_1": {
                        "type": "string",
                        "description": "First image URL.",
                    },
                    "avatar_url_2": {
                        "type": "string",
                        "description": "Second image URL.",
                    },
                },
                "required": ["avatar_url_1", "avatar_url_2"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "scan_phone",
            "description": (
                "Investigate a phone number. Validates E.164 standard, identifies carrier, "
                "country, line type (mobile/voip/fixed), timezones, active WhatsApp status, "
                "and generates reverse lookup footprints (Telegram, Truecaller, Sync.me, dorks)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "phone_number": {
                        "type": "string",
                        "description": "Phone number in international or local format (e.g. +12125551234, +442071234567).",
                    },
                },
                "required": ["phone_number"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_vector_memory",
            "description": (
                "Rank matching terms with BM25 over collected profile bios, titles, and "
                "descriptions in this investigation. The score ranks results for the query."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Terms to search for in collected profile text.",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of snippets to retrieve (default 3).",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "correlate_stylometry",
            "description": (
                "Compare text with collected profile snippets using cosine similarity of "
                "character n-grams. The score describes text resemblance, not authorship."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "sample_text": {
                        "type": "string",
                        "description": "Text sample to compare against profile snippets.",
                    },
                },
                "required": ["sample_text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "generate_report",
            "description": (
                "FINAL STEP: Call this when you have gathered enough evidence. "
                "Submit your analysis as a structured report. This ends the "
                "investigation."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "summary": {
                        "type": "string",
                        "description": (
                            "Detailed Markdown report with the sections the "
                            "system prompt requires."
                        ),
                    },
                    "highlights": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Key findings from the evidence, if allowed by report scope.",
                    },
                    "confidence": {
                        "type": "number",
                        "description": "Confidence level from 0.0 to 1.0.",
                    },
                    "evidence_urls": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Exact URLs from successful tool results that support the report's findings.",
                    },
                },
                "required": ["summary", "highlights", "confidence"],
            },
        },
    },
]

_TOOL_PARAMETERS = {
    tool["function"]["name"]: tool["function"]["parameters"] for tool in AGENT_TOOLS
}
for _parameters in _TOOL_PARAMETERS.values():
    _parameters["additionalProperties"] = False


def tool_argument_error(name: str, arguments: Any) -> str | None:
    """Check the published schema without coercing model-supplied values."""
    schema = _TOOL_PARAMETERS.get(name)
    if schema is None:
        return f"Unknown tool: {name}"
    if not isinstance(arguments, dict):
        return "Tool arguments must be a JSON object."
    for key in schema["required"]:
        if key not in arguments:
            return f"{key} is required."
    if arguments.keys() - schema["properties"].keys():
        return "Tool arguments contain an unexpected field."
    for key, value in arguments.items():
        field_type = schema["properties"][key]["type"]
        if field_type == "string" and (not isinstance(value, str) or not value.strip()):
            return f"{key} must be a non-empty string."
        if field_type == "boolean" and type(value) is not bool:
            return f"{key} must be a boolean."
        if field_type == "integer" and type(value) is not int:
            return f"{key} must be an integer."
        if field_type == "number" and (type(value) not in (int, float) or not 0 <= value <= 1):
            return f"{key} must be a number from 0 to 1."
        if field_type == "array" and (
            not isinstance(value, list) or any(not isinstance(item, str) for item in value)
        ):
            return f"{key} must be an array of strings."
    return None


# ---------------------------------------------------------------------------
# Tool execution
# ---------------------------------------------------------------------------

def _compact_profiles(profiles: list[SocialProfile], *, max_profiles: int = 30) -> list[dict[str, Any]]:
    """Convert profiles to a compact JSON-friendly format for the LLM."""
    out: list[dict[str, Any]] = []
    # Confirmed profiles first, so the cap never drops real findings.
    ordered = sorted(profiles, key=lambda p: not p.exists)
    for p in ordered[:max_profiles]:
        meta = p.metadata
        entry: dict[str, Any] = {
            "network": p.network_name,
            "username": p.username,
            "exists": p.exists,
            "url": p.url,
            "finding_type": _finding_type(p),
            "identity_status": meta.get("identity_status", "unconfirmed"),
        }
        if p.bio:
            entry["bio"] = p.bio[:300]
        if p.image_url:
            entry["avatar"] = p.image_url

        # Extract useful metadata fields without dumping everything.
        for key in (
            "api", "name", "display_name", "og_title", "location", "company", "blog", "website", "email",
            "followers", "following", "public_repos", "posts_count",
            "karma", "submitted_count", "models_count", "datasets_count", "spaces_count", "handle",
            "twitter_username", "github_username", "created_at",
            "other_emails", "other_users", "other_websites",
            "verified_proofs", "package_count", "packages",
            "description", "title", "source", "from_username", "from_email",
            "status_code", "scan_status", "derived_from", "blocked", "note", "parse_error", "breach_count",
            "trust_verified", "trust_reasons", "lookup_errors",
        ):
            val = meta.get(key)
            if val is not None and val != "" and val != []:
                entry[key] = val

        # A failed lookup must not read as "nothing found".
        if isinstance(meta.get("error"), str):
            entry["error"] = meta["error"]

        # Breach data
        breaches = meta.get("breaches")
        if isinstance(breaches, dict):
            entry["breaches"] = breaches

        out.append(entry)
    return out


def _finding_type(profile: SocialProfile) -> str:
    network = profile.network_name.casefold()
    if network in _REFERENCE_NETWORKS:
        return "reference"
    if network in _EMAIL_NETWORKS:
        return "email_lookup"
    return "account_lookup"


def _scan_result_json(target: str, result: PipelineResult) -> str:
    profiles = result.person.profiles
    found = sum(p.exists and _finding_type(p) == "account_lookup" for p in profiles)
    return json.dumps({
        "target": target,
        "total_scanned": len(profiles),
        "confirmed": found,  # Legacy display count of accounts found.
        "accounts_found": found,
        "scan_errors": result.scan_errors,
        "warnings": result.warnings,
        "profiles": _compact_profiles(profiles),
    }, ensure_ascii=False)


async def execute_tool(
    name: str,
    arguments: dict[str, Any],
    *,
    settings: AppSettings,
    enable_breach_check: bool = False,
    vector_store: VectorStore | None = None,
) -> str:
    """Execute an agent tool and return a JSON string result.

    Parameters
    ----------
    name:
        Tool name (must match one of AGENT_TOOLS).
    arguments:
        Parsed arguments from the LLM tool call.
    settings:
        Application settings (proxy, timeouts, etc.).
    enable_breach_check:
        Whether breach_check tool is allowed.

    Returns
    -------
    A JSON string to inject as a ``tool`` message.
    """
    error = tool_argument_error(name, arguments)
    if error:
        return json.dumps({"error": error})

    if name == "scan_username":
        username = arguments["username"].strip()
        result = await scan_username(settings=settings, username=username)
        return _scan_result_json(username, result)

    if name == "scan_email":
        email = arguments["email"].strip()
        do_localpart = arguments.get("scan_localpart", True)
        result = await scan_email(
            settings=settings,
            email=email,
            scan_localpart=do_localpart,
        )
        return _scan_result_json(email, result)

    if name == "breach_check":
        email = arguments["email"].strip()
        if not enable_breach_check:
            return json.dumps({
                "error": "breach_check is disabled. User must enable with --breach-check.",
            })
        breach_profiles = await asyncio.to_thread(enrich_profiles_with_breach_data, [email], settings=settings)
        profiles = _compact_profiles(breach_profiles)
        output: dict[str, Any] = {"target": email, "results": profiles}
        errors = [p["error"] for p in profiles if p.get("error")]
        if errors:
            output["error"] = f"Breach data unavailable, nothing was checked: {errors[0]}"
        return json.dumps(output, ensure_ascii=False)

    if name == "fetch_url":
        url = arguments["url"].strip()
        if not (url.startswith("http://") or url.startswith("https://")):
            url = f"https://{url}"

        from adapters.http_client import build_async_client, extract_html_metadata
        try:
            # SSRF guard — block private/internal/IMDS targets (issue #25)
            async with build_async_client(settings, guard_destinations=True) as client:
                resp = await guarded_get(client, url, timeout=settings.http_timeout_seconds)
            if not resp.is_success:
                return json.dumps({
                    "url": url,
                    "final_url": str(resp.url),
                    "status_code": resp.status_code,
                    "error": f"HTTP {resp.status_code}",
                })
            html = (resp.text or "")[:_MAX_HTML_CHARS]
            meta = await asyncio.to_thread(extract_html_metadata, html=html, base_url=str(resp.url))
            return json.dumps({
                "url": str(resp.url),
                "requested_url": url,
                "status_code": resp.status_code,
                **meta,
            }, ensure_ascii=False)
        except (SSRFBlockedError, ValueError) as exc:
            return json.dumps({"url": url, "error": f"SSRF blocked: {exc}"})
        except Exception as exc:
            return json.dumps({"url": url, "error": str(exc)})

    if name == "compare_avatars":
        url1 = arguments["avatar_url_1"].strip()
        url2 = arguments["avatar_url_2"].strip()
        provenance = {"avatar_url_1": url1, "avatar_url_2": url2}

        try:
            from adapters.http_client import build_async_client
            async with build_async_client(settings=settings, guard_destinations=True) as client:
                resp1 = await guarded_get(client, url1, timeout=settings.http_timeout_seconds)
                resp2 = await guarded_get(client, url2, timeout=settings.http_timeout_seconds)
                if resp1.status_code != 200 or resp2.status_code != 200:
                    return json.dumps({
                        **provenance,
                        "error": f"Failed fetching avatars: img1={resp1.status_code}, img2={resp2.status_code}",
                    })
                comp = await asyncio.to_thread(AvatarAnalyzer.compare_avatars, resp1.content, resp2.content)
                return json.dumps({**provenance, **comp}, ensure_ascii=False)
        except (SSRFBlockedError, ValueError) as exc:
            return json.dumps({**provenance, "error": f"SSRF blocked: {exc}"})
        except Exception as exc:
            return json.dumps({**provenance, "error": str(exc)})

    if name == "scan_phone":
        phone_num = arguments["phone_number"].strip()
        res = await PhoneScanner.scan(phone_number=phone_num, settings=settings)
        return json.dumps({
            "query": phone_num,
            "e164": res.e164,
            "is_valid": res.is_valid,
            "country": res.country_name,
            "country_iso": res.country_iso,
            "carrier": res.carrier_name,
            "line_type": res.line_type,
            "timezones": res.timezones,
            "whatsapp_active": res.whatsapp_active,
            "associated_names": res.associated_names,
            "associated_usernames": res.associated_usernames,
            "footprint_urls": res.footprint_urls,
            "error": res.error,
        }, ensure_ascii=False)

    if name == "search_vector_memory":
        if not vector_store:
            return json.dumps({"error": "Vector store not initialized or empty."})
        query = arguments["query"].strip()
        limit = max(1, min(arguments.get("limit", 3), _MAX_VECTOR_RESULTS))
        results = vector_store.search_semantic(query=query, limit=limit)
        return json.dumps({"query": query, "results": results}, ensure_ascii=False)

    if name == "correlate_stylometry":
        if not vector_store:
            return json.dumps({"error": "Vector store not initialized or empty."})
        sample = arguments["sample_text"]
        matches = vector_store.correlate_author_style(sample_text=sample)
        return json.dumps({"sample_length": len(sample), "stylometric_matches": matches}, ensure_ascii=False)

    if name == "generate_report":
        return json.dumps({"status": "report_generated"})

    return json.dumps({"error": f"Unknown tool: {name}"})
