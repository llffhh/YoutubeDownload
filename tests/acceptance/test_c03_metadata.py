"""Locked acceptance tests for C-03 (fetch_video_metadata), E-01, E-05, E-08, E-10."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yt_dlp

from tests.acceptance.conftest import (
    assert_download_error,
    build_fake_ydl_class,
    import_youtube_download,
    patch_yt_dlp,
)


def test_c03_fetch_video_metadata_returns_typed_metadata_without_downloading(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """C-03: fetch_video_metadata canonicalizes URL, uses yt-dlp API with download=False, writes no files."""
    pkg = import_youtube_download()
    recorded_opts: list[dict[str, Any]] = []
    recorded_calls: list[tuple[str, Any]] = []
    fake_cls = build_fake_ydl_class(
        info_dict={
            "id": "dQw4w9WgXcQ",
            "title": "Never Gonna Give You Up",
            "uploader": "Rick Astley",
            "duration": 213,
            "thumbnail": "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
            "webpage_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        },
        recorded_opts=recorded_opts,
        recorded_calls=recorded_calls,
    )
    patch_yt_dlp(monkeypatch, fake_cls)
    monkeypatch.chdir(tmp_path)

    meta = pkg.fetch_video_metadata(
        "https://youtu.be/dQw4w9WgXcQ?list=PL123&si=track", timeout_seconds=15
    )

    assert isinstance(meta, pkg.VideoMetadata)
    assert meta.video_id == "dQw4w9WgXcQ"
    assert meta.title == "Never Gonna Give You Up"
    assert meta.uploader == "Rick Astley"
    assert meta.duration_seconds == 213
    assert meta.thumbnail_url == "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg"
    assert meta.webpage_url == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

    # Must not download files or write to disk
    assert list(tmp_path.iterdir()) == []
    assert any(
        call_name == "extract_info" and payload.get("download") is False
        for call_name, payload in recorded_calls
    )
    assert any(
        payload.get("url") == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        for call_name, payload in recorded_calls
        if call_name == "extract_info"
    )


def test_c03_e01_fetch_video_metadata_rejects_invalid_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """C-03 / E-01: Invalid URL raises DownloadError(ErrorCode.INVALID_URL) before calling yt-dlp."""
    pkg = import_youtube_download()
    recorded_calls: list[tuple[str, Any]] = []
    patch_yt_dlp(monkeypatch, build_fake_ydl_class(recorded_calls=recorded_calls))

    with pytest.raises(Exception) as exc_info:
        pkg.fetch_video_metadata("https://example.com/watch?v=dQw4w9WgXcQ")
    assert_download_error(exc_info.value, pkg.ErrorCode.INVALID_URL)
    assert recorded_calls == []


@pytest.mark.parametrize("bad_timeout", [0, -5, 121, 999, True, False, 15.5, "30", None])
def test_c03_e05_fetch_video_metadata_rejects_invalid_timeout(
    bad_timeout: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """C-03 / E-05: timeout_seconds outside [1, 120] or bool/non-int raises INVALID_TIMEOUT."""
    pkg = import_youtube_download()
    patch_yt_dlp(monkeypatch, build_fake_ydl_class())

    with pytest.raises(Exception) as exc_info:
        pkg.fetch_video_metadata(
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ", timeout_seconds=bad_timeout
        )
    assert_download_error(exc_info.value, pkg.ErrorCode.INVALID_TIMEOUT)


def test_e08_fetch_video_metadata_maps_ytdlp_error_and_sanitizes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """E-08 / INV-07: yt-dlp failure maps to METADATA_FETCH_FAILED without leaking paths/tracebacks."""
    pkg = import_youtube_download()
    raw_err = yt_dlp.utils.DownloadError(
        "ERROR: Video unavailable at C:\\Users\\admin\\secret\\yt.py\n"
        "Traceback (most recent call last):\n  File '/home/user/app.py', line 42"
    )
    patch_yt_dlp(monkeypatch, build_fake_ydl_class(extract_error=raw_err))

    with pytest.raises(Exception) as exc_info:
        pkg.fetch_video_metadata("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    assert_download_error(exc_info.value, pkg.ErrorCode.METADATA_FETCH_FAILED)


def test_c03_e10_fetch_video_metadata_maps_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """C-03 / E-10 / INV-07: Timeout during metadata fetch maps to DOWNLOAD_TIMEOUT."""
    pkg = import_youtube_download()
    patch_yt_dlp(
        monkeypatch,
        build_fake_ydl_class(extract_error=TimeoutError("Read timed out at /tmp/sock")),
    )

    with pytest.raises(Exception) as exc_info:
        pkg.fetch_video_metadata(
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ", timeout_seconds=5
        )
    assert_download_error(exc_info.value, pkg.ErrorCode.DOWNLOAD_TIMEOUT)
