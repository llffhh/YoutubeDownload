"""Unit tests for the Media Downloader Service component."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest
import yt_dlp

from tests.acceptance.conftest import (
    build_fake_ydl_class,
    make_fake_ffmpeg_dir,
    patch_yt_dlp,
)
from youtube_download.downloader import download_media, fetch_video_metadata
from youtube_download.models import DownloadError, DownloadRequest, ErrorCode, MediaFormat


def test_fetch_video_metadata_rejects_non_dict_payload(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class NoneInfoYDL:
        def __init__(self, _opts: dict[str, Any]) -> None:
            pass

        def __enter__(self) -> NoneInfoYDL:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def extract_info(self, _url: str, download: bool = False) -> None:
            return None

    patch_yt_dlp(monkeypatch, NoneInfoYDL)
    with pytest.raises(DownloadError) as exc_info:
        fetch_video_metadata("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    assert exc_info.value.code == ErrorCode.METADATA_FETCH_FAILED


def test_fetch_video_metadata_maps_timeout_cause_chain(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    outer = yt_dlp.utils.DownloadError("Wrapped timeout")
    outer.__cause__ = TimeoutError("socket read timed out")
    patch_yt_dlp(monkeypatch, build_fake_ydl_class(extract_error=outer))

    with pytest.raises(DownloadError) as exc_info:
        fetch_video_metadata("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    assert exc_info.value.code == ErrorCode.DOWNLOAD_TIMEOUT


def test_download_media_mp4_sets_merge_output_format_and_no_postprocessor_bitrate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ffmpeg_dir = make_fake_ffmpeg_dir(tmp_path)
    monkeypatch.setenv("FFMPEG_LOCATION", str(ffmpeg_dir))
    recorded_opts: list[dict[str, Any]] = []
    patch_yt_dlp(
        monkeypatch,
        build_fake_ydl_class(
            info_dict={"title": "Test Video", "duration": 60},
            recorded_opts=recorded_opts,
        ),
    )

    out_dir = tmp_path / "downloads"
    req = DownloadRequest(
        url="https://youtu.be/dQw4w9WgXcQ?si=abc",
        media_format=MediaFormat.MP4,
        audio_bitrate_kbps=320,
        output_dir=out_dir,
    )
    result = download_media(req)
    assert result.file_path.name == "Test_Video.mp4"
    assert result.audio_bitrate_kbps is None
    assert any(opts.get("merge_output_format") == "mp4" for opts in recorded_opts)
    assert all("postprocessors" not in opts for opts in recorded_opts)


def test_download_media_wav_configures_wav_postprocessor_without_bitrate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ffmpeg_dir = make_fake_ffmpeg_dir(tmp_path)
    monkeypatch.setenv("FFMPEG_LOCATION", str(ffmpeg_dir))
    recorded_opts: list[dict[str, Any]] = []
    patch_yt_dlp(
        monkeypatch,
        build_fake_ydl_class(
            info_dict={"title": "Wave Track", "duration": 45},
            recorded_opts=recorded_opts,
        ),
    )

    out_dir = tmp_path / "downloads"
    req = DownloadRequest(
        url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        media_format=MediaFormat.WAV,
        audio_bitrate_kbps=192,
        output_dir=out_dir,
    )
    result = download_media(req)
    assert result.file_path.name == "Wave_Track.wav"
    assert result.audio_bitrate_kbps is None
    pp_lists = [opts["postprocessors"] for opts in recorded_opts if "postprocessors" in opts]
    assert pp_lists == [[{"key": "FFmpegExtractAudio", "preferredcodec": "wav"}]]


def test_download_media_preserves_unrelated_part_file_while_cleaning_new_part_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ffmpeg_dir = make_fake_ffmpeg_dir(tmp_path)
    monkeypatch.setenv("FFMPEG_LOCATION", str(ffmpeg_dir))
    out_dir = tmp_path / "downloads"
    out_dir.mkdir()
    unrelated_part = out_dir / "other_video.part"
    unrelated_part.write_bytes(b"keep-me")

    patch_yt_dlp(
        monkeypatch,
        build_fake_ydl_class(
            download_error=yt_dlp.utils.DownloadError("network failure"),
            create_part_on_error=True,
        ),
    )

    req = DownloadRequest(url="https://www.youtube.com/watch?v=dQw4w9WgXcQ", output_dir=out_dir)
    with pytest.raises(DownloadError) as exc_info:
        download_media(req)
    assert exc_info.value.code == ErrorCode.DOWNLOAD_FAILED
    assert unrelated_part.exists()
    assert [p.name for p in out_dir.glob("*.part")] == ["other_video.part"]


def test_download_media_handles_missing_output_file_as_postprocess_failed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ffmpeg_dir = make_fake_ffmpeg_dir(tmp_path)
    monkeypatch.setenv("FFMPEG_LOCATION", str(ffmpeg_dir))
    patch_yt_dlp(monkeypatch, build_fake_ydl_class(write_payload=None))

    req = DownloadRequest(
        url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        output_dir=tmp_path / "downloads",
    )
    with pytest.raises(DownloadError) as exc_info:
        download_media(req)
    assert exc_info.value.code == ErrorCode.POSTPROCESS_FAILED


def test_download_media_enforces_wall_clock_timeout_in_progress_hook(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ffmpeg_dir = make_fake_ffmpeg_dir(tmp_path)
    monkeypatch.setenv("FFMPEG_LOCATION", str(ffmpeg_dir))

    ticks = iter([0.0, 100.0, 100.0])
    monkeypatch.setattr("youtube_download.downloader.time.monotonic", lambda: next(ticks, 100.0))

    patch_yt_dlp(
        monkeypatch,
        build_fake_ydl_class(
            progress_events=[
                {"status": "downloading", "downloaded_bytes": 100, "total_bytes": 1000}
            ]
        ),
    )

    req = DownloadRequest(
        url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        output_dir=tmp_path / "downloads",
        timeout_seconds=5,
    )
    with pytest.raises(DownloadError) as exc_info:
        download_media(req)
    assert exc_info.value.code == ErrorCode.DOWNLOAD_TIMEOUT
    assert os.environ.get("FFMPEG_LOCATION") == str(ffmpeg_dir)
