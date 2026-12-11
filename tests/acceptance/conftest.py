"""Shared fixtures and offline test doubles for locked acceptance tests.

All tests lazily import ``youtube_download`` inside helper/test bodies so that
``pytest`` collects every clause test cleanly even before any implementation
exists (RED baseline).
"""

from __future__ import annotations

import importlib
import os
import re
import stat
import sys
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path
from typing import Any, Self
from unittest import mock

import yt_dlp

REPO_ROOT = Path(__file__).resolve().parents[2]

# Regex patterns for INV-07 (Error Sanitization)
_WINDOWS_ABS_PATH_RE = re.compile(r"[A-Za-z]:\\[^\s\"']+")
_POSIX_HOST_PATH_RE = re.compile(r"(?:/home/|/Users/|/tmp/|/var/|/etc/|/root/)[^\s\"']*")
_TRACEBACK_MARKER = "Traceback (most recent call last)"


def import_youtube_download() -> Any:
    """Lazily import the top-level ``youtube_download`` package."""
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    return importlib.import_module("youtube_download")


def assert_sanitized_message(message: str) -> None:
    """Assert INV-07: non-empty string with no host FS paths or tracebacks."""
    assert isinstance(message, str), f"Expected str message, got {type(message)!r}"
    assert message.strip() != "", "Error message must be non-empty (INV-07)"
    assert not _WINDOWS_ABS_PATH_RE.search(message), (
        f"INV-07 violation: Windows path leaked in error message: {message!r}"
    )
    assert not _POSIX_HOST_PATH_RE.search(message), (
        f"INV-07 violation: POSIX path leaked in error message: {message!r}"
    )
    assert _TRACEBACK_MARKER not in message, (
        f"INV-07 violation: Python traceback leaked in error message: {message!r}"
    )


def assert_download_error(err: BaseException, expected_code: Any) -> None:
    """Assert ``err`` is a ``DownloadError`` with ``expected_code`` and satisfies INV-07."""
    pkg = import_youtube_download()
    assert isinstance(err, pkg.DownloadError), (
        f"Expected DownloadError, got {type(err).__name__}: {err!r}"
    )
    assert err.code == expected_code, (
        f"Expected ErrorCode {expected_code!r}, got {err.code!r} (message={err.message!r})"
    )
    assert_sanitized_message(err.message)


def make_fake_ffmpeg_dir(tmp_path: Path, subdir: str = "fake_ffmpeg") -> Path:
    """Create a temporary directory containing an executable fake ffmpeg binary."""
    ffmpeg_dir = tmp_path / subdir
    ffmpeg_dir.mkdir(parents=True, exist_ok=True)
    binary_name = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    binary_path = ffmpeg_dir / binary_name
    binary_path.write_bytes(b"#!/bin/sh\nexit 0\n")
    if os.name != "nt":
        binary_path.chmod(binary_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return ffmpeg_dir


def _sanitize_title_like_ytdlp(title: str) -> str:
    """Approximate yt-dlp ``restrictfilenames`` sanitization for fake output paths."""
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", title).strip("._")
    return cleaned or "video"


def _infer_final_ext(opts: dict[str, Any], default_ext: str = "mp4") -> str:
    """Infer final container/audio extension from yt-dlp options."""
    for pp in opts.get("postprocessors") or []:
        if isinstance(pp, dict) and pp.get("preferredcodec"):
            return str(pp["preferredcodec"]).lower().lstrip(".")
    if opts.get("merge_output_format"):
        return str(opts["merge_output_format"]).lower().lstrip(".")
    if opts.get("final_ext"):
        return str(opts["final_ext"]).lower().lstrip(".")
    return default_ext


def _resolve_fake_output_path(opts: dict[str, Any], info: dict[str, Any]) -> Path:
    """Resolve the materialized output file path from yt-dlp ``outtmpl`` and ``paths``."""
    outtmpl = opts.get("outtmpl", "%(title)s.%(ext)s")
    if isinstance(outtmpl, dict):
        tmpl = str(outtmpl.get("default", "%(title)s.%(ext)s"))
    else:
        tmpl = str(outtmpl)

    ext = _infer_final_ext(opts, default_ext=str(info.get("ext", "mp4")))
    title = str(info.get("title", "Sample_Video"))
    if opts.get("restrictfilenames", False):
        title = _sanitize_title_like_ytdlp(title)

    rendered = (
        tmpl.replace("%(title)s", title)
        .replace("%(id)s", str(info.get("id", "dQw4w9WgXcQ")))
        .replace("%(ext)s", ext)
    )

    candidate = Path(rendered)
    home_dir = (opts.get("paths") or {}).get("home")
    if home_dir and not candidate.is_absolute():
        candidate = Path(home_dir) / candidate

    # Ensure final extension matches the target codec/format if template omitted %(ext)s
    if candidate.suffix.lstrip(".").lower() != ext:
        if "%(ext)s" not in tmpl:
            candidate = Path(f"{candidate}.{ext}")
        else:
            candidate = candidate.with_suffix(f".{ext}")

    return candidate


def build_fake_ydl_class(
    *,
    info_dict: dict[str, Any] | None = None,
    extract_error: BaseException | None = None,
    download_error: BaseException | None = None,
    progress_events: list[dict[str, Any]] | None = None,
    write_payload: bytes | None = b"FAKE_MEDIA_CONTENT_0123456789",
    create_part_on_error: bool = False,
    recorded_opts: list[dict[str, Any]] | None = None,
    recorded_calls: list[tuple[str, Any]] | None = None,
) -> type:
    """Build a deterministic offline ``yt_dlp.YoutubeDL`` replacement class."""
    base_info: dict[str, Any] = {
        "id": "dQw4w9WgXcQ",
        "title": "Sample Test Video",
        "uploader": "Test Channel",
        "duration": 212,
        "thumbnail": "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
        "webpage_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "ext": "mp4",
    }
    if info_dict is not None:
        base_info.update(info_dict)

    class FakeYoutubeDL:
        def __init__(self, params: dict[str, Any] | None = None) -> None:
            self.params: dict[str, Any] = dict(params or {})
            self.opts: dict[str, Any] = self.params
            if recorded_opts is not None:
                recorded_opts.append(self.params)

        def __enter__(self) -> Self:
            return self

        def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
            return None

        def _emit_hooks(self, target_path: Path) -> None:
            hooks: list[Callable[[dict[str, Any]], None]] = list(
                self.params.get("progress_hooks") or []
            )
            events = progress_events
            if events is None:
                events = [
                    {
                        "status": "downloading",
                        "downloaded_bytes": 512,
                        "total_bytes": 1024,
                        "filename": str(target_path),
                    },
                    {
                        "status": "downloading",
                        "downloaded_bytes": 1024,
                        "total_bytes": 1024,
                        "filename": str(target_path),
                    },
                    {
                        "status": "finished",
                        "downloaded_bytes": 1024,
                        "total_bytes": 1024,
                        "filename": str(target_path),
                    },
                ]
            for ev in events:
                for hook in hooks:
                    hook(dict(ev))

            pp_hooks: list[Callable[[dict[str, Any]], None]] = list(
                self.params.get("postprocessor_hooks") or []
            )
            for pp_hook in pp_hooks:
                pp_hook(
                    {
                        "status": "started",
                        "postprocessor": "FFmpegExtractAudio",
                        "info_dict": {"filepath": str(target_path)},
                    }
                )
                pp_hook(
                    {
                        "status": "finished",
                        "postprocessor": "FFmpegExtractAudio",
                        "info_dict": {"filepath": str(target_path)},
                    }
                )

        def _materialize(self, info: dict[str, Any]) -> dict[str, Any]:
            target_path = _resolve_fake_output_path(self.params, info)
            if download_error is not None:
                if create_part_on_error:
                    target_path.parent.mkdir(parents=True, exist_ok=True)
                    part_file = target_path.with_suffix(target_path.suffix + ".part")
                    part_file.write_bytes(b"partial-bytes")
                raise download_error

            self._emit_hooks(target_path)

            if write_payload is not None:
                target_path.parent.mkdir(parents=True, exist_ok=True)
                target_path.write_bytes(write_payload)

            result = dict(info)
            result["filepath"] = str(target_path)
            result["_filename"] = str(target_path)
            result["requested_downloads"] = [{"filepath": str(target_path)}]
            return result

        def extract_info(
            self, url: str, download: bool = True, **_kwargs: Any
        ) -> dict[str, Any]:
            if recorded_calls is not None:
                recorded_calls.append(("extract_info", {"url": url, "download": download}))
            if extract_error is not None:
                raise extract_error
            info = dict(base_info)
            if download:
                return self._materialize(info)
            return info

        def download(self, url_list: list[str]) -> int:
            if recorded_calls is not None:
                recorded_calls.append(("download", list(url_list)))
            if extract_error is not None:
                raise extract_error
            self._materialize(dict(base_info))
            return 0

        def prepare_filename(self, info_dict: dict[str, Any], **_kwargs: Any) -> str:
            return str(_resolve_fake_output_path(self.params, info_dict))

    return FakeYoutubeDL


def patch_yt_dlp(monkeypatch: Any, fake_cls: type) -> None:
    """Patch ``yt_dlp.YoutubeDL`` and any already-imported references in ``youtube_download``."""
    orig = yt_dlp.YoutubeDL
    monkeypatch.setattr(yt_dlp, "YoutubeDL", fake_cls)
    for name, mod in list(sys.modules.items()):
        if (
            (name == "youtube_download" or name.startswith("youtube_download."))
            and mod is not None
            and getattr(mod, "YoutubeDL", None) is orig
        ):
            monkeypatch.setattr(mod, "YoutubeDL", fake_cls)


@contextmanager
def patched_yt_dlp(fake_cls: type) -> Iterator[None]:
    """Context manager patching ``yt_dlp.YoutubeDL`` and any bound references in ``youtube_download``."""
    orig = yt_dlp.YoutubeDL
    with ExitStack() as stack:
        stack.enter_context(mock.patch.object(yt_dlp, "YoutubeDL", fake_cls))
        for name, mod in list(sys.modules.items()):
            if (
                (name == "youtube_download" or name.startswith("youtube_download."))
                and mod is not None
                and getattr(mod, "YoutubeDL", None) is orig
            ):
                stack.enter_context(mock.patch.object(mod, "YoutubeDL", fake_cls))
        yield
