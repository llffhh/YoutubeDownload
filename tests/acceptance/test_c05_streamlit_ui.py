"""Locked acceptance tests for C-05 (Streamlit UI entrypoint app.py) using AppTest."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from streamlit.testing.v1 import AppTest

from tests.acceptance.conftest import (
    REPO_ROOT,
    assert_sanitized_message,
    import_youtube_download,
)

APP_PATH = REPO_ROOT / "app.py"


def _find_format_widget(at: AppTest) -> Any:
    """Locate the format selector widget (selectbox or radio) containing mp3/m4a/wav/mp4."""
    for collection in (at.selectbox, at.radio):
        for widget in collection:
            opts = {str(o).lower() for o in widget.options}
            if {"mp3", "m4a", "wav", "mp4"}.issubset(opts):
                return widget
    raise AssertionError("No format selector widget with options {mp3, m4a, wav, mp4} found")


def _find_bitrate_widgets(at: AppTest) -> list[Any]:
    """Locate any audio bitrate selector widget (selectbox, radio, or select_slider)."""
    found: list[Any] = []
    for collection in (at.selectbox, at.radio, at.select_slider):
        for widget in collection:
            opts_str = " ".join(str(o) for o in widget.options)
            if "192" in opts_str and "320" in opts_str:
                found.append(widget)
    return found


def _find_button(at: AppTest, keyword: str) -> Any:
    """Locate a standard Streamlit button whose label contains ``keyword`` (case-insensitive)."""
    kw = keyword.lower()
    for btn in at.button:
        if kw in btn.label.lower():
            return btn
    raise AssertionError(f"No button matching {keyword!r} found; buttons={[b.label for b in at.button]}")


def _collect_rendered_text(at: AppTest) -> str:
    """Collect visible text across standard Streamlit display elements."""
    parts: list[str] = []
    for attr in ("title", "header", "subheader", "markdown", "text", "caption", "info", "success", "warning"):
        for elem in getattr(at, attr, []):
            val = getattr(elem, "value", "")
            if val:
                parts.append(str(val))
    for metric in getattr(at, "metric", []):
        parts.append(f"{getattr(metric, 'label', '')} {getattr(metric, 'value', '')}")
    return "\n".join(parts)


def test_c05_ui_renders_controls_and_toggles_bitrate_by_format() -> None:
    """C-05: app.py renders URL input, format selector, Preview/Download buttons, and toggles bitrate for mp3/m4a vs wav/mp4."""
    import_youtube_download()
    assert APP_PATH.is_file(), f"Missing Streamlit entrypoint: {APP_PATH}"

    at = AppTest.from_file(str(APP_PATH), default_timeout=15)
    at.run()
    assert not at.exception, f"Unhandled exception on initial render: {at.exception}"

    assert len(at.text_input) >= 1, "Expected YouTube URL text_input"
    fmt_widget = _find_format_widget(at)
    _find_button(at, "preview")
    _find_button(at, "download")

    # Select mp3 -> bitrate selector must be displayed
    mp3_opt = next(o for o in fmt_widget.options if str(o).lower() == "mp3")
    fmt_widget.select(mp3_opt).run()
    assert len(_find_bitrate_widgets(at)) >= 1, "Bitrate selector must be shown for mp3"

    # Select mp4 -> bitrate selector must be hidden
    fmt_widget = _find_format_widget(at)
    mp4_opt = next(o for o in fmt_widget.options if str(o).lower() == "mp4")
    fmt_widget.select(mp4_opt).run()
    assert len(_find_bitrate_widgets(at)) == 0, "Bitrate selector must be hidden for mp4"


def test_c05_ui_preview_video_displays_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    """C-05: Clicking 'Preview Video' calls fetch_video_metadata and renders title, uploader, duration, thumbnail."""
    pkg = import_youtube_download()
    assert APP_PATH.is_file(), f"Missing Streamlit entrypoint: {APP_PATH}"

    fake_meta = pkg.VideoMetadata(
        video_id="dQw4w9WgXcQ",
        title="Mock Preview Title",
        uploader="Mock Channel",
        duration_seconds=125,
        thumbnail_url="https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
        webpage_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    )
    monkeypatch.setattr(pkg, "fetch_video_metadata", lambda url, timeout_seconds=30: fake_meta)

    at = AppTest.from_file(str(APP_PATH), default_timeout=15)
    at.run()
    at.text_input[0].input("https://www.youtube.com/watch?v=dQw4w9WgXcQ").run()
    _find_button(at, "preview").click().run()

    assert not at.exception, f"Unhandled exception during preview: {at.exception}"
    rendered = _collect_rendered_text(at)
    assert "Mock Preview Title" in rendered
    assert "Mock Channel" in rendered
    assert ("2:05" in rendered) or ("02:05" in rendered) or ("125" in rendered)
    assert len(at.image) >= 1 or "hqdefault.jpg" in rendered


def test_c05_ui_download_serves_browser_download_button(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """C-05: Clicking 'Download' invokes download_media with progress and renders st.download_button."""
    pkg = import_youtube_download()
    assert APP_PATH.is_file(), f"Missing Streamlit entrypoint: {APP_PATH}"

    fake_file = tmp_path / "Mock_Song_[192kbps].mp3"
    fake_file.write_bytes(b"FAKE_MP3_BYTES_12345")
    fake_meta = pkg.VideoMetadata(
        video_id="dQw4w9WgXcQ",
        title="Mock Song",
        uploader="Mock Artist",
        duration_seconds=180,
        thumbnail_url="https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
        webpage_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    )

    def _fake_download(request: Any, on_progress: Any = None) -> Any:
        if on_progress is not None:
            on_progress(pkg.ProgressEvent("downloading", 0.5, 500, 1000))
            on_progress(pkg.ProgressEvent("finished", 1.0, 1000, 1000))
        return pkg.DownloadResult(
            file_path=fake_file,
            file_size_bytes=fake_file.stat().st_size,
            media_format=pkg.MediaFormat.MP3,
            audio_bitrate_kbps=192,
            metadata=fake_meta,
        )

    monkeypatch.setattr(pkg, "download_media", _fake_download)

    at = AppTest.from_file(str(APP_PATH), default_timeout=15)
    at.run()
    at.text_input[0].input("https://www.youtube.com/watch?v=dQw4w9WgXcQ").run()
    _find_button(at, "download").click().run()

    assert not at.exception, f"Unhandled exception during download: {at.exception}"
    assert len(at.download_button) >= 1, "Expected st.download_button after successful download"


def test_c05_ui_displays_sanitized_error_alert_on_download_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """C-05 / INV-07: Core DownloadError renders a sanitized st.error alert without unhandled exceptions."""
    pkg = import_youtube_download()
    assert APP_PATH.is_file(), f"Missing Streamlit entrypoint: {APP_PATH}"

    def _fail_preview(url: str, timeout_seconds: int = 30) -> Any:
        raise pkg.DownloadError(
            code=pkg.ErrorCode.INVALID_URL,
            message="Please enter a valid YouTube video URL.",
        )

    monkeypatch.setattr(pkg, "fetch_video_metadata", _fail_preview)

    at = AppTest.from_file(str(APP_PATH), default_timeout=15)
    at.run()
    at.text_input[0].input("--exec calc").run()
    _find_button(at, "preview").click().run()

    assert not at.exception, f"Unhandled exception on invalid URL: {at.exception}"
    assert len(at.error) >= 1, "Expected sanitized error alert in UI"
    for err_elem in at.error:
        assert_sanitized_message(str(err_elem.value))
