import base64

import httpx
import pytest

from adapters import specific_scrapers


@pytest.fixture
def reddit_credentials(monkeypatch):
    monkeypatch.setenv("REDDIT_CLIENT_ID", "client-id")
    monkeypatch.setenv("REDDIT_CLIENT_SECRET", "client-secret")
    monkeypatch.setenv("REDDIT_USER_AGENT", "linux:osint-d2:1.0 (by /u/example)")


def mock_client(monkeypatch, handler):
    def build_client(settings, *, extra_headers):
        return httpx.AsyncClient(transport=httpx.MockTransport(handler), headers=extra_headers)

    monkeypatch.setattr(specific_scrapers, "build_async_client", build_client)


async def test_reddit_oauth_profile_and_comments(monkeypatch, reddit_credentials):
    requests = []

    def handle(request):
        requests.append(request)
        if request.url.path == "/api/v1/access_token":
            assert request.headers["authorization"] == "Basic " + base64.b64encode(b"client-id:client-secret").decode()
            assert request.content == b"grant_type=client_credentials"
            return httpx.Response(200, json={"access_token": "token"})
        assert request.url.host == "oauth.reddit.com"
        assert request.headers["authorization"] == "Bearer token"
        assert request.headers["user-agent"] == "linux:osint-d2:1.0 (by /u/example)"
        if request.url.path.endswith("/about"):
            return httpx.Response(200, json={"data": {"name": "alice", "subreddit": {"public_description": "hello"}}})
        assert request.url.params["limit"] == "10"
        return httpx.Response(200, json={"data": {"children": [{"data": {"body": "hi", "subreddit": "test"}}]}})

    mock_client(monkeypatch, handle)
    result = await specific_scrapers.fetch_reddit_deep(username="alice")
    assert result["public_description"] == "hello"
    assert result["subreddits"] == ["test"]
    assert len(requests) == 3


async def test_missing_credentials_skips_without_network(monkeypatch, caplog):
    for key in ("REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "REDDIT_USER_AGENT"):
        monkeypatch.delenv(key, raising=False)
    mock_client(monkeypatch, lambda request: pytest.fail("unexpected request"))
    with pytest.raises(RuntimeError, match="Reddit omitido"):
        await specific_scrapers.fetch_reddit_deep(username="alice")
    assert "REDDIT_CLIENT_ID" in caplog.text


async def test_token_failure_is_sanitized(monkeypatch, reddit_credentials, caplog):
    mock_client(monkeypatch, lambda request: httpx.Response(401, text="client-secret"))
    with pytest.raises(RuntimeError, match="token OAuth") as error:
        await specific_scrapers.fetch_reddit_deep(username="alice")
    assert "client-secret" not in str(error.value) + caplog.text


async def test_reddit_404_and_api_failure(monkeypatch, reddit_credentials):
    status = 404

    def handle(request):
        if request.url.path == "/api/v1/access_token":
            return httpx.Response(200, json={"access_token": "token"})
        return httpx.Response(status)

    mock_client(monkeypatch, handle)
    assert await specific_scrapers.fetch_reddit_deep(username="alice") is None
    status = 429
    with pytest.raises(httpx.HTTPStatusError):
        await specific_scrapers.fetch_reddit_deep(username="alice")
