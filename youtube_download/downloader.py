"""Media metadata extraction and download service via yt-dlp Python API (C-03, C-04)."""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

import yt_dlp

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
from youtube_download.sanitize import sanitize_error_message, sanitize_filename_stem
from youtube_download.validator import (
    validate_bitrate,
    validate_max_duration,
    validate_media_format,
    validate_output_dir,
    validate_timeout,
    validate_youtube_url,
)

logger = logging.getLogger(__name__)


def _has_timeout_cause(exc: BaseException) -> bool:
    """Return True if ``exc`` or its cause chain represents a timeout."""
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if isinstance(current, TimeoutError):
            return True
        current = current.__cause__ or current.__context__
    return False


def _extract_video_id_from_canonical(canonical_url: str) -> str:
    return canonical_url.rsplit("v=", maxsplit=1)[-1]


def _build_metadata(info: dict[str, Any], canonical_url: str) -> VideoMetadata:
    """Map a ``yt-dlp`` info dictionary to ``VideoMetadata``."""
    raw_id = info.get("id")
    video_id = str(raw_id) if raw_id else _extract_video_id_from_canonical(canonical_url)

    raw_title = info.get("title")
    title = str(raw_title) if raw_title else "Untitled Video"

    raw_uploader = info.get("uploader") or info.get("channel")
    uploader = str(raw_uploader) if raw_uploader else "Unknown Uploader"

    raw_duration = info.get("duration")
    try:
        duration_seconds = max(0, int(raw_duration)) if raw_duration is not None else 0
    except (TypeError, ValueError):
        duration_seconds = 0

    raw_thumb = info.get("thumbnail")
    thumbnail_url = str(raw_thumb) if raw_thumb else None

    return VideoMetadata(
        video_id=video_id,
        title=title,
        uploader=uploader,
        duration_seconds=duration_seconds,
        thumbnail_url=thumbnail_url,
        webpage_url=canonical_url,
    )


def _extract_info_readonly(canonical_url: str, timeout_seconds: int) -> dict[str, Any]:
    """Fetch single-video info without downloading media files."""
    opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "skip_download": True,
        "socket_timeout": timeout_seconds,
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(canonical_url, download=False)
    except DownloadError:
        raise
    except TimeoutError as exc:
        logger.warning("Metadata fetch timed out: %s", type(exc).__name__)
        raise DownloadError(
            ErrorCode.DOWNLOAD_TIMEOUT,
            "Fetching video metadata timed out. Please try again.",
        ) from exc
    except Exception as exc:
        if _has_timeout_cause(exc):
            logger.warning("Metadata fetch timed out via cause: %s", type(exc).__name__)
            raise DownloadError(
                ErrorCode.DOWNLOAD_TIMEOUT,
                "Fetching video metadata timed out. Please try again.",
            ) from exc
        logger.warning("Metadata fetch failed: %s", type(exc).__name__)
        raise DownloadError(
            ErrorCode.METADATA_FETCH_FAILED,
            sanitize_error_message(
                str(exc), "Failed to fetch video metadata from YouTube."
            ),
        ) from exc

    if not isinstance(info, dict):
        raise DownloadError(
            ErrorCode.METADATA_FETCH_FAILED,
            "YouTube returned an invalid metadata payload.",
        )
    return info


def fetch_video_metadata(url: str, timeout_seconds: int = 30) -> VideoMetadata:
    """Retrieve single-video metadata via ``yt-dlp`` without downloading media (C-03)."""
    canonical_url = validate_youtube_url(url)
    validated_timeout = validate_timeout(timeout_seconds, min_seconds=1, max_seconds=120)
    info = _extract_info_readonly(canonical_url, validated_timeout)
    return _build_metadata(info, canonical_url)


def _build_download_ydl_opts(
    *,
    media_format: MediaFormat,
    bitrate: int | None,
    output_dir: Path,
    file_stem: str,
    ffmpeg_dir: Path,
    timeout_seconds: int,
    progress_hook: Any,
    postprocessor_hook: Any,
) -> dict[str, Any]:
    """Construct hardened ``yt_dlp.YoutubeDL`` options for single-video download."""
    opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "noplaylist": True,
        "overwrites": True,
        "restrictfilenames": True,
        "ffmpeg_location": str(ffmpeg_dir),
        "paths": {"home": str(output_dir)},
        "outtmpl": {"default": f"{file_stem}.%(ext)s"},
        "socket_timeout": min(timeout_seconds, 60),
        "progress_hooks": [progress_hook],
        "postprocessor_hooks": [postprocessor_hook],
    }

    if media_format in (MediaFormat.MP3, MediaFormat.M4A):
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": media_format.value,
                "preferredquality": f"{bitrate}K",
            }
        ]
    elif media_format == MediaFormat.WAV:
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "wav",
            }
        ]
    else:  # MediaFormat.MP4
        opts["format"] = "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best"
        opts["merge_output_format"] = "mp4"

    return opts


def _snapshot_temp_artifacts(output_dir: Path) -> set[Path]:
    """Capture pre-existing temporary artifacts so cleanup only touches new fragments."""
    existing: set[Path] = set()
    for pattern in ("*.part", "*.ytdl", "*.temp"):
        existing.update(output_dir.glob(pattern))
    return existing


def _cleanup_partial_artifacts(
    output_dir: Path, file_stem: str, pre_existing_temp: set[Path], target_path: Path
) -> None:
    """Remove partial ``.part``/intermediate files and zero-byte output files on failure."""
    for pattern in ("*.part", "*.ytdl", "*.temp"):
        for candidate in output_dir.glob(pattern):
            if candidate not in pre_existing_temp or candidate.name.startswith(file_stem):
                try:
                    if candidate.is_file():
                        candidate.unlink()
                except OSError:
                    pass

    try:
        if target_path.is_file() and target_path.stat().st_size == 0:
            target_path.unlink()
    except OSError:
        pass


def download_media(
    request: DownloadRequest, on_progress: ProgressCallback | None = None
) -> DownloadResult:
    """Validate, download, transcode/mux, and verify a single YouTube asset (C-04)."""
    canonical_url = validate_youtube_url(request.url)
    media_format = validate_media_format(request.media_format)
    bitrate = validate_bitrate(media_format, request.audio_bitrate_kbps)
    output_dir = validate_output_dir(request.output_dir)
    timeout_seconds = validate_timeout(
        request.timeout_seconds, min_seconds=5, max_seconds=1800
    )
    max_duration_seconds = validate_max_duration(request.max_duration_seconds)
    ffmpeg_dir = resolve_ffmpeg_location()

    info = _extract_info_readonly(canonical_url, min(timeout_seconds, 120))
    metadata = _build_metadata(info, canonical_url)

    if metadata.duration_seconds > max_duration_seconds:
        raise DownloadError(
            ErrorCode.MEDIA_TOO_LONG,
            f"Video duration ({metadata.duration_seconds}s) exceeds maximum allowed "
            f"({max_duration_seconds}s).",
        )

    sanitized_title = sanitize_filename_stem(metadata.title, fallback=metadata.video_id)
    if media_format in (MediaFormat.MP3, MediaFormat.M4A):
        file_stem = f"{sanitized_title}_[{bitrate}kbps]"
    else:
        file_stem = sanitized_title

    expected_path = (output_dir / f"{file_stem}.{media_format.value}").resolve()
    if not expected_path.is_relative_to(output_dir):
        raise DownloadError(
            ErrorCode.POSTPROCESS_FAILED,
            "Resolved output filename escaped the target output directory.",
        )

    pre_existing_temp = _snapshot_temp_artifacts(output_dir)
    start_time = time.monotonic()
    max_dl_percent = 0.0

    def _emit(event: ProgressEvent) -> None:
        if on_progress is not None:
            on_progress(event)

    def _check_deadline() -> None:
        if (time.monotonic() - start_time) > timeout_seconds:
            raise TimeoutError("Download exceeded configured timeout.")

    def _progress_hook(hook_data: dict[str, Any]) -> None:
        nonlocal max_dl_percent
        _check_deadline()
        status = str(hook_data.get("status", ""))
        raw_downloaded = hook_data.get("downloaded_bytes") or 0
        try:
            downloaded_bytes = max(0, int(raw_downloaded))
        except (TypeError, ValueError):
            downloaded_bytes = 0

        raw_total = hook_data.get("total_bytes") or hook_data.get("total_bytes_estimate")
        total_bytes: int | None
        try:
            total_bytes = int(raw_total) if raw_total is not None and int(raw_total) > 0 else None
        except (TypeError, ValueError):
            total_bytes = None

        if status == "downloading":
            if total_bytes is not None:
                raw_pct = downloaded_bytes / float(total_bytes)
                clamped = max(0.0, min(1.0, raw_pct))
                max_dl_percent = max(max_dl_percent, clamped)
            _emit(
                ProgressEvent(
                    status="downloading",
                    percent=max_dl_percent,
                    downloaded_bytes=downloaded_bytes,
                    total_bytes=total_bytes,
                )
            )
        elif status == "finished":
            max_dl_percent = 1.0
            _emit(
                ProgressEvent(
                    status="downloading",
                    percent=1.0,
                    downloaded_bytes=downloaded_bytes,
                    total_bytes=total_bytes,
                )
            )

    def _postprocessor_hook(hook_data: dict[str, Any]) -> None:
        _check_deadline()
        pp_status = str(hook_data.get("status", ""))
        if pp_status in {"started", "processing"}:
            _emit(
                ProgressEvent(
                    status="postprocessing",
                    percent=max(max_dl_percent, 0.99),
                    downloaded_bytes=0,
                    total_bytes=None,
                )
            )

    ydl_opts = _build_download_ydl_opts(
        media_format=media_format,
        bitrate=bitrate,
        output_dir=output_dir,
        file_stem=file_stem,
        ffmpeg_dir=ffmpeg_dir,
        timeout_seconds=timeout_seconds,
        progress_hook=_progress_hook,
        postprocessor_hook=_postprocessor_hook,
    )

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([canonical_url])
    except DownloadError:
        _cleanup_partial_artifacts(output_dir, file_stem, pre_existing_temp, expected_path)
        raise
    except TimeoutError as exc:
        _cleanup_partial_artifacts(output_dir, file_stem, pre_existing_temp, expected_path)
        logger.warning("Download timed out: %s", type(exc).__name__)
        raise DownloadError(
            ErrorCode.DOWNLOAD_TIMEOUT,
            "Media download timed out. Please try again.",
        ) from exc
    except yt_dlp.utils.PostProcessingError as exc:
        _cleanup_partial_artifacts(output_dir, file_stem, pre_existing_temp, expected_path)
        logger.warning("Postprocessing failed: %s", type(exc).__name__)
        raise DownloadError(
            ErrorCode.POSTPROCESS_FAILED,
            sanitize_error_message(
                str(exc), "Failed to convert media with FFmpeg."
            ),
        ) from exc
    except yt_dlp.utils.DownloadError as exc:
        _cleanup_partial_artifacts(output_dir, file_stem, pre_existing_temp, expected_path)
        if _has_timeout_cause(exc):
            logger.warning("Download timed out via cause: %s", type(exc).__name__)
            raise DownloadError(
                ErrorCode.DOWNLOAD_TIMEOUT,
                "Media download timed out. Please try again.",
            ) from exc
        logger.warning("yt-dlp download failed: %s", type(exc).__name__)
        raise DownloadError(
            ErrorCode.DOWNLOAD_FAILED,
            sanitize_error_message(str(exc), "Failed to download media from YouTube."),
        ) from exc
    except Exception as exc:
        _cleanup_partial_artifacts(output_dir, file_stem, pre_existing_temp, expected_path)
        if _has_timeout_cause(exc):
            raise DownloadError(
                ErrorCode.DOWNLOAD_TIMEOUT,
                "Media download timed out. Please try again.",
            ) from exc
        logger.warning("Unexpected download error: %s", type(exc).__name__)
        raise DownloadError(
            ErrorCode.DOWNLOAD_FAILED,
            sanitize_error_message(str(exc), "Failed to download media from YouTube."),
        ) from exc

    if not expected_path.is_relative_to(output_dir):
        _cleanup_partial_artifacts(output_dir, file_stem, pre_existing_temp, expected_path)
        raise DownloadError(
            ErrorCode.POSTPROCESS_FAILED,
            "Output file path escaped the target directory.",
        )

    if not expected_path.is_file():
        _cleanup_partial_artifacts(output_dir, file_stem, pre_existing_temp, expected_path)
        raise DownloadError(
            ErrorCode.POSTPROCESS_FAILED,
            "Media postprocessing did not produce the expected output file.",
        )

    file_size = expected_path.stat().st_size
    if file_size <= 0:
        _cleanup_partial_artifacts(output_dir, file_stem, pre_existing_temp, expected_path)
        raise DownloadError(
            ErrorCode.POSTPROCESS_FAILED,
            "Media postprocessing produced an empty output file.",
        )

    if expected_path.suffix.lstrip(".").lower() != media_format.value:
        _cleanup_partial_artifacts(output_dir, file_stem, pre_existing_temp, expected_path)
        raise DownloadError(
            ErrorCode.POSTPROCESS_FAILED,
            "Output file extension did not match the requested media format.",
        )

    _emit(
        ProgressEvent(
            status="finished",
            percent=1.0,
            downloaded_bytes=file_size,
            total_bytes=file_size,
        )
    )

    return DownloadResult(
        file_path=expected_path,
        file_size_bytes=file_size,
        media_format=media_format,
        audio_bitrate_kbps=bitrate,
        metadata=metadata,
    )
