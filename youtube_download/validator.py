"""URL and request parameter validation (C-01, E-01..E-06, INV-01, INV-02)."""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from youtube_download.models import DownloadError, ErrorCode, MediaFormat

_MAX_URL_LENGTH = 2048
_ALLOWED_SCHEMES = frozenset({"http", "https"})
_ALLOWED_HOSTS = frozenset(
    {
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "music.youtube.com",
        "youtu.be",
    }
)
_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_VALID_BITRATES = frozenset({64, 96, 128, 192, 256, 320})


def validate_youtube_url(raw_url: str) -> str:
    """Validate and canonicalize a YouTube video URL to ``https://www.youtube.com/watch?v=<id>``."""
    if not isinstance(raw_url, str):
        raise DownloadError(ErrorCode.INVALID_URL, "Please enter a valid YouTube video URL.")

    stripped = raw_url.strip()
    if not stripped or len(stripped) > _MAX_URL_LENGTH:
        raise DownloadError(ErrorCode.INVALID_URL, "Please enter a valid YouTube video URL.")

    if stripped.startswith("-") or any(ch.isspace() or ord(ch) < 32 for ch in stripped):
        raise DownloadError(ErrorCode.INVALID_URL, "Please enter a valid YouTube video URL.")

    try:
        parsed = urlsplit(stripped)
    except ValueError as exc:
        raise DownloadError(
            ErrorCode.INVALID_URL, "Please enter a valid YouTube video URL."
        ) from exc

    if parsed.scheme.lower() not in _ALLOWED_SCHEMES:
        raise DownloadError(
            ErrorCode.INVALID_URL, "YouTube URL must use http or https scheme."
        )

    if parsed.username is not None or parsed.password is not None or parsed.port is not None:
        raise DownloadError(ErrorCode.INVALID_URL, "Please enter a valid YouTube video URL.")

    hostname = (parsed.hostname or "").lower()
    if hostname not in _ALLOWED_HOSTS:
        raise DownloadError(
            ErrorCode.INVALID_URL, "Only YouTube video URLs are supported."
        )

    video_id = _extract_video_id(hostname, parsed.path, parsed.query)
    if video_id is None:
        raise DownloadError(
            ErrorCode.INVALID_URL, "YouTube URL must reference a valid single video ID."
        )

    return f"https://www.youtube.com/watch?v={video_id}"


def _extract_video_id(hostname: str, path: str, query: str) -> str | None:
    """Extract an 11-character YouTube video ID from supported URL path shapes."""
    if hostname == "youtu.be":
        segments = [seg for seg in path.split("/") if seg]
        if len(segments) == 1 and _VIDEO_ID_RE.fullmatch(segments[0]):
            return segments[0]
        return None

    normalized_path = path.rstrip("/") or "/"
    if normalized_path == "/watch":
        params = parse_qs(query, keep_blank_values=False)
        v_values = params.get("v")
        if v_values and len(v_values) == 1 and _VIDEO_ID_RE.fullmatch(v_values[0]):
            return v_values[0]
        return None

    segments = [seg for seg in path.split("/") if seg]
    if len(segments) == 2 and segments[0] in {"shorts", "embed"}:
        if _VIDEO_ID_RE.fullmatch(segments[1]):
            return segments[1]

    return None


def validate_media_format(raw_format: object) -> MediaFormat:
    """Validate and coerce ``media_format`` to a ``MediaFormat`` enum member (E-02)."""
    if isinstance(raw_format, MediaFormat):
        return raw_format

    if isinstance(raw_format, str):
        normalized = raw_format.strip().lower()
        try:
            return MediaFormat(normalized)
        except ValueError as exc:
            raise DownloadError(
                ErrorCode.UNSUPPORTED_FORMAT,
                "Unsupported media format. Choose one of: mp3, m4a, wav, mp4.",
            ) from exc

    raise DownloadError(
        ErrorCode.UNSUPPORTED_FORMAT,
        "Unsupported media format. Choose one of: mp3, m4a, wav, mp4.",
    )


def validate_bitrate(media_format: MediaFormat, raw_bitrate: object) -> int | None:
    """Validate bitrate for ``mp3``/``m4a`` and normalize to ``None`` for ``wav``/``mp4``."""
    if media_format in (MediaFormat.WAV, MediaFormat.MP4):
        return None

    if (
        isinstance(raw_bitrate, bool)
        or not isinstance(raw_bitrate, int)
        or raw_bitrate not in _VALID_BITRATES
    ):
        raise DownloadError(
            ErrorCode.INVALID_BITRATE,
            "Audio bitrate must be one of 64, 96, 128, 192, 256, or 320 kbps.",
        )

    return raw_bitrate


def validate_output_dir(raw_output_dir: object) -> Path:
    """Validate, create, and verify writability of the target output directory (E-04)."""
    if not isinstance(raw_output_dir, (Path, str)):
        raise DownloadError(
            ErrorCode.INVALID_OUTPUT_DIR, "Output directory must be a valid directory path."
        )

    raw_str = os.fspath(raw_output_dir)
    if isinstance(raw_output_dir, str) and raw_str.strip() == "":
        raise DownloadError(
            ErrorCode.INVALID_OUTPUT_DIR, "Output directory path must not be empty."
        )

    if "\x00" in raw_str:
        raise DownloadError(
            ErrorCode.INVALID_OUTPUT_DIR, "Output directory path contains invalid characters."
        )

    try:
        resolved = Path(raw_output_dir).resolve()
    except (OSError, ValueError) as exc:
        raise DownloadError(
            ErrorCode.INVALID_OUTPUT_DIR, "Output directory path is invalid."
        ) from exc

    if resolved.exists() and not resolved.is_dir():
        raise DownloadError(
            ErrorCode.INVALID_OUTPUT_DIR, "Output directory path points to an existing file."
        )

    try:
        resolved.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryFile(dir=resolved):
            pass
    except OSError as exc:
        raise DownloadError(
            ErrorCode.INVALID_OUTPUT_DIR, "Output directory cannot be created or is not writable."
        ) from exc

    return resolved


def validate_timeout(
    timeout_seconds: object, *, min_seconds: int, max_seconds: int
) -> int:
    """Validate an integer (non-bool) timeout within ``[min_seconds, max_seconds]`` (E-05)."""
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int):
        raise DownloadError(
            ErrorCode.INVALID_TIMEOUT,
            f"Timeout must be an integer between {min_seconds} and {max_seconds} seconds.",
        )

    if not (min_seconds <= timeout_seconds <= max_seconds):
        raise DownloadError(
            ErrorCode.INVALID_TIMEOUT,
            f"Timeout must be between {min_seconds} and {max_seconds} seconds.",
        )

    return timeout_seconds


def validate_max_duration(max_duration_seconds: object) -> int:
    """Validate an integer (non-bool) max duration within ``[1, 43200]`` (E-06)."""
    if isinstance(max_duration_seconds, bool) or not isinstance(max_duration_seconds, int):
        raise DownloadError(
            ErrorCode.INVALID_MAX_DURATION,
            "Maximum duration must be an integer between 1 and 43200 seconds.",
        )

    if not (1 <= max_duration_seconds <= 43200):
        raise DownloadError(
            ErrorCode.INVALID_MAX_DURATION,
            "Maximum duration must be between 1 and 43200 seconds.",
        )

    return max_duration_seconds
