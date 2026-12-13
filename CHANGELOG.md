# Changelog

All notable changes to `YoutubeDownload` will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.2.0] - 2026-12-11

### Added
- **P1 — Decoupled Package Architecture & Test/SAST Suite:**
  - Introduced the `youtube_download` package (`models.py`, `validator.py`, `ffmpeg.py`, `sanitize.py`, `downloader.py`) decoupled from the Streamlit presentation layer, using `yt-dlp` (`2026.10.21`) via its in-process Python API (`yt_dlp.YoutubeDL`).
  - Added typed domain contracts (`MediaFormat`, `ErrorCode`, `DownloadError`, `VideoMetadata`, `ProgressEvent`, `DownloadRequest`, `DownloadResult`, `ProgressCallback`) and core API functions (`validate_youtube_url`, `resolve_ffmpeg_location`, `fetch_video_metadata`, `download_media`).
  - Added `pyproject.toml`, `README.md`, unit tests (`tests/unit/`), acceptance and property-based tests (`tests/acceptance/`), and smoke E2E tests (`tests/acceptance/smoke/`).
  - Configured `ruff`, `mypy --strict`, `bandit`, and `.github/workflows/sdlc-ci.yml` + `.github/dependabot.yml` (`github-actions` and `pip` ecosystems) for continuous quality and security checks.
- **P2 — Metadata Preview, Multi-Format Support & Browser Download (`app.py`):**
  - Added a local Streamlit web UI (`127.0.0.1`) with a **Preview Video** workflow displaying video title, uploader, formatted duration, and thumbnail before downloading.
  - Added multi-format selection for audio (`mp3`, `m4a`, `wav`) and video (`mp4`), with conditional bitrate selection (`64`, `96`, `128`, `192`, `256`, `320` kbps) shown only for `mp3` and `m4a`.
  - Added live `0%`–`100%` progress streaming via structured `ProgressEvent` callbacks and an in-browser `st.download_button` serving completed file bytes from `st.session_state` without re-triggering downloads on Streamlit reruns.

### Changed
- **P0 — Security & Correctness Fixes:**
  - Replaced legacy `subprocess.Popen` CLI shelling and regex stdout parsing with in-process `yt_dlp.YoutubeDL` calls (`noplaylist=True`) to eliminate CLI flag/argument injection and pipe buffer deadlocks.
  - Enforced strict YouTube URL allowlist validation and canonicalization (`validate_youtube_url`), rejecting leading `-`, non-HTTP(S) schemes, non-YouTube hosts, and stripping playlist/tracking query parameters (`list`, `index`, `start_radio`, `si`).
  - Replaced hardcoded machine-specific FFmpeg paths with cross-platform `resolve_ffmpeg_location()` lookup via `FFMPEG_LOCATION` environment variable and system `PATH`.
  - Fixed FFmpeg postprocessor bitrate formatting (`f"{bitrate}K"` for `mp3`/`m4a`), added output path containment checks (`is_relative_to(output_dir.resolve())`), bounded timeout and max-duration guardrails, partial `.part` cleanup on failure/timeout, and sanitized user-facing error messages (`DownloadError`) that never leak host filesystem paths or tracebacks.
  - Archived legacy scripts (`youtubeDownload.py` and `youtubeDownload-V1.py`) into `delete/`.
