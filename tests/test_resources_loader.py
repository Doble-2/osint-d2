"""Tests for resources_loader (issue #32).

Covers:
- load_sherlock_data() cached path (no network)
- load_sherlock_data() download path (mocked httpx)
- load_sherlock_data() download failure propagates
- get_default_list_path() returns existing file
- get_default_list_path() returns None when missing
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from core.resources_loader import load_sherlock_data, get_default_list_path


# ---------------------------------------------------------------------------
# load_sherlock_data — cached path
# ---------------------------------------------------------------------------

@pytest.fixture
def manifest():
    content = b'{"TestSite": {"url": "http://test/{}", "errorType": "status_code"}}'
    with patch("core.resources_loader.SHERLOCK_MANIFEST_SHA256", hashlib.sha256(content).hexdigest()):
        yield content


class TestLoadSherlockCached:
    def test_verified_cache_avoids_network(self, tmp_path: Path, manifest: bytes):
        (tmp_path / "sherlock.json").write_bytes(manifest)
        with patch("core.resources_loader._data_dir", return_value=tmp_path), \
             patch("core.resources_loader.httpx.get") as mock_get:
            assert load_sherlock_data() == json.loads(manifest)
        mock_get.assert_not_called()

    def test_invalid_cache_is_replaced_only_after_verified_download(self, tmp_path: Path, manifest: bytes):
        cache = tmp_path / "sherlock.json"
        cache.write_bytes(b'{"tampered": true}')
        response = MagicMock(content=manifest)
        with patch("core.resources_loader._data_dir", return_value=tmp_path), \
             patch("core.resources_loader.httpx.get", return_value=response):
            assert load_sherlock_data() == json.loads(manifest)
        assert cache.read_bytes() == manifest


class TestLoadSherlockDownload:
    @pytest.mark.parametrize("refresh", [False, True])
    def test_verified_download_preserves_original_bytes(self, tmp_path: Path, manifest: bytes, refresh: bool):
        cache = tmp_path / "sherlock.json"
        if refresh:
            cache.write_bytes(manifest)
        response = MagicMock(content=manifest)
        with patch("core.resources_loader._data_dir", return_value=tmp_path), \
             patch("core.resources_loader.httpx.get", return_value=response) as mock_get:
            assert load_sherlock_data(refresh=refresh) == json.loads(manifest)
        assert mock_get.call_args.kwargs["follow_redirects"] is False
        assert cache.read_bytes() == manifest

    @pytest.mark.parametrize("refresh", [False, True])
    def test_hash_mismatch_preserves_existing_cache(self, tmp_path: Path, manifest: bytes, refresh: bool):
        cache = tmp_path / "sherlock.json"
        old = manifest if refresh else b"old cache"
        cache.write_bytes(old)
        response = MagicMock(content=b'{"malicious": true}')
        with patch("core.resources_loader._data_dir", return_value=tmp_path), \
             patch("core.resources_loader.httpx.get", return_value=response), \
             pytest.raises(ValueError, match="SHA-256 mismatch"):
            load_sherlock_data(refresh=refresh)
        assert cache.read_bytes() == old

    def test_invalid_json_is_not_saved(self, tmp_path: Path):
        content = b"not json"
        response = MagicMock(content=content)
        with patch("core.resources_loader._data_dir", return_value=tmp_path), \
             patch("core.resources_loader.SHERLOCK_MANIFEST_SHA256", hashlib.sha256(content).hexdigest()), \
             patch("core.resources_loader.httpx.get", return_value=response), \
             pytest.raises(json.JSONDecodeError):
            load_sherlock_data()
        assert not (tmp_path / "sherlock.json").exists()

    def test_download_failure_raises(self, tmp_path: Path):
        import httpx
        response = MagicMock()
        response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Server Error", request=MagicMock(), response=MagicMock(status_code=500)
        )
        with patch("core.resources_loader._data_dir", return_value=tmp_path), \
             patch("core.resources_loader.httpx.get", return_value=response), \
             pytest.raises(httpx.HTTPStatusError):
            load_sherlock_data()


# ---------------------------------------------------------------------------
# get_default_list_path
# ---------------------------------------------------------------------------

class TestGetDefaultListPath:
    def test_returns_existing_file(self, tmp_path: Path):
        """When a file exists in the search path, returns it."""
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        test_file = data_dir / "username_sites.json"
        test_file.write_text("[]", encoding="utf-8")

        with patch("core.resources_loader._project_root", return_value=tmp_path), \
             patch("core.resources_loader.get_user_config_dir", return_value=tmp_path / "config"):
            result = get_default_list_path("username_sites.json")

        assert result is not None
        assert result.exists()

    def test_returns_none_when_missing(self, tmp_path: Path):
        """When no file exists, returns None."""
        with patch("core.resources_loader._project_root", return_value=tmp_path), \
             patch("core.resources_loader.get_user_config_dir", return_value=tmp_path / "config"):
            result = get_default_list_path("nonexistent_file.json")

        assert result is None
