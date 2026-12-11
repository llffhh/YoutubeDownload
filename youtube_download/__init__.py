"""Public interface for the ``youtube_download`` core package."""

from youtube_download.downloader import download_media, fetch_video_metadata
from youtube_download.ffmpeg import resolve_ffmpeg_location
from youtube_download.models import (
    DownloadError,
    DownloadRequest,
    DownloadResult,
    ErrorCode,
    MediaFormat,
    ProgressCallback,
    ProgressEvent,
    VideoMetadata,
)
from youtube_download.validator import validate_youtube_url

__all__ = [
    "DownloadError",
    "DownloadRequest",
    "DownloadResult",
    "ErrorCode",
    "MediaFormat",
    "ProgressCallback",
    "ProgressEvent",
    "VideoMetadata",
    "download_media",
    "fetch_video_metadata",
    "resolve_ffmpeg_location",
    "validate_youtube_url",
]
