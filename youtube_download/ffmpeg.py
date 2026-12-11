"""Cross-platform FFmpeg binary resolver (C-02, E-07, INV-03)."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from youtube_download.models import DownloadError, ErrorCode

_FFMPEG_BINARY_NAME = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
_ACCEPTED_BINARY_NAMES = frozenset({"ffmpeg", "ffmpeg.exe"})


def _is_executable_ffmpeg(candidate: Path) -> bool:
    """Return True if ``candidate`` is an existing executable ffmpeg binary."""
    try:
        if not candidate.is_file():
            return False
    except OSError:
        return False

    if candidate.name.lower() not in _ACCEPTED_BINARY_NAMES:
        return False

    if os.name != "nt" and not os.access(candidate, os.X_OK):
        return False

    return True


def resolve_ffmpeg_location(env_var: str = "FFMPEG_LOCATION") -> Path:
    """Resolve the directory containing an executable ``ffmpeg`` binary (C-02)."""
    env_value = os.environ.get(env_var, "").strip()
    if env_value:
        if "\x00" in env_value:
            raise DownloadError(
                ErrorCode.FFMPEG_NOT_FOUND,
                "FFmpeg executable was not found in the configured location.",
            )
        candidate = Path(env_value)
        try:
            if candidate.is_dir():
                binary = candidate / _FFMPEG_BINARY_NAME
                if _is_executable_ffmpeg(binary):
                    return candidate.resolve()
            elif _is_executable_ffmpeg(candidate):
                return candidate.parent.resolve()
        except OSError as exc:
            raise DownloadError(
                ErrorCode.FFMPEG_NOT_FOUND,
                "FFmpeg executable was not found in the configured location.",
            ) from exc

        raise DownloadError(
            ErrorCode.FFMPEG_NOT_FOUND,
            "FFmpeg executable was not found in the configured location.",
        )

    which_path = shutil.which("ffmpeg")
    if which_path:
        binary = Path(which_path)
        if _is_executable_ffmpeg(binary):
            return binary.parent.resolve()

    raise DownloadError(
        ErrorCode.FFMPEG_NOT_FOUND,
        "FFmpeg executable was not found. Configure FFMPEG_LOCATION or add ffmpeg to PATH.",
    )
