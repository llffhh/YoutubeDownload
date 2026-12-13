"""Unit tests for the FFmpeg Resolver component."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from youtube_download.ffmpeg import resolve_ffmpeg_location
from youtube_download.models import DownloadError, ErrorCode


def _create_ffmpeg_binary(directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    name = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    binary = directory / name
    binary.write_bytes(b"fake-ffmpeg")
    if os.name != "nt":
        binary.chmod(0o755)
    return binary


def test_resolve_ffmpeg_location_supports_custom_env_var(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ffmpeg_dir = tmp_path / "custom_bin"
    _create_ffmpeg_binary(ffmpeg_dir)
    monkeypatch.setenv("CUSTOM_FFMPEG_DIR", str(ffmpeg_dir))
    monkeypatch.setattr(shutil, "which", lambda _name: None)

    assert resolve_ffmpeg_location(env_var="CUSTOM_FFMPEG_DIR") == ffmpeg_dir.resolve()


def test_resolve_ffmpeg_location_rejects_non_ffmpeg_executable_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    other_file = tmp_path / "not_ffmpeg.exe"
    other_file.write_bytes(b"binary")
    monkeypatch.setenv("FFMPEG_LOCATION", str(other_file))
    monkeypatch.setattr(shutil, "which", lambda _name: None)

    with pytest.raises(DownloadError) as exc_info:
        resolve_ffmpeg_location()
    assert exc_info.value.code == ErrorCode.FFMPEG_NOT_FOUND


def test_resolve_ffmpeg_location_rejects_null_byte_in_env_var(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(os, "environ", {"FFMPEG_LOCATION": "bad\x00path"})
    monkeypatch.setattr(shutil, "which", lambda _name: None)

    with pytest.raises(DownloadError) as exc_info:
        resolve_ffmpeg_location()
    assert exc_info.value.code == ErrorCode.FFMPEG_NOT_FOUND


def test_resolve_ffmpeg_location_falls_back_when_env_is_whitespace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ffmpeg_dir = tmp_path / "path_bin"
    binary = _create_ffmpeg_binary(ffmpeg_dir)
    monkeypatch.setenv("FFMPEG_LOCATION", "   ")
    monkeypatch.setattr(shutil, "which", lambda name: str(binary) if name == "ffmpeg" else None)

    assert resolve_ffmpeg_location() == ffmpeg_dir.resolve()
