"""Unit tests for the Streamlit UI entrypoint (``app.py``)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from streamlit.testing.v1 import AppTest

import app as app_module
import youtube_download
from tests.acceptance.conftest import assert_sanitized_message
from tests.acceptance.test_c05_streamlit_ui import (
    _find_bitrate_widgets,
    _find_button,
    _find_format_widget,
)

APP_PATH = Path(app_module.__file__).resolve()


@pytest.mark.parametrize(
    "seconds,expected",
    [
        (0, "0:00"),
        (5, "0:05"),
        (125, "2:05"),
        (3661, "1:01:01"),
        (-10, "0:00"),
    ],
)
def test_format_duration_formats_hms_and_ms(seconds: int, expected: str) -> None:
    assert app_module.format_duration(seconds) == expected


def test_ui_toggles_bitrate_for_m4a_and_wav() -> None:
    at = AppTest.from_file(str(APP_PATH), default_timeout=15)
    at.run()

    fmt_widget = _find_format_widget(at)
    m4a_opt = next(o for o in fmt_widget.options if str(o).lower() == "m4a")
    fmt_widget.select(m4a_opt).run()
    assert len(_find_bitrate_widgets(at)) == 1

    fmt_widget = _find_format_widget(at)
    wav_opt = next(o for o in fmt_widget.options if str(o).lower() == "wav")
    fmt_widget.select(wav_opt).run()
    assert len(_find_bitrate_widgets(at)) == 0


def test_ui_rerun_preserves_download_button_without_redownloading(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_file = tmp_path / "Track_[192kbps].mp3"
    fake_file.write_bytes(b"MP3_BYTES")
    fake_meta = youtube_download.VideoMetadata(
        video_id="dQw4w9WgXcQ",
        title="Track",
        uploader="Artist",
        duration_seconds=60,
        thumbnail_url=None,
        webpage_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    )

    calls = 0

    def _fake_download(request: Any, on_progress: Any = None) -> youtube_download.DownloadResult:
        nonlocal calls
        calls += 1
        if on_progress is not None:
            on_progress(youtube_download.ProgressEvent("finished", 1.0, 9, 9))
        return youtube_download.DownloadResult(
            file_path=fake_file,
            file_size_bytes=9,
            media_format=youtube_download.MediaFormat.MP3,
            audio_bitrate_kbps=192,
            metadata=fake_meta,
        )

    monkeypatch.setattr(youtube_download, "download_media", _fake_download)

    at = AppTest.from_file(str(APP_PATH), default_timeout=15)
    at.run()
    at.text_input[0].input("https://www.youtube.com/watch?v=dQw4w9WgXcQ").run()
    _find_button(at, "download").click().run()
    assert calls == 1
    assert len(at.download_button) == 1

    # Simulate a Streamlit rerun (e.g. clicking st.download_button or changing format)
    at.run()
    assert calls == 1
    assert len(at.download_button) == 1


def test_ui_sanitizes_unexpected_exceptions_on_preview_and_download(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _boom_preview(_url: str, timeout_seconds: int = 30) -> Any:
        raise RuntimeError(r"Leaky C:\Users\secret\internal.py")

    def _boom_download(_req: Any, on_progress: Any = None) -> Any:
        raise RuntimeError("/home/secret/internal.py failure")

    monkeypatch.setattr(youtube_download, "fetch_video_metadata", _boom_preview)
    monkeypatch.setattr(youtube_download, "download_media", _boom_download)

    at = AppTest.from_file(str(APP_PATH), default_timeout=15)
    at.run()
    at.text_input[0].input("https://www.youtube.com/watch?v=dQw4w9WgXcQ").run()

    _find_button(at, "preview").click().run()
    assert not at.exception
    assert len(at.error) == 1
    assert_sanitized_message(str(at.error[0].value))

    _find_button(at, "download").click().run()
    assert not at.exception
    assert len(at.error) == 1
    assert_sanitized_message(str(at.error[0].value))
