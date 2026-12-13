"""Locked acceptance tests for C-04 (download_media), E-01..E-12, and INV-04..INV-07."""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path
from typing import Any
from unittest import mock

import pytest
import yt_dlp
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.acceptance.conftest import (
    assert_download_error,
    build_fake_ydl_class,
    import_youtube_download,
    make_fake_ffmpeg_dir,
    patch_yt_dlp,
    patched_yt_dlp,
)

_VALID_URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


def _setup_fake_ffmpeg(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    ffmpeg_dir = make_fake_ffmpeg_dir(tmp_path)
    monkeypatch.setenv("FFMPEG_LOCATION", str(ffmpeg_dir))
    return ffmpeg_dir


def _extract_preferred_qualities(recorded_opts: list[dict[str, Any]]) -> list[Any]:
    qualities: list[Any] = []
    for opts in recorded_opts:
        for pp in opts.get("postprocessors") or []:
            if isinstance(pp, dict) and "preferredquality" in pp:
                qualities.append(pp["preferredquality"])
    return qualities


@pytest.mark.parametrize("fmt_name,bitrate", [("mp3", 192), ("m4a", 256)])
def test_c04_download_media_audio_formats_with_bitrate_and_filename_convention(
    fmt_name: str, bitrate: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """C-04: Downloads mp3/m4a with noplaylist=True, f'{bitrate}K' quality, and <title>_[<bitrate>kbps].<ext>."""
    pkg = import_youtube_download()
    _setup_fake_ffmpeg(tmp_path, monkeypatch)
    out_dir = tmp_path / "downloads"
    recorded_opts: list[dict[str, Any]] = []
    patch_yt_dlp(
        monkeypatch,
        build_fake_ydl_class(
            info_dict={"title": "My Great Song!", "duration": 180},
            recorded_opts=recorded_opts,
        ),
    )

    events: list[Any] = []
    req = pkg.DownloadRequest(
        url=_VALID_URL + "&list=PL999",
        media_format=pkg.MediaFormat(fmt_name),
        audio_bitrate_kbps=bitrate,
        output_dir=out_dir,
    )
    result = pkg.download_media(req, on_progress=events.append)

    assert isinstance(result, pkg.DownloadResult)
    assert result.media_format == pkg.MediaFormat(fmt_name)
    assert result.audio_bitrate_kbps == bitrate
    assert result.file_path.exists()
    assert result.file_path.stat().st_size == result.file_size_bytes > 0
    assert result.file_path.resolve().is_relative_to(out_dir.resolve())
    assert result.file_path.name.endswith(f"_[{bitrate}kbps].{fmt_name}")

    # Verify yt-dlp options: noplaylist=True and f"{bitrate}K" (never bare numeric string)
    assert any(opts.get("noplaylist") is True for opts in recorded_opts)
    qualities = _extract_preferred_qualities(recorded_opts)
    assert f"{bitrate}K" in qualities, f"Expected '{bitrate}K' in postprocessors, got {qualities!r}"
    assert str(bitrate) not in qualities, "Bitrate must not be passed as bare numeric string"

    # Progress callback received final finished event
    assert events, "Expected progress events to be emitted"
    assert events[-1].status == "finished"
    assert events[-1].percent == 1.0


@pytest.mark.parametrize("fmt_name", ["wav", "mp4"])
def test_c04_download_media_wav_and_mp4_normalize_bitrate_to_none(
    fmt_name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """C-04: wav/mp4 ignore bitrate (normalized to None) and use <sanitized_title>.<ext>."""
    pkg = import_youtube_download()
    _setup_fake_ffmpeg(tmp_path, monkeypatch)
    out_dir = tmp_path / "downloads"
    recorded_opts: list[dict[str, Any]] = []
    patch_yt_dlp(
        monkeypatch,
        build_fake_ydl_class(
            info_dict={"title": "Demo Clip", "duration": 90},
            recorded_opts=recorded_opts,
        ),
    )

    req = pkg.DownloadRequest(
        url=_VALID_URL,
        media_format=pkg.MediaFormat(fmt_name),
        audio_bitrate_kbps=192,  # ignored for wav/mp4
        output_dir=out_dir,
    )
    result = pkg.download_media(req)

    assert result.media_format == pkg.MediaFormat(fmt_name)
    assert result.audio_bitrate_kbps is None
    assert result.file_path.exists()
    assert result.file_path.suffix.lstrip(".").lower() == fmt_name
    assert "kbps]" not in result.file_path.name
    assert any(opts.get("noplaylist") is True for opts in recorded_opts)


def test_c04_download_media_case_insensitive_format_and_idempotent_overwrite(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """C-04: Case-insensitive string format is coerced; repeat download overwrites canonically."""
    pkg = import_youtube_download()
    _setup_fake_ffmpeg(tmp_path, monkeypatch)
    out_dir = tmp_path / "downloads"
    patch_yt_dlp(monkeypatch, build_fake_ydl_class(info_dict={"title": "Repeat Track"}))

    req = pkg.DownloadRequest(
        url=_VALID_URL,
        media_format="MP3",  # type: ignore[arg-type]
        audio_bitrate_kbps=128,
        output_dir=out_dir,
    )
    first = pkg.download_media(req)
    second = pkg.download_media(req)

    assert first.media_format == pkg.MediaFormat.MP3
    assert first.file_path.resolve() == second.file_path.resolve()
    assert second.file_path.exists()


def test_c04_e01_download_media_rejects_invalid_url(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-01 / INV-07: Invalid URL in DownloadRequest raises INVALID_URL."""
    pkg = import_youtube_download()
    _setup_fake_ffmpeg(tmp_path, monkeypatch)
    req = pkg.DownloadRequest(url="--exec calc", output_dir=tmp_path / "out")

    with pytest.raises(Exception) as exc_info:
        pkg.download_media(req)
    assert_download_error(exc_info.value, pkg.ErrorCode.INVALID_URL)


@pytest.mark.parametrize("bad_fmt", ["flac", "avi", "ogg", "", None, 123])
def test_e02_download_media_rejects_unsupported_format(
    bad_fmt: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-02 / INV-07: Unsupported media_format raises UNSUPPORTED_FORMAT."""
    pkg = import_youtube_download()
    _setup_fake_ffmpeg(tmp_path, monkeypatch)
    req = pkg.DownloadRequest(
        url=_VALID_URL,
        media_format=bad_fmt,
        audio_bitrate_kbps=192,
        output_dir=tmp_path / "out",
    )

    with pytest.raises(Exception) as exc_info:
        pkg.download_media(req)
    assert_download_error(exc_info.value, pkg.ErrorCode.UNSUPPORTED_FORMAT)


@pytest.mark.parametrize("bad_bitrate", [None, True, False, 0, 100, 512, "192", 192.0])
def test_e03_download_media_rejects_invalid_bitrate_for_mp3_and_m4a(
    bad_bitrate: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-03 / INV-07: Invalid audio_bitrate_kbps for mp3/m4a raises INVALID_BITRATE."""
    pkg = import_youtube_download()
    _setup_fake_ffmpeg(tmp_path, monkeypatch)
    req = pkg.DownloadRequest(
        url=_VALID_URL,
        media_format=pkg.MediaFormat.MP3,
        audio_bitrate_kbps=bad_bitrate,
        output_dir=tmp_path / "out",
    )

    with pytest.raises(Exception) as exc_info:
        pkg.download_media(req)
    assert_download_error(exc_info.value, pkg.ErrorCode.INVALID_BITRATE)


def test_e04_download_media_rejects_invalid_output_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-04 / INV-07: Empty, null-byte, or existing-file output_dir raises INVALID_OUTPUT_DIR."""
    pkg = import_youtube_download()
    _setup_fake_ffmpeg(tmp_path, monkeypatch)

    existing_file = tmp_path / "not_a_dir.txt"
    existing_file.write_text("hello", encoding="utf-8")

    for bad_dir in ("", "bad\x00dir", existing_file):
        req = pkg.DownloadRequest(
            url=_VALID_URL,
            media_format=pkg.MediaFormat.MP3,
            audio_bitrate_kbps=192,
            output_dir=bad_dir,  # type: ignore[arg-type]
        )
        with pytest.raises(Exception) as exc_info:
            pkg.download_media(req)
        assert_download_error(exc_info.value, pkg.ErrorCode.INVALID_OUTPUT_DIR)


@pytest.mark.parametrize("bad_timeout", [0, 4, 1801, -10, True, False, 30.5, "60"])
def test_e05_download_media_rejects_invalid_timeout(
    bad_timeout: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-05 / INV-07: timeout_seconds outside [5, 1800] or bool/non-int raises INVALID_TIMEOUT."""
    pkg = import_youtube_download()
    _setup_fake_ffmpeg(tmp_path, monkeypatch)
    req = pkg.DownloadRequest(
        url=_VALID_URL,
        output_dir=tmp_path / "out",
        timeout_seconds=bad_timeout,
    )

    with pytest.raises(Exception) as exc_info:
        pkg.download_media(req)
    assert_download_error(exc_info.value, pkg.ErrorCode.INVALID_TIMEOUT)


@pytest.mark.parametrize("bad_max_dur", [0, -1, 43201, True, False, 60.5, "3600"])
def test_e06_download_media_rejects_invalid_max_duration(
    bad_max_dur: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-06 / INV-07: max_duration_seconds outside [1, 43200] or bool/non-int raises INVALID_MAX_DURATION."""
    pkg = import_youtube_download()
    _setup_fake_ffmpeg(tmp_path, monkeypatch)
    req = pkg.DownloadRequest(
        url=_VALID_URL,
        output_dir=tmp_path / "out",
        max_duration_seconds=bad_max_dur,
    )

    with pytest.raises(Exception) as exc_info:
        pkg.download_media(req)
    assert_download_error(exc_info.value, pkg.ErrorCode.INVALID_MAX_DURATION)


def test_c04_e07_download_media_fails_fast_when_ffmpeg_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-07 / INV-07: download_media checks FFmpeg upfront and fails with FFMPEG_NOT_FOUND before yt-dlp."""
    pkg = import_youtube_download()
    monkeypatch.delenv("FFMPEG_LOCATION", raising=False)
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    recorded_calls: list[tuple[str, Any]] = []
    patch_yt_dlp(monkeypatch, build_fake_ydl_class(recorded_calls=recorded_calls))

    req = pkg.DownloadRequest(url=_VALID_URL, output_dir=tmp_path / "out")
    with pytest.raises(Exception) as exc_info:
        pkg.download_media(req)
    assert_download_error(exc_info.value, pkg.ErrorCode.FFMPEG_NOT_FOUND)
    assert recorded_calls == []


def test_c04_e08_download_media_maps_pre_download_metadata_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-08 / INV-07: Metadata extraction failure during download_media maps to METADATA_FETCH_FAILED."""
    pkg = import_youtube_download()
    _setup_fake_ffmpeg(tmp_path, monkeypatch)
    patch_yt_dlp(
        monkeypatch,
        build_fake_ydl_class(
            extract_error=yt_dlp.utils.DownloadError(
                "Private video at E:\\Project\\secret\\file.py"
            )
        ),
    )

    req = pkg.DownloadRequest(url=_VALID_URL, output_dir=tmp_path / "out")
    with pytest.raises(Exception) as exc_info:
        pkg.download_media(req)
    assert_download_error(exc_info.value, pkg.ErrorCode.METADATA_FETCH_FAILED)


def test_e09_download_media_rejects_video_exceeding_max_duration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-09 / INV-07: Video duration exceeding max_duration_seconds raises MEDIA_TOO_LONG."""
    pkg = import_youtube_download()
    _setup_fake_ffmpeg(tmp_path, monkeypatch)
    patch_yt_dlp(monkeypatch, build_fake_ydl_class(info_dict={"duration": 3601}))

    req = pkg.DownloadRequest(
        url=_VALID_URL,
        output_dir=tmp_path / "out",
        max_duration_seconds=3600,
    )
    with pytest.raises(Exception) as exc_info:
        pkg.download_media(req)
    assert_download_error(exc_info.value, pkg.ErrorCode.MEDIA_TOO_LONG)


def test_e10_download_media_maps_timeout_and_cleans_part_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-10 / INV-07: Timeout during download maps to DOWNLOAD_TIMEOUT and cleans up .part artifacts."""
    pkg = import_youtube_download()
    _setup_fake_ffmpeg(tmp_path, monkeypatch)
    out_dir = tmp_path / "out"
    patch_yt_dlp(
        monkeypatch,
        build_fake_ydl_class(
            download_error=TimeoutError("Timed out at /tmp/partial.part"),
            create_part_on_error=True,
        ),
    )

    req = pkg.DownloadRequest(url=_VALID_URL, output_dir=out_dir, timeout_seconds=10)
    with pytest.raises(Exception) as exc_info:
        pkg.download_media(req)
    assert_download_error(exc_info.value, pkg.ErrorCode.DOWNLOAD_TIMEOUT)
    if out_dir.exists():
        assert list(out_dir.glob("*.part")) == []


def test_e11_download_media_maps_download_error_and_cleans_part_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-11 / INV-07: yt-dlp download failure maps to DOWNLOAD_FAILED and cleans up .part artifacts."""
    pkg = import_youtube_download()
    _setup_fake_ffmpeg(tmp_path, monkeypatch)
    out_dir = tmp_path / "out"
    patch_yt_dlp(
        monkeypatch,
        build_fake_ydl_class(
            download_error=yt_dlp.utils.DownloadError(
                "HTTP Error 403 at /Users/dev/secret/downloader.py"
            ),
            create_part_on_error=True,
        ),
    )

    req = pkg.DownloadRequest(url=_VALID_URL, output_dir=out_dir)
    with pytest.raises(Exception) as exc_info:
        pkg.download_media(req)
    assert_download_error(exc_info.value, pkg.ErrorCode.DOWNLOAD_FAILED)
    if out_dir.exists():
        assert list(out_dir.glob("*.part")) == []


def test_e12_download_media_maps_postprocess_error_and_empty_artifact(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-12 / INV-07: PostProcessingError or empty/missing output maps to POSTPROCESS_FAILED."""
    pkg = import_youtube_download()
    _setup_fake_ffmpeg(tmp_path, monkeypatch)
    out_dir = tmp_path / "out"

    # Case 1: yt_dlp PostProcessingError
    patch_yt_dlp(
        monkeypatch,
        build_fake_ydl_class(
            download_error=yt_dlp.utils.PostProcessingError(
                "FFmpeg failed at C:\\Program Files\\ffmpeg\\bin\\ffmpeg.exe"
            ),
            create_part_on_error=True,
        ),
    )
    req = pkg.DownloadRequest(url=_VALID_URL, output_dir=out_dir)
    with pytest.raises(Exception) as exc_info:
        pkg.download_media(req)
    assert_download_error(exc_info.value, pkg.ErrorCode.POSTPROCESS_FAILED)

    # Case 2: Output artifact is empty (0 bytes)
    patch_yt_dlp(monkeypatch, build_fake_ydl_class(write_payload=b""))
    with pytest.raises(Exception) as exc_info2:
        pkg.download_media(req)
    assert_download_error(exc_info2.value, pkg.ErrorCode.POSTPROCESS_FAILED)


@settings(max_examples=25, deadline=None)
@given(
    title=st.one_of(
        st.sampled_from(
            [
                "../../etc/passwd",
                "..\\..\\Windows\\System32\\evil",
                "a/b/c:d*e?f<g>h|i",
                "   ...   ",
                "Normal Title (Official Video) [4K]",
            ]
        ),
        st.text(min_size=1, max_size=60),
    )
)
def test_inv04_output_containment_for_untrusted_titles(title: str) -> None:
    """INV-04: For any untrusted remote title, result.file_path stays inside request.output_dir."""
    pkg = import_youtube_download()
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        ffmpeg_dir = make_fake_ffmpeg_dir(tmp_path)
        out_dir = tmp_path / "downloads"
        fake_cls = build_fake_ydl_class(info_dict={"title": title})
        with (
            mock.patch.dict(os.environ, {"FFMPEG_LOCATION": str(ffmpeg_dir)}),
            patched_yt_dlp(fake_cls),
        ):
            req = pkg.DownloadRequest(
                url=_VALID_URL,
                media_format=pkg.MediaFormat.MP3,
                audio_bitrate_kbps=192,
                output_dir=out_dir,
            )
            result = pkg.download_media(req)
            assert result.file_path.resolve().is_relative_to(out_dir.resolve())


@settings(max_examples=24, deadline=None)
@given(
    fmt_name=st.sampled_from(["mp3", "m4a", "wav", "mp4"]),
    bitrate=st.sampled_from([64, 96, 128, 192, 256, 320]),
)
def test_inv05_file_materialization_and_extension_match(fmt_name: str, bitrate: int) -> None:
    """INV-05: Materialized file exists, non-empty size matches file_size_bytes, and extension matches."""
    pkg = import_youtube_download()
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        ffmpeg_dir = make_fake_ffmpeg_dir(tmp_path)
        out_dir = tmp_path / "downloads"
        fake_cls = build_fake_ydl_class(write_payload=b"VALID_MEDIA_BYTES" * 8)
        with (
            mock.patch.dict(os.environ, {"FFMPEG_LOCATION": str(ffmpeg_dir)}),
            patched_yt_dlp(fake_cls),
        ):
            req = pkg.DownloadRequest(
                url=_VALID_URL,
                media_format=pkg.MediaFormat(fmt_name),
                audio_bitrate_kbps=bitrate,
                output_dir=out_dir,
            )
            result = pkg.download_media(req)
            assert result.file_path.exists()
            assert result.file_path.stat().st_size == result.file_size_bytes > 0
            assert result.file_path.suffix.lstrip(".").lower() == fmt_name


@settings(max_examples=25, deadline=None)
@given(
    downloaded_seq=st.lists(
        st.integers(min_value=0, max_value=2000), min_size=1, max_size=8
    )
)
def test_inv06_progress_monotonicity_and_bounds(downloaded_seq: list[int]) -> None:
    """INV-06: ProgressEvents stay in [0.0, 1.0], monotonic while downloading, end with finished@1.0."""
    pkg = import_youtube_download()
    raw_hooks = [
        {"status": "downloading", "downloaded_bytes": b, "total_bytes": 1000}
        for b in downloaded_seq
    ] + [{"status": "finished", "downloaded_bytes": 1000, "total_bytes": 1000}]

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        ffmpeg_dir = make_fake_ffmpeg_dir(tmp_path)
        out_dir = tmp_path / "downloads"
        fake_cls = build_fake_ydl_class(progress_events=raw_hooks)
        events: list[Any] = []
        with (
            mock.patch.dict(os.environ, {"FFMPEG_LOCATION": str(ffmpeg_dir)}),
            patched_yt_dlp(fake_cls),
        ):
            req = pkg.DownloadRequest(
                url=_VALID_URL,
                media_format=pkg.MediaFormat.MP3,
                audio_bitrate_kbps=192,
                output_dir=out_dir,
            )
            pkg.download_media(req, on_progress=events.append)

        assert events, "Expected at least one ProgressEvent"
        last_dl_percent = 0.0
        for ev in events:
            assert isinstance(ev, pkg.ProgressEvent)
            assert 0.0 <= ev.percent <= 1.0
            assert ev.status in {"downloading", "postprocessing", "finished"}
            if ev.status == "downloading":
                assert ev.percent >= last_dl_percent
                last_dl_percent = ev.percent

        assert events[-1].status == "finished"
        assert events[-1].percent == 1.0


@settings(max_examples=20, deadline=None)
@given(
    win_drive=st.sampled_from(["C", "D", "E"]),
    posix_prefix=st.sampled_from(["/home/alice", "/Users/bob", "/tmp/work"]),
    segment=st.text(
        alphabet="abcdefghijklmnopqrstuvwxyz0123456789_", min_size=3, max_size=12
    ),
)
def test_inv07_error_sanitization_property(
    win_drive: str, posix_prefix: str, segment: str
) -> None:
    """INV-07: Underlying host paths and Python tracebacks never leak through DownloadError.message."""
    pkg = import_youtube_download()
    leaked = (
        f"Failure at {win_drive}:\\Users\\{segment}\\secret.py and {posix_prefix}/{segment}.py\n"
        "Traceback (most recent call last):\n"
        f'  File "{posix_prefix}/{segment}.py", line 10, in <module>'
    )
    fake_cls = build_fake_ydl_class(extract_error=yt_dlp.utils.DownloadError(leaked))
    with patched_yt_dlp(fake_cls):
        with pytest.raises(Exception) as exc_info:
            pkg.fetch_video_metadata(_VALID_URL)
        assert_download_error(exc_info.value, pkg.ErrorCode.METADATA_FETCH_FAILED)
