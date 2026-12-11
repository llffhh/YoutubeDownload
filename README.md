# YoutubeDownload

Local single-user YouTube audio and video downloader powered by the `yt-dlp` Python API, FFmpeg, and a Streamlit web interface.

## Features

- **Strict URL validation & canonicalization:** Accepts standard YouTube watch, Shorts, embed, and `youtu.be` links, strips playlist/tracking query parameters (`list`, `index`, `start_radio`, `si`), and rejects non-YouTube URLs or CLI flag-like inputs.
- **Metadata preview:** Inspect video title, uploader, duration, and thumbnail before downloading.
- **Multi-format downloads:**
  - Audio: `mp3`, `m4a` (selectable bitrate: `64`, `96`, `128`, `192`, `256`, `320` kbps), and `wav`
  - Video: `mp4`
- **Live progress & browser download:** Streams download/postprocessing progress to the UI and provides a `Download` button in the browser.
- **Guardrails:** Enforces single-video downloads (`noplaylist=True`), configurable timeout and max duration limits, path-contained sanitized filenames under `downloads/`, partial `.part` cleanup on failure, and sanitized user-facing error messages.

## Prerequisites

- Python `3.11` – `3.15`
- [`uv`](https://docs.astral.sh/uv/) (`0.13.5+`)
- **FFmpeg (`7.x`)** installed on your system

### Configuring `FFMPEG_LOCATION`

`youtube_download` locates `ffmpeg` in the following order:

1. The `FFMPEG_LOCATION` environment variable, pointing either to the directory containing `ffmpeg` (`ffmpeg.exe` on Windows) or directly to the executable file itself.
2. System `PATH` (via `shutil.which("ffmpeg")`).

**Windows (PowerShell):**

```powershell
$env:FFMPEG_LOCATION = "C:\path\to\ffmpeg\bin"
```

**macOS / Linux (bash/zsh):**

```bash
export FFMPEG_LOCATION="/usr/local/bin"
```

## Setup with `uv`

```bash
uv sync
```

## Running the App

Bind Streamlit to localhost (`127.0.0.1`):

```bash
uv run streamlit run app.py --server.address 127.0.0.1
```

Then open `http://127.0.0.1:8501` in your browser.

## Development Checks

```bash
uv run pytest tests/unit
uv run pytest tests/acceptance --ignore=tests/acceptance/smoke
uv run ruff check .
uv run mypy --strict youtube_download
uv run mypy app.py
uv run bandit -r youtube_download app.py
```
