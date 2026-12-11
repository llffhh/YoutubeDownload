"""Locked smoke E2E tests covering primary user journeys J-01..J-04.

Reads ``APP_URL`` from the environment (default ``http://127.0.0.1:8501``) to
verify the live Streamlit server and exercises each primary user journey via
``streamlit.testing.v1.AppTest`` and stdlib ``urllib.request``.
"""

from __future__ import annotations

import os
import urllib.request
from pathlib import Path
from typing import Any

import pytest
from streamlit.testing.v1 import AppTest

from tests.acceptance.conftest import (
    REPO_ROOT,
    assert_sanitized_message,
    import_youtube_download,
)
from tests.acceptance.test_c05_streamlit_ui import (
    _collect_rendered_text,
    _find_bitrate_widgets,
    _find_button,
    _find_format_widget,
)

APP_PATH = REPO_ROOT / "app.py"
APP_URL = os.environ.get("APP_URL", "http://127.0.0.1:8501").rstrip("/")


def _assert_server_healthy() -> None:
    """Verify the deployed/local Streamlit server at APP_URL responds healthy."""
    health_url = f"{APP_URL}/_stcore/health"
    with urllib.request.urlopen(health_url, timeout=10) as resp:
        assert resp.status == 200
        body = resp.read().decode("utf-8", errors="replace").strip().lower()
        assert body == "ok"

    with urllib.request.urlopen(f"{APP_URL}/", timeout=10) as root_resp:
        assert root_resp.status == 200


def test_j01_smoke_preview_video_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    """J-01 (Preview Video Metadata): Server healthy; valid URL with playlist params previews metadata."""
    _assert_server_healthy()
    pkg = import_youtube_download()

    fake_meta = pkg.VideoMetadata(
        video_id="dQw4w9WgXcQ",
        title="Smoke Preview Video",
        uploader="Smoke Channel",
        duration_seconds=212,
        thumbnail_url="https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
        webpage_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    )
    monkeypatch.setattr(pkg, "fetch_video_metadata", lambda url, timeout_seconds=30: fake_meta)

    at = AppTest.from_file(str(APP_PATH), default_timeout=15)
    at.run()
    at.text_input[0].input(
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=PL123&index=1"
    ).run()
    _find_button(at, "preview").click().run()

    assert not at.exception
    rendered = _collect_rendered_text(at)
    assert "Smoke Preview Video" in rendered
    assert "Smoke Channel" in rendered


def test_j02_smoke_download_audio_as_mp3(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """J-02 (Download Audio as MP3): Server healthy; MP3 192kbps reaches 100% and exposes download_button."""
    _assert_server_healthy()
    pkg = import_youtube_download()

    mp3_file = tmp_path / "Smoke_Track_[192kbps].mp3"
    mp3_file.write_bytes(b"ID3_SMOKE_MP3_PAYLOAD")
    fake_meta = pkg.VideoMetadata(
        video_id="dQw4w9WgXcQ",
        title="Smoke Track",
        uploader="Smoke Artist",
        duration_seconds=180,
        thumbnail_url="https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
        webpage_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    )

    def _fake_download(request: Any, on_progress: Any = None) -> Any:
        if on_progress is not None:
            on_progress(pkg.ProgressEvent("downloading", 0.5, 512, 1024))
            on_progress(pkg.ProgressEvent("finished", 1.0, 1024, 1024))
        return pkg.DownloadResult(
            file_path=mp3_file,
            file_size_bytes=mp3_file.stat().st_size,
            media_format=pkg.MediaFormat.MP3,
            audio_bitrate_kbps=192,
            metadata=fake_meta,
        )

    monkeypatch.setattr(pkg, "download_media", _fake_download)

    at = AppTest.from_file(str(APP_PATH), default_timeout=15)
    at.run()
    at.text_input[0].input("https://www.youtube.com/watch?v=dQw4w9WgXcQ").run()
    fmt_widget = _find_format_widget(at)
    mp3_opt = next(o for o in fmt_widget.options if str(o).lower() == "mp3")
    fmt_widget.select(mp3_opt).run()
    _find_button(at, "download").click().run()

    assert not at.exception
    assert len(at.download_button) >= 1


def test_j03_smoke_download_video_as_mp4(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """J-03 (Download Video as MP4): Server healthy; MP4 hides bitrate selector and exposes download_button."""
    _assert_server_healthy()
    pkg = import_youtube_download()

    mp4_file = tmp_path / "Smoke_Video.mp4"
    mp4_file.write_bytes(b"\x00\x00\x00\x18ftypmp42SMOKE_MP4")
    fake_meta = pkg.VideoMetadata(
        video_id="dQw4w9WgXcQ",
        title="Smoke Video",
        uploader="Smoke Creator",
        duration_seconds=95,
        thumbnail_url="https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
        webpage_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    )

    def _fake_download(request: Any, on_progress: Any = None) -> Any:
        if on_progress is not None:
            on_progress(pkg.ProgressEvent("finished", 1.0, 2048, 2048))
        return pkg.DownloadResult(
            file_path=mp4_file,
            file_size_bytes=mp4_file.stat().st_size,
            media_format=pkg.MediaFormat.MP4,
            audio_bitrate_kbps=None,
            metadata=fake_meta,
        )

    monkeypatch.setattr(pkg, "download_media", _fake_download)

    at = AppTest.from_file(str(APP_PATH), default_timeout=15)
    at.run()
    at.text_input[0].input("https://www.youtube.com/watch?v=dQw4w9WgXcQ").run()
    fmt_widget = _find_format_widget(at)
    mp4_opt = next(o for o in fmt_widget.options if str(o).lower() == "mp4")
    fmt_widget.select(mp4_opt).run()
    assert len(_find_bitrate_widgets(at)) == 0
    _find_button(at, "download").click().run()

    assert not at.exception
    assert len(at.download_button) >= 1


@pytest.mark.parametrize(
    "bad_url",
    ["--exec calc", "https://example.com/watch?v=12345678901"],
)
def test_j04_smoke_sanitized_error_on_invalid_url(bad_url: str) -> None:
    """J-04 (Sanitized Error on Invalid URL): Server healthy; invalid/flag URL shows sanitized alert."""
    _assert_server_healthy()
    import_youtube_download()

    at = AppTest.from_file(str(APP_PATH), default_timeout=15)
    at.run()
    at.text_input[0].input(bad_url).run()
    _find_button(at, "preview").click().run()

    assert not at.exception
    assert len(at.error) >= 1
    for err_elem in at.error:
        assert_sanitized_message(str(err_elem.value))
