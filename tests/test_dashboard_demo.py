"""Run the dashboard against in-process assets, without a server or external traffic."""

from pathlib import Path
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

from adapters.web_server import app


def test_demo_is_offline_and_replaces_previous_results():
    client = TestClient(app, base_url="http://localhost")
    unexpected = []

    def serve(route):
        url = urlsplit(route.request.url)
        if url.netloc != "localhost" or not (url.path == "/" or url.path.startswith("/static/vendor/")):
            unexpected.append(route.request.url)
            return route.abort()
        response = client.get(url.path + "?" + url.query)
        route.fulfill(status=response.status_code, body=response.content, content_type=response.headers["content-type"])

    with sync_playwright() as playwright:
        if not Path(playwright.chromium.executable_path).is_file():
            pytest.skip("Run osint-d2 doctor install-browser for the dashboard test")
        browser = playwright.chromium.launch(channel="chromium")
        page = browser.new_page()
        page.route("**/*", serve)
        page.route_web_socket("**/*", lambda socket: unexpected.append(socket.url))
        page.on("pageerror", lambda error: unexpected.append(str(error)))
        page.goto("http://localhost/?lang=es")
        page.evaluate("""() => {
            logToTerminal('old case');
            nodes.add({id:'old'});
            document.getElementById('btn-download-html').href = '/old';
        }""")
        page.locator("#btn-demo").click(timeout=5000)
        assert page.locator("#report-body").is_visible()
        assert "orbit_demo" in page.locator("#report-highlights").inner_text()
        assert page.locator("#timeline-steps .tl-step").count() == 3
        assert page.locator("#graph-relationships tr").count() == 1
        assert page.evaluate("nodes.length === 2 && !nodes.get('old')")
        assert "old case" not in page.locator("#terminal-logs").text_content()
        assert not page.locator("#btn-download-html").get_attribute("href")
        page.locator("#tab-graph").click(timeout=5000)
        assert page.locator("#graph-canvas canvas").is_visible()
        assert not unexpected
        browser.close()
