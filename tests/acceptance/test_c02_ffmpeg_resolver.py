"""Locked acceptance tests for C-02 (FFmpeg resolver), E-07, INV-03, and INV-07."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from tests.acceptance.conftest import (
    assert_download_error,
    import_youtube_download,
    make_fake_ffmpeg_dir,
)


def test_c02_resolve_ffmpeg_location_from_env_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """C-02 / INV-03: Resolves FFmpeg directory from FFMPEG_LOCATION pointing to a directory."""
    pkg = import_youtube_download()
    ffmpeg_dir = make_fake_ffmpeg_dir(tmp_path, "env_dir")
    monkeypatch.setenv("FFMPEG_LOCATION", str(ffmpeg_dir))
    monkeypatch.setattr(shutil, "which", lambda _name: None)

    resolved = pkg.resolve_ffmpeg_location()
    assert isinstance(resolved, Path)
    assert resolved.resolve() == ffmpeg_dir.resolve()
    assert resolved.is_dir()
    binary = resolved / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
    assert binary.is_file()


def test_c02_resolve_ffmpeg_location_from_env_executable_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """C-02 / INV-03: When FFMPEG_LOCATION points directly to ffmpeg binary, returns its parent dir."""
    pkg = import_youtube_download()
    ffmpeg_dir = make_fake_ffmpeg_dir(tmp_path, "env_file")
    binary = ffmpeg_dir / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
    monkeypatch.setenv("FFMPEG_LOCATION", str(binary))
    monkeypatch.setattr(shutil, "which", lambda _name: None)

    resolved = pkg.resolve_ffmpeg_location()
    assert isinstance(resolved, Path)
    assert resolved.resolve() == ffmpeg_dir.resolve()
    assert resolved.is_dir()


def test_c02_resolve_ffmpeg_location_falls_back_to_system_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """C-02 / INV-03: Falls back to shutil.which('ffmpeg') when env var is unset."""
    pkg = import_youtube_download()
    ffmpeg_dir = make_fake_ffmpeg_dir(tmp_path, "path_dir")
    binary = ffmpeg_dir / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
    monkeypatch.delenv("FFMPEG_LOCATION", raising=False)
    monkeypatch.setattr(shutil, "which", lambda name: str(binary) if name == "ffmpeg" else None)

    resolved = pkg.resolve_ffmpeg_location()
    assert isinstance(resolved, Path)
    assert resolved.resolve() == ffmpeg_dir.resolve()
    assert resolved.is_dir()


def test_inv03_resolve_ffmpeg_location_verifies_executable_integrity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """INV-03: Existing directory without an ffmpeg binary is rejected with FFMPEG_NOT_FOUND."""
    pkg = import_youtube_download()
    empty_dir = tmp_path / "empty_ffmpeg_dir"
    empty_dir.mkdir()
    monkeypatch.setenv("FFMPEG_LOCATION", str(empty_dir))
    monkeypatch.setattr(shutil, "which", lambda _name: None)

    with pytest.raises(Exception) as exc_info:
        pkg.resolve_ffmpeg_location()
    assert_download_error(exc_info.value, pkg.ErrorCode.FFMPEG_NOT_FOUND)


def test_e07_resolve_ffmpeg_location_raises_when_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """E-07 / INV-07: Missing FFmpeg in env var and PATH raises sanitized FFMPEG_NOT_FOUND."""
    pkg = import_youtube_download()
    monkeypatch.setenv("FFMPEG_LOCATION", r"C:\nonexistent\secret\ffmpeg\bin")
    monkeypatch.setattr(shutil, "which", lambda _name: None)

    with pytest.raises(Exception) as exc_info:
        pkg.resolve_ffmpeg_location()
    assert_download_error(exc_info.value, pkg.ErrorCode.FFMPEG_NOT_FOUND)
