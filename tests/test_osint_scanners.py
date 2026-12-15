"""Tests for OSINT scanners with mocked HTTP (issue #32).

Covers positive/negative match detection and metadata extraction for
representative scanners: X, GitLab, Keybase, DevTo, Medium, Pinterest.

GitHub and Reddit use specific_scrapers so are tested via mock of
their deep fetch functions.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch
from contextlib import asynccontextmanager
from http_fakes import stream_of

import pytest
import httpx


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _mock_response(*, status_code: int = 200, text: str = "", url: str = "https://example.com", headers: dict | None = None) -> MagicMock:
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = status_code
    resp.text = text
    resp.url = httpx.URL(url)
    resp.headers = headers or {}
    resp.json.return_value = {}
    return resp


@asynccontextmanager
async def _mock_client(response: MagicMock):
    """Context manager that yields a mock AsyncClient."""
    client = AsyncMock()
    client.get = AsyncMock(return_value=response)
    client.post = AsyncMock(return_value=response)
    client.stream = stream_of(response)
    yield client


# ---------------------------------------------------------------------------
# X (Twitter) Scanner
# ---------------------------------------------------------------------------

class TestXScanner:
    @pytest.mark.asyncio
    async def test_200_without_profile_evidence_is_unverified(self):
        from adapters.osint_sources.x import XScanner

        resp = _mock_response(status_code=200, text="<title>X</title>", url="https://x.com/testuser")
        with patch("adapters.osint_sources.x.build_async_client", return_value=_mock_client(resp)):
            profile = await XScanner().scan("testuser")
        assert not profile.exists
        assert profile.metadata["scan_status"] == "unverified"

    @pytest.mark.asyncio
    async def test_exists_on_200(self):
        from adapters.osint_sources.x import XScanner

        resp = _mock_response(status_code=200, url="https://x.com/testuser", text="<title>@testuser on X</title>")
        with patch("adapters.osint_sources.x.build_async_client", return_value=_mock_client(resp)):
            scanner = XScanner()
            profile = await scanner.scan("testuser")

        assert profile.exists is True
        assert profile.network_name == "x"
        assert profile.username == "testuser"

    @pytest.mark.asyncio
    async def test_not_exists_on_404(self):
        from adapters.osint_sources.x import XScanner

        resp = _mock_response(status_code=404, url="https://x.com/nonexistent")
        with patch("adapters.osint_sources.x.build_async_client", return_value=_mock_client(resp)):
            scanner = XScanner()
            profile = await scanner.scan("nonexistent")

        assert profile.exists is False


# ---------------------------------------------------------------------------
# GitLab Scanner
# ---------------------------------------------------------------------------

class TestGitLabScanner:
    @pytest.mark.asyncio
    async def test_exists_on_200_extracts_name(self):
        from adapters.osint_sources.gitlab import GitLabScanner

        html = "<html><head><title>John Doe · GitLab</title></head><body></body></html>"
        resp = _mock_response(status_code=200, text=html, url="https://gitlab.com/johndoe")
        with patch("adapters.osint_sources.gitlab.build_async_client", return_value=_mock_client(resp)):
            scanner = GitLabScanner()
            profile = await scanner.scan("johndoe")

        assert profile.exists is True
        assert profile.network_name == "gitlab"
        assert profile.metadata.get("name") == "John Doe"

    @pytest.mark.asyncio
    async def test_api_lookup_extracts_profile(self):
        from adapters.osint_sources.gitlab import GitLabScanner

        resp = _mock_response(status_code=200, url="https://gitlab.com/api/v4/users?username=rauchg")
        resp.json.return_value = [{
            "id": 3441208,
            "username": "rauchg",
            "name": "Guillermo Rauch",
            "public_email": "rauchg@example.invalid",
            "avatar_url": "https://secure.gravatar.com/avatar/1",
            "web_url": "https://gitlab.com/rauchg",
        }]
        with patch("adapters.osint_sources.gitlab.build_async_client", return_value=_mock_client(resp)):
            profile = await GitLabScanner().scan("rauchg")

        assert profile.exists is True
        assert profile.url == "https://gitlab.com/rauchg"
        assert profile.metadata["name"] == "Guillermo Rauch"
        assert profile.metadata["email"] == "rauchg@example.invalid"
        assert profile.image_url == "https://secure.gravatar.com/avatar/1"

    @pytest.mark.asyncio
    async def test_not_exists_on_404(self):
        from adapters.osint_sources.gitlab import GitLabScanner

        resp = _mock_response(status_code=404, url="https://gitlab.com/nobody")
        with patch("adapters.osint_sources.gitlab.build_async_client", return_value=_mock_client(resp)):
            scanner = GitLabScanner()
            profile = await scanner.scan("nobody")

        assert profile.exists is False


# ---------------------------------------------------------------------------
# GitHub Scanner (mocks fetch_github_deep)
# ---------------------------------------------------------------------------

class TestGitHubScanner:
    @pytest.mark.asyncio
    async def test_exists_with_api_data(self):
        from adapters.osint_sources.github import GitHubScanner

        api_data = {
            "login": "octocat",
            "name": "The Octocat",
            "bio": "A GitHub mascot",
            "avatar_url": "https://avatars.githubusercontent.com/u/1",
            "email": "octocat@github.com",
            "blog": "https://octocat.dev",
            "twitter_username": "octocat_tw",
            "company": "GitHub",
            "location": "San Francisco",
        }

        with patch("adapters.osint_sources.github.fetch_github_deep", AsyncMock(return_value=api_data)):
            scanner = GitHubScanner()
            result = await scanner.scan("octocat")

        if isinstance(result, list):
            main = result[0]
        else:
            main = result

        assert main.exists is True
        assert main.network_name == "github"
        assert main.bio == "A GitHub mascot"
        assert main.image_url == "https://avatars.githubusercontent.com/u/1"
        # Should extract other_emails, other_users
        assert "octocat@github.com" in main.metadata.get("other_emails", [])
        assert "octocat_tw" in main.metadata.get("other_users", [])

    @pytest.mark.asyncio
    async def test_not_exists(self):
        from adapters.osint_sources.github import GitHubScanner

        with patch("adapters.osint_sources.github.fetch_github_deep", AsyncMock(return_value=None)):
            scanner = GitHubScanner()
            result = await scanner.scan("nonexistent_user_xyz")

        profile = result[0] if isinstance(result, list) else result
        assert profile.exists is False

    @pytest.mark.asyncio
    async def test_html_fallback_on_api_rate_limit(self):
        from adapters import specific_scrapers

        rate_limited = _mock_response(status_code=403, text="rate limit exceeded", url="https://api.github.com/users/torvalds")
        html = """
        <html><head><meta property="og:image" content="https://avatars.githubusercontent.com/u/1024025?v=4?s=400"></head>
        <body>
          <span itemprop="name">Linus Torvalds</span>
          <span itemprop="additionalName">torvalds</span>
          <div class="user-profile-bio"><div data-bio-text="Linux creator">Linux creator</div></div>
          <li itemprop="worksFor">Linux Foundation</li>
          <li itemprop="homeLocation">Portland, OR</li>
          <a href="/torvalds?tab=repositories"><span class="Counter">13</span></a>
          <a href="/torvalds?tab=followers"><span>334k</span></a>
        </body></html>
        """
        html_ok = _mock_response(status_code=200, text=html, url="https://github.com/torvalds")
        responses = iter([rate_limited, html_ok])

        @asynccontextmanager
        async def _seq_client(*_args, **_kwargs):
            client = AsyncMock()
            client.get = AsyncMock(return_value=next(responses))
            yield client

        specific_scrapers._github_api_reset_at = 0.0
        try:
            with patch("adapters.specific_scrapers.build_async_client", side_effect=_seq_client):
                data = await specific_scrapers.fetch_github_user(username="torvalds")
        finally:
            specific_scrapers._github_api_reset_at = 0.0

        assert data is not None
        assert data["api"] == "github_html"
        assert data["name"] == "Linus Torvalds"
        assert data["company"] == "Linux Foundation"
        assert data["location"] == "Portland, OR"
        assert data["bio"] == "Linux creator"
        assert data["public_repos"] == 13
        assert data["followers"] == 334000


# ---------------------------------------------------------------------------
# Reddit Scanner (mocks fetch_reddit_deep)
# ---------------------------------------------------------------------------

class TestRedditScanner:
    @pytest.mark.asyncio
    async def test_exists_with_data(self):
        from adapters.osint_sources.reddit import RedditScanner

        api_data = {
            "public_description": "A redditor",
            "icon_img": "https://styles.redditmedia.com/icon.png",
        }

        with patch("adapters.osint_sources.reddit.fetch_reddit_deep", AsyncMock(return_value=api_data)):
            scanner = RedditScanner()
            profile = await scanner.scan("testuser")

        assert profile.exists is True
        assert profile.network_name == "reddit"
        assert profile.bio == "A redditor"

    @pytest.mark.asyncio
    async def test_not_exists(self):
        from adapters.osint_sources.reddit import RedditScanner

        with patch("adapters.osint_sources.reddit.fetch_reddit_deep", AsyncMock(return_value=None)):
            scanner = RedditScanner()
            profile = await scanner.scan("nobody")

        assert profile.exists is False


# ---------------------------------------------------------------------------
# Keybase Scanner
# ---------------------------------------------------------------------------

class TestKeybaseScanner:
    @pytest.mark.asyncio
    async def test_exists_on_200(self):
        from adapters.osint_sources.keybase import KeybaseScanner

        resp = _mock_response(status_code=200, url="https://keybase.io/user1")
        with patch("adapters.osint_sources.keybase.build_async_client", return_value=_mock_client(resp)):
            scanner = KeybaseScanner()
            profile = await scanner.scan("user1")

        assert profile.exists is True
        assert profile.network_name == "keybase"

    @pytest.mark.asyncio
    async def test_not_exists_on_404(self):
        from adapters.osint_sources.keybase import KeybaseScanner

        resp = _mock_response(status_code=404, url="https://keybase.io/nobody")
        with patch("adapters.osint_sources.keybase.build_async_client", return_value=_mock_client(resp)):
            scanner = KeybaseScanner()
            profile = await scanner.scan("nobody")

        assert profile.exists is False

    @pytest.mark.asyncio
    async def test_api_lookup_extracts_verified_proofs(self):
        from adapters.osint_sources.keybase import KeybaseScanner

        resp = _mock_response(status_code=200, url="https://keybase.io/_/api/1.0/user/lookup.json?usernames=feross")
        resp.json.return_value = {
            "them": [{
                "profile": {"full_name": "Feross Aboukhadijeh", "bio": "Security", "location": "Stanford, CA"},
                "proofs_summary": {"all": [
                    {"proof_type": "github", "nametag": "feross"},
                    {"proof_type": "twitter", "nametag": "feross"},
                    {"proof_type": "generic_web_site", "nametag": "feross.org"},
                ]},
            }]
        }
        with patch("adapters.osint_sources.keybase.build_async_client", return_value=_mock_client(resp)):
            profile = await KeybaseScanner().scan("feross")

        assert profile.exists is True
        assert profile.metadata["name"] == "Feross Aboukhadijeh"
        assert ["github", "feross"] in profile.metadata["verified_proofs"]
        assert ["x", "feross"] in profile.metadata["verified_proofs"]
        assert profile.metadata["other_websites"] == ["feross.org"]


class TestNpmAndTwitchScanners:
    @pytest.mark.asyncio
    async def test_npm_registry_api_finds_maintainer(self):
        from adapters.osint_sources.npm import NpmScanner

        resp = _mock_response(status_code=200, url="https://registry.npmjs.org/-/v1/search?text=maintainer:rauchg")
        resp.json.return_value = {
            "total": 185,
            "objects": [{
                "package": {
                    "name": "ms",
                    "maintainers": [{"username": "rauchg", "email": "rauchg@example.invalid"}],
                }
            }],
        }
        with patch("adapters.osint_sources.npm.build_async_client", return_value=_mock_client(resp)):
            profile = await NpmScanner().scan("rauchg")

        assert profile.exists is True
        assert profile.metadata["email"] == "rauchg@example.invalid"
        assert profile.metadata["package_count"] == 185

    @pytest.mark.asyncio
    async def test_twitch_rejects_generic_spa_soft_404(self):
        from adapters.osint_sources.twitch import TwitchScanner

        shell = '<html><head><meta property="og:title" content="Twitch"></head><body></body></html>'
        resp = _mock_response(status_code=200, text=shell, url="https://www.twitch.tv/nonexistent9988")
        with patch("adapters.osint_sources.twitch.build_async_client", return_value=_mock_client(resp)):
            profile = await TwitchScanner().scan("nonexistent9988")

        assert profile.exists is False
        assert profile.metadata["scan_status"] == "absent"


class TestOpenDeveloperApiScanners:
    @pytest.mark.asyncio
    async def test_bluesky_profile_found_and_absent(self):
        from adapters.osint_sources.bluesky import BlueskyScanner

        found = _mock_response(status_code=200, url="https://public.api.bsky.app/xrpc/app.bsky.actor.getProfile?actor=simonwillison.net")
        found.json.return_value = {
            "handle": "simonwillison.net",
            "displayName": "Simon Willison",
            "description": "Creator of Datasette",
            "avatar": "https://cdn.bsky.app/img/avatar.jpg",
            "followersCount": 53000,
            "followsCount": 420,
            "postsCount": 1800,
        }
        with patch("adapters.osint_sources.bluesky.build_async_client", return_value=_mock_client(found)):
            profile = await BlueskyScanner().scan("simonwillison.net")

        assert profile.exists is True
        assert profile.url == "https://bsky.app/profile/simonwillison.net"
        assert profile.metadata["name"] == "Simon Willison"
        assert profile.metadata["followers"] == 53000

        absent = _mock_response(status_code=400, url="https://public.api.bsky.app/xrpc/app.bsky.actor.getProfile?actor=nope.bsky.social")
        with patch("adapters.osint_sources.bluesky.build_async_client", return_value=_mock_client(absent)):
            missing = await BlueskyScanner().scan("nope")
        assert missing.exists is False
        assert missing.metadata["scan_status"] == "absent"

    @pytest.mark.asyncio
    async def test_hackernews_user_found_and_null(self):
        from adapters.osint_sources.hackernews import HackerNewsScanner

        found = _mock_response(status_code=200, url="https://hacker-news.firebaseio.com/v0/user/tptacek.json")
        found.json.return_value = {
            "id": "tptacek",
            "karma": 95000,
            "created": 1180000000,
            "about": "Hello<p>Contact t@example.invalid https://sockpuppet.org",
            "submitted": [1, 2, 3],
        }
        with patch("adapters.osint_sources.hackernews.build_async_client", return_value=_mock_client(found)):
            profile = await HackerNewsScanner().scan("tptacek")

        assert profile.exists is True
        assert profile.metadata["karma"] == 95000
        assert profile.metadata["email"] == "t@example.invalid"
        assert profile.metadata["other_websites"] == ["https://sockpuppet.org"]

        null_resp = _mock_response(status_code=200, url="https://hacker-news.firebaseio.com/v0/user/nope.json")
        null_resp.json.return_value = None
        with patch("adapters.osint_sources.hackernews.build_async_client", return_value=_mock_client(null_resp)):
            missing = await HackerNewsScanner().scan("nope")
        assert missing.exists is False
        assert missing.metadata["scan_status"] == "absent"

    @pytest.mark.asyncio
    async def test_dockerhub_and_huggingface_scanners(self):
        from adapters.osint_sources.dockerhub import DockerHubScanner
        from adapters.osint_sources.huggingface import HuggingFaceScanner

        dh = _mock_response(status_code=200, url="https://hub.docker.com/v2/users/tiangolo/")
        dh.json.return_value = {
            "username": "tiangolo",
            "full_name": "Sebastián Ramírez",
            "location": "Berlin",
            "company": "FastAPI",
            "profile_url": "https://tiangolo.com",
            "gravatar_url": "https://www.gravatar.com/avatar/abc",
        }
        with patch("adapters.osint_sources.dockerhub.build_async_client", return_value=_mock_client(dh)):
            dh_profile = await DockerHubScanner().scan("tiangolo")
        assert dh_profile.exists is True
        assert dh_profile.metadata["name"] == "Sebastián Ramírez"
        assert dh_profile.metadata["website"] == "https://tiangolo.com"

        hf = _mock_response(status_code=200, url="https://huggingface.co/api/users/karpathy/overview")
        hf.json.return_value = {
            "_id": "123",
            "fullname": "Andrej Karpathy",
            "details": "AI research",
            "avatarUrl": "https://cdn-avatars.huggingface.co/v1/abc.jpg",
            "numFollowers": 12000,
            "numModels": 3,
        }
        with patch("adapters.osint_sources.huggingface.build_async_client", return_value=_mock_client(hf)):
            hf_profile = await HuggingFaceScanner().scan("karpathy")
        assert hf_profile.exists is True
        assert hf_profile.metadata["name"] == "Andrej Karpathy"
        assert hf_profile.metadata["models_count"] == 3


# ---------------------------------------------------------------------------
# Telegram Scanner
# ---------------------------------------------------------------------------

class TestTelegramScanner:
    @pytest.mark.asyncio
    async def test_exists_when_not_contact_page(self):
        from adapters.osint_sources.telegram import TelegramScanner

        html = """<html><head>
            <meta property="og:title" content="Chad Fowler">
        </head><body>
            <div class="tgme_page_title"><span dir="auto">Chad Fowler</span></div>
            <meta property="og:image" content="https://cdn.telegram.org/avatar.jpg">
        </body></html>"""

        resp = _mock_response(status_code=200, text=html, url="https://t.me/johndoe")
        with patch("adapters.osint_sources.telegram.build_async_client", return_value=_mock_client(resp)):
            scanner = TelegramScanner()
            profile = await scanner.scan("johndoe")

        assert profile.exists is True
        assert profile.network_name == "telegram"
        assert profile.metadata.get("name") == "Chad Fowler"

    @pytest.mark.asyncio
    async def test_not_exists_when_contact_page(self):
        from adapters.osint_sources.telegram import TelegramScanner

        html = """<html><head>
            <meta property="og:title" content="Telegram: Contact @nobody">
        </head><body></body></html>"""

        resp = _mock_response(status_code=200, text=html, url="https://t.me/nobody")
        with patch("adapters.osint_sources.telegram.build_async_client", return_value=_mock_client(resp)):
            scanner = TelegramScanner()
            profile = await scanner.scan("nobody")

        assert profile.exists is False
