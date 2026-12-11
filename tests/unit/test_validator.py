"""Unit tests for URL & Request Validator and sanitization helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from youtube_download.models import DownloadError, ErrorCode, MediaFormat
from youtube_download.sanitize import sanitize_error_message, sanitize_filename_stem
from youtube_download.validator import (
    validate_bitrate,
    validate_max_duration,
    validate_media_format,
    validate_output_dir,
    validate_timeout,
    validate_youtube_url,
)


@pytest.mark.parametrize(
    "raw_url",
    [
        "https://user:pass@www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com:8443/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ&v=aB1_cD2-eF3",
        "https://www.youtube.com/shorts/dQw4w9WgXcQ/extra",
        "https://youtu.be/dQw4w9WgXcQ/extra",
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ\n--evil",
        "https://[::1]/watch?v=dQw4w9WgXcQ",
    ],
)
def test_validate_youtube_url_rejects_malformed_and_injection_shapes(raw_url: str) -> None:
    with pytest.raises(DownloadError) as exc_info:
        validate_youtube_url(raw_url)
    assert exc_info.value.code == ErrorCode.INVALID_URL


def test_validate_youtube_url_handles_value_error_on_urlsplit() -> None:
    with pytest.raises(DownloadError) as exc_info:
        validate_youtube_url("https://[invalid-ipv6/watch?v=dQw4w9WgXcQ")
    assert exc_info.value.code == ErrorCode.INVALID_URL


@pytest.mark.parametrize(
    "raw_fmt,expected",
    [
        (MediaFormat.MP3, MediaFormat.MP3),
        ("mp3", MediaFormat.MP3),
        ("  M4A ", MediaFormat.M4A),
        ("WaV", MediaFormat.WAV),
        ("MP4", MediaFormat.MP4),
    ],
)
def test_validate_media_format_accepts_valid_inputs(raw_fmt: Any, expected: MediaFormat) -> None:
    assert validate_media_format(raw_fmt) == expected


@pytest.mark.parametrize("bad_fmt", ["aac", "webm", 42, None, []])
def test_validate_media_format_rejects_invalid_inputs(bad_fmt: Any) -> None:
    with pytest.raises(DownloadError) as exc_info:
        validate_media_format(bad_fmt)
    assert exc_info.value.code == ErrorCode.UNSUPPORTED_FORMAT


@pytest.mark.parametrize("bitrate", [64, 96, 128, 192, 256, 320])
def test_validate_bitrate_accepts_allowed_values_for_lossy_audio(bitrate: int) -> None:
    assert validate_bitrate(MediaFormat.MP3, bitrate) == bitrate
    assert validate_bitrate(MediaFormat.M4A, bitrate) == bitrate


@pytest.mark.parametrize("fmt", [MediaFormat.WAV, MediaFormat.MP4])
def test_validate_bitrate_normalizes_to_none_for_wav_and_mp4(fmt: MediaFormat) -> None:
    assert validate_bitrate(fmt, 192) is None
    assert validate_bitrate(fmt, None) is None
    assert validate_bitrate(fmt, "invalid") is None


@pytest.mark.parametrize("bad_bitrate", [None, True, False, 192.0, "192", 160, -1])
def test_validate_bitrate_rejects_invalid_values(bad_bitrate: Any) -> None:
    with pytest.raises(DownloadError) as exc_info:
        validate_bitrate(MediaFormat.M4A, bad_bitrate)
    assert exc_info.value.code == ErrorCode.INVALID_BITRATE


def test_validate_output_dir_creates_missing_dir_and_rejects_bad_inputs(tmp_path: Path) -> None:
    target = tmp_path / "nested" / "downloads"
    resolved = validate_output_dir(target)
    assert resolved == target.resolve()
    assert resolved.is_dir()

    for bad in ("", "   ", "bad\x00path", 123, None):
        with pytest.raises(DownloadError) as exc_info:
            validate_output_dir(bad)
        assert exc_info.value.code == ErrorCode.INVALID_OUTPUT_DIR


def test_validate_output_dir_rejects_unwritable_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _raise_oserror(*_args: Any, **_kwargs: Any) -> Any:
        raise PermissionError("Access denied at C:\\secret")

    monkeypatch.setattr("tempfile.TemporaryFile", _raise_oserror)
    with pytest.raises(DownloadError) as exc_info:
        validate_output_dir(tmp_path / "locked")
    assert exc_info.value.code == ErrorCode.INVALID_OUTPUT_DIR
    assert "C:\\" not in exc_info.value.message


def test_validate_timeout_and_max_duration_boundaries() -> None:
    assert validate_timeout(1, min_seconds=1, max_seconds=120) == 1
    assert validate_timeout(120, min_seconds=1, max_seconds=120) == 120
    assert validate_max_duration(1) == 1
    assert validate_max_duration(43200) == 43200

    for bad in (0, 121, True, False, 10.0, "10"):
        with pytest.raises(DownloadError) as exc_info:
            validate_timeout(bad, min_seconds=1, max_seconds=120)
        assert exc_info.value.code == ErrorCode.INVALID_TIMEOUT

    for bad in (0, 43201, True, False, 60.0, "60"):
        with pytest.raises(DownloadError) as exc_info:
            validate_max_duration(bad)
        assert exc_info.value.code == ErrorCode.INVALID_MAX_DURATION


def test_sanitize_error_message_strips_paths_and_tracebacks() -> None:
    msg = (
        "ERROR: Download failed for C:\\Users\\dev\\file.py and /home/dev/app.py\n"
        "Traceback (most recent call last):\n  File '/tmp/x.py', line 1"
    )
    sanitized = sanitize_error_message(msg, "Fallback error.")
    assert "C:\\" not in sanitized
    assert "/home/" not in sanitized
    assert "/tmp/" not in sanitized
    assert "Traceback (most recent call last)" not in sanitized

    assert sanitize_error_message(r"C:\only\a\path", "Fallback error.") == "Fallback error."
    assert sanitize_error_message("", "Fallback error.") == "Fallback error."


def test_sanitize_filename_stem_handles_reserved_names_and_truncation() -> None:
    assert sanitize_filename_stem("CON") == "CON_media"
    assert sanitize_filename_stem("aux") == "aux_media"
    assert sanitize_filename_stem("../../etc/passwd") == "etc_passwd"
    assert sanitize_filename_stem("...") == "video"
    long_title = "A" * 200
    assert len(sanitize_filename_stem(long_title)) <= 120
