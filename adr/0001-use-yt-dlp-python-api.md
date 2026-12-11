# ADR-0001: Use `yt-dlp` Python API Instead of Subprocess CLI

## Context
Both legacy scripts (`youtubeDownload.py` and `youtubeDownload-V1.py`) shell out to the `yt-dlp` CLI via `subprocess.Popen`, capturing `stdout`/`stderr` pipes and parsing progress percentages by splitting `[download] ... %` strings. This introduced:
- Subprocess pipe deadlock risks (unread `stderr` in `youtubeDownload.py`, sequential blocking reads in `youtubeDownload-V1.py`).
- CLI argument injection risk when passing unvalidated URLs without `--`.
- Fragile progress parsing tied to human-readable stdout formatting.
- Difficulty mocking subprocess execution cleanly in unit and acceptance tests.

## Decision
Use the `yt-dlp` Python library (`yt_dlp.YoutubeDL`) directly in-process inside the Core Media Downloader Service, with:
- Structured `progress_hooks` callbacks emitting typed `ProgressEvent` instances.
- Explicit option dictionaries (`noplaylist=True`, `restrictfilenames=True`, `socket_timeout`, `postprocessors` with `preferredquality=f"{bitrate}K"`).
- Custom `logger` adapter capturing `yt-dlp` logs into Python `logging` instead of leaking raw output to the UI.

## Consequences
- **Positive:** Eliminates pipe deadlocks, eliminates CLI argument injection at the process-invocation layer, provides accurate structured progress events (`downloaded_bytes`, `total_bytes`, `status`), and enables clean dependency injection/mocking in tests.
- **Negative:** Requires running `yt-dlp` in-process (Python package dependency) rather than relying on an external `yt-dlp.exe` binary. Timeout enforcement for blocking network/FFmpeg operations must be handled via `socket_timeout` plus a worker thread/future timeout wrapper.
