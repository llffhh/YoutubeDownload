"""Domain types and public contracts for ``youtube_download``."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


class MediaFormat(StrEnum):
    """Supported output media formats."""

    MP3 = "mp3"
    M4A = "m4a"
    WAV = "wav"
    MP4 = "mp4"


class ErrorCode(StrEnum):
    """Closed error taxonomy for ``youtube_download`` (E-01..E-12)."""

    INVALID_URL = "INVALID_URL"
    UNSUPPORTED_FORMAT = "UNSUPPORTED_FORMAT"
    INVALID_BITRATE = "INVALID_BITRATE"
    INVALID_OUTPUT_DIR = "INVALID_OUTPUT_DIR"
    INVALID_TIMEOUT = "INVALID_TIMEOUT"
    INVALID_MAX_DURATION = "INVALID_MAX_DURATION"
    FFMPEG_NOT_FOUND = "FFMPEG_NOT_FOUND"
    METADATA_FETCH_FAILED = "METADATA_FETCH_FAILED"
    MEDIA_TOO_LONG = "MEDIA_TOO_LONG"
    DOWNLOAD_TIMEOUT = "DOWNLOAD_TIMEOUT"
    DOWNLOAD_FAILED = "DOWNLOAD_FAILED"
    POSTPROCESS_FAILED = "POSTPROCESS_FAILED"


@dataclass(frozen=True)
class DownloadError(Exception):
    """Typed, sanitized domain error raised across core boundaries."""

    code: ErrorCode
    message: str

    def __post_init__(self) -> None:
        super().__init__(self.message)

    def __str__(self) -> str:
        return self.message


@dataclass(frozen=True)
class VideoMetadata:
    """Extracted single-video metadata returned by ``fetch_video_metadata``."""

    video_id: str
    title: str
    uploader: str
    duration_seconds: int
    thumbnail_url: str | None
    webpage_url: str


@dataclass(frozen=True)
class ProgressEvent:
    """Structured progress update emitted during ``download_media``."""

    status: str
    percent: float
    downloaded_bytes: int
    total_bytes: int | None


@dataclass(frozen=True)
class DownloadRequest:
    """Validated input specification for ``download_media``."""

    url: str
    media_format: MediaFormat = MediaFormat.MP3
    audio_bitrate_kbps: int | None = 192
    output_dir: Path = Path("downloads")
    timeout_seconds: int = 300
    max_duration_seconds: int = 7200


@dataclass(frozen=True)
class DownloadResult:
    """Completed media artifact descriptor returned by ``download_media``."""

    file_path: Path
    file_size_bytes: int
    media_format: MediaFormat
    audio_bitrate_kbps: int | None
    metadata: VideoMetadata


ProgressCallback = Callable[[ProgressEvent], None]
