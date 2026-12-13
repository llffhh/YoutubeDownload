# Design — YoutubeDownload

> **Workflow:** Standard SDLC — Phase 1 Deliverable (Combined Contracts & Blueprint)
> **Scope:** Full P0 + P1 + P2 upgrade of `YoutubeDownload` (security & correctness fixes, decoupled architecture using `yt-dlp` Python API, metadata preview, multi-format support, and browser download).
> **Traceability:** Every contract clause (`C-01..C-05`), error entry (`E-01..E-12`), output invariant (`INV-01..INV-07`), and primary user journey (`J-01..J-04`) carries a stable ID referenced by Phase 1.5 acceptance tests and the Phase 3 Auditor.

---

## Section A — Contracts (The WHAT)

### A.1 Public Package Interface & Domain Types

All core types and functions are exported from the top-level package `youtube_download` (internal module layout is chosen by the Coder). The Streamlit web UI entrypoint is `app.py` at the repository root.

```python
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Callable, Optional


class MediaFormat(str, Enum):
    MP3 = "mp3"
    M4A = "m4a"
    WAV = "wav"
    MP4 = "mp4"


class ErrorCode(str, Enum):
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
    code: ErrorCode
    message: str  # Sanitized, user-safe message; never exposes internal FS paths or raw stack traces.


@dataclass(frozen=True)
class VideoMetadata:
    video_id: str
    title: str
    uploader: str
    duration_seconds: int
    thumbnail_url: Optional[str]
    webpage_url: str


@dataclass(frozen=True)
class ProgressEvent:
    status: str           # One of: "downloading", "postprocessing", "finished"
    percent: float        # Clamped to [0.0, 1.0]
    downloaded_bytes: int
    total_bytes: Optional[int]


@dataclass(frozen=True)
class DownloadRequest:
    url: str
    media_format: MediaFormat = MediaFormat.MP3
    audio_bitrate_kbps: Optional[int] = 192
    output_dir: Path = Path("downloads")
    timeout_seconds: int = 300
    max_duration_seconds: int = 7200


@dataclass(frozen=True)
class DownloadResult:
    file_path: Path
    file_size_bytes: int
    media_format: MediaFormat
    audio_bitrate_kbps: Optional[int]
    metadata: VideoMetadata


ProgressCallback = Callable[[ProgressEvent], None]
```

---

### A.2 Interface Signatures (Contract Clauses)

#### `C-01`: `validate_youtube_url(raw_url: str) -> str`
Validates and normalizes a user-supplied YouTube URL to a canonical single-video HTTPS URL.

- **Input:** `raw_url: str`
- **Output:** Normalized canonical HTTPS URL (`https://www.youtube.com/watch?v=<video_id>`) stripped of leading/trailing whitespace and playlist/tracking query parameters (`list`, `index`, `start_radio`, `si`).
- **Raises:** `DownloadError(ErrorCode.INVALID_URL, ...)` (`E-01`).

#### `C-02`: `resolve_ffmpeg_location(env_var: str = "FFMPEG_LOCATION") -> Path`
Locates the directory containing an executable `ffmpeg` binary without hardcoded machine-specific paths.

- **Resolution order:**
  1. Environment variable `env_var` (default `FFMPEG_LOCATION`): may point to either the directory containing `ffmpeg` (`ffmpeg.exe` on Windows) or directly to the `ffmpeg` executable file itself (in which case its parent directory is returned).
  2. System `PATH` via `shutil.which("ffmpeg")` (returning the executable's parent directory).
- **Input:** `env_var: str = "FFMPEG_LOCATION"`
- **Output:** `Path` pointing to an existing directory containing an executable `ffmpeg` binary.
- **Raises:** `DownloadError(ErrorCode.FFMPEG_NOT_FOUND, ...)` (`E-07`).

#### `C-03`: `fetch_video_metadata(url: str, timeout_seconds: int = 30) -> VideoMetadata`
Retrieves single-video metadata via the `yt-dlp` Python API without downloading media files.

- **Input:**
  - `url: str` (validated and canonicalized via `C-01`)
  - `timeout_seconds: int = 30` (integer, non-bool, range `[1, 120]`)
- **Output:** `VideoMetadata`
- **Raises:**
  - `DownloadError(ErrorCode.INVALID_URL, ...)` (`E-01`)
  - `DownloadError(ErrorCode.INVALID_TIMEOUT, ...)` (`E-05`)
  - `DownloadError(ErrorCode.METADATA_FETCH_FAILED, ...)` (`E-08`)
  - `DownloadError(ErrorCode.DOWNLOAD_TIMEOUT, ...)` (`E-10`)

#### `C-04`: `download_media(request: DownloadRequest, on_progress: Optional[ProgressCallback] = None) -> DownloadResult`
Validates the request, checks FFmpeg availability, enforces duration and timeout guardrails, downloads a single YouTube video/audio asset (`noplaylist=True`) via the `yt-dlp` Python API, performs any required FFmpeg conversion/muxing (using `f"{bitrate}K"` format for `mp3`/`m4a`), emits structured progress events, and returns `DownloadResult`.

- **Input:**
  - `request: DownloadRequest`
  - `on_progress: Optional[ProgressCallback] = None`
- **Output:** `DownloadResult` (with `audio_bitrate_kbps` set to the validated bitrate for `mp3`/`m4a`, or `None` for `wav`/`mp4`).
- **Raises:** Any `DownloadError` in the closed Error Taxonomy (`E-01..E-12`).

#### `C-05`: Streamlit UI Entrypoint (`app.py`)
Interactive single-user localhost web UI consuming `C-01` through `C-04`.

- **Inputs (UI controls):**
  - YouTube URL text input
  - Format selector (`mp3`, `m4a`, `wav`, `mp4`)
  - Audio bitrate selector (`64`, `96`, `128`, `192`, `256`, `320` kbps; displayed only when format is `mp3` or `m4a`)
  - "Preview Video" button (invokes `C-03`)
  - "Download" button (invokes `C-04`)
- **Outputs (UI elements):**
  - Metadata preview card (title, uploader, formatted duration, thumbnail)
  - Live progress bar (`0%`–`100%`) driven by `ProgressEvent`
  - Browser download button (`st.download_button`) serving the completed file bytes
  - Sanitized status/error alerts (never displaying local system paths, raw commands, or Python stack traces)

---

### A.3 Input Validation Rules

| Field | Required | Accepted Format / Range | Normalization | Error ID / Code |
| :--- | :--- | :--- | :--- | :--- |
| `url` | Yes | Non-empty `str`, length `1..2048` after strip; must NOT start with `-`; scheme `http` or `https`; hostname in allowlist `{youtube.com, www.youtube.com, m.youtube.com, music.youtube.com, youtu.be}`; must contain a valid 11-char video ID (`[A-Za-z0-9_-]{11}`) via `/watch?v=`, `/shorts/<id>`, `/embed/<id>`, or `youtu.be/<id>`. | Strip whitespace; upgrade `http://` to `https://`; strip `list`, `index`, `start_radio`, `si` query params; emit `https://www.youtube.com/watch?v=<video_id>`. | `E-01` (`INVALID_URL`) |
| `media_format` | Yes | Member of `MediaFormat` (`mp3`, `m4a`, `wav`, `mp4`), or case-insensitive string matching one of those four values. | Coerced to `MediaFormat` enum member. | `E-02` (`UNSUPPORTED_FORMAT`) |
| `audio_bitrate_kbps` | Conditional | Required for `mp3` and `m4a`: integer (non-bool) in `{64, 96, 128, 192, 256, 320}`. Ignored (normalized to `None`) for `wav` and `mp4`. | Passed to `yt-dlp` FFmpeg postprocessor as `f"{bitrate}K"` (never a bare numeric string). | `E-03` (`INVALID_BITRATE`) |
| `output_dir` | Yes | `Path` or `str`; must not be empty or contain null bytes (`\x00`); must not point to an existing regular file; resolved directory must be creatable and writable; final output path must stay inside `output_dir`. | `Path(output_dir).resolve()`. | `E-04` (`INVALID_OUTPUT_DIR`) |
| `timeout_seconds` | Yes | Integer (non-bool): `[1, 120]` for `fetch_video_metadata` (`C-03`); `[5, 1800]` for `download_media` (`C-04`). | None. | `E-05` (`INVALID_TIMEOUT`) |
| `max_duration_seconds` | Yes | Integer (non-bool) in `[1, 43200]` (default `7200` = 2 hours). | None. | `E-06` (`INVALID_MAX_DURATION`) |

---

### A.4 Output Invariants

Every successful invocation MUST satisfy all invariants below (each directly testable via property/acceptance tests):

- **`INV-01` (Canonical URL Idempotency):** For any valid YouTube URL `u`, `validate_youtube_url(validate_youtube_url(u)) == validate_youtube_url(u)`.
- **`INV-02` (No Playlist Leakage & Flag Safety):** Output of `validate_youtube_url` always matches `^https://www\.youtube\.com/watch\?v=[A-Za-z0-9_-]{11}$`, never contains `list=`, `index=`, `start_radio=`, or `si=`, and never starts with `-`.
- **`INV-03` (FFmpeg Executable Integrity):** `resolve_ffmpeg_location()` returns a `Path` that is an existing directory containing an executable `ffmpeg` binary (`ffmpeg.exe` on Windows, `ffmpeg` on POSIX).
- **`INV-04` (Output Containment):** For any successful `DownloadResult`, `result.file_path.resolve().is_relative_to(request.output_dir.resolve())` is `True`.
- **`INV-05` (File Materialization & Extension Match):** `result.file_path.exists()` is `True`, `result.file_path.stat().st_size == result.file_size_bytes > 0`, and `result.file_path.suffix.lstrip(".").lower() == request.media_format.value`.
- **`INV-06` (Progress Monotonicity & Bounds):** Every `ProgressEvent` emitted to `on_progress` satisfies `0.0 <= event.percent <= 1.0` and `event.status in {"downloading", "postprocessing", "finished"}`. During `"downloading"`, `event.percent` is monotonically non-decreasing; on successful completion, a final event with `status == "finished"` and `percent == 1.0` is emitted.
- **`INV-07` (Error Sanitization):** For any `DownloadError`, `error.message` is a non-empty `str` and never contains absolute host filesystem paths (e.g., Windows drive paths `C:\...` / `E:\...`, POSIX home/root paths `/home/...`, `/Users/...`, `/tmp/...`) or raw Python tracebacks (`Traceback (most recent call last)`).

---

### A.5 Closed Error Taxonomy

Only the following `ErrorCode` values may be raised by core functions (`C-01..C-04`). Any unhandled non-`DownloadError` exception escaping core boundaries is a defect.

| ID | ErrorCode | Trigger Condition |
| :--- | :--- | :--- |
| `E-01` | `INVALID_URL` | Empty/non-string input, >2048 chars, leading `-`, non-HTTP(S) scheme, non-YouTube host, or missing/invalid 11-char video ID. |
| `E-02` | `UNSUPPORTED_FORMAT` | `media_format` is not one of `mp3`, `m4a`, `wav`, `mp4`. |
| `E-03` | `INVALID_BITRATE` | `media_format` is `mp3` or `m4a` and `audio_bitrate_kbps` is `None`, `bool`, non-int, or not in `{64, 96, 128, 192, 256, 320}`. |
| `E-04` | `INVALID_OUTPUT_DIR` | `output_dir` is empty, contains null bytes (`\x00`), points to an existing file, cannot be created, or is not writable. |
| `E-05` | `INVALID_TIMEOUT` | `timeout_seconds` is a `bool`, non-integer, or outside `[1, 120]` (`C-03`) / `[5, 1800]` (`C-04`). |
| `E-06` | `INVALID_MAX_DURATION` | `max_duration_seconds` is a `bool`, non-integer, or outside `[1, 43200]` (`C-04`). |
| `E-07` | `FFMPEG_NOT_FOUND` | Neither `FFMPEG_LOCATION` env var nor system `PATH` resolves to an existing executable `ffmpeg` binary. |
| `E-08` | `METADATA_FETCH_FAILED` | YouTube/network error, private/deleted/unavailable video, or malformed metadata payload during `fetch_video_metadata` (`C-03`) or pre-download info extraction (`C-04`). |
| `E-09` | `MEDIA_TOO_LONG` | Extracted video duration exceeds `request.max_duration_seconds`. |
| `E-10` | `DOWNLOAD_TIMEOUT` | Metadata fetch (`C-03`) or media download/postprocessing (`C-04`) exceeds `timeout_seconds`. |
| `E-11` | `DOWNLOAD_FAILED` | Network interruption, HTTP 4xx/5xx, geo-restriction, or `yt-dlp` extraction/download failure during `download_media`. |
| `E-12` | `POSTPROCESS_FAILED` | FFmpeg audio extraction, transcoding, or container muxing fails after media download, or expected output artifact is missing/empty. |

---

### A.6 Side-Effect & Idempotency Contract

| Operation | Side Effects | Idempotency | Retry Semantics |
| :--- | :--- | :--- | :--- |
| `validate_youtube_url` (`C-01`) | Pure function; no I/O, no state mutation. | Strictly idempotent (`INV-01`). | Safe to retry indefinitely. |
| `resolve_ffmpeg_location` (`C-02`) | Read-only env var & filesystem (`stat`/`which`) check. | Idempotent for unchanged environment. | Safe to retry. |
| `fetch_video_metadata` (`C-03`) | Read-only outbound HTTPS request to YouTube via `yt-dlp`. Writes no local files. | Idempotent (subject to remote video availability). | Safe to retry on transient network errors. |
| `download_media` (`C-04`) | Creates `output_dir` if absent; downloads single video (`noplaylist=True`); writes sanitized output file inside `output_dir` (`<sanitized_title>_[<bitrate>kbps].<ext>` for `mp3`/`m4a`, `<sanitized_title>.<ext>` for `wav`/`mp4`); removes temporary `.part` / intermediate artifacts on failure or timeout. | Overwrites existing target file (`overwrites=True`), yielding the same canonical output path for the same inputs. | Safe to retry; failed partial artifacts must not remain in `output_dir`. |
| `app.py` (`C-05`) | Stores preview `VideoMetadata` and last `DownloadResult` in `st.session_state` (in-memory per browser session). No database writes. | Streamlit reruns do not re-trigger downloads unless the user explicitly clicks "Download". | User-initiated retry via button click. |

---

## Section B — Blueprint (The WHERE)

### B.1 Stack Summary

> **Python 3.11–3.15 Compatibility & Pinning:** Local development uses `uv 0.13.5` with the host Python `3.15.1` (`.venv`) and `yt-dlp 2026.10.21`; CI targets Python `3.12`. Version constraints below are compatible across Python `3.11–3.15`, with exact transitive versions locked in `uv.lock` during environment setup.

| Layer | Technology | Pinned Version / Constraint | Notes |
| :--- | :--- | :--- | :--- |
| Language | Python | `>=3.11,<3.16` (local `3.15.1`, CI `3.12`) | Strict typing (`mypy --strict` for core package) |
| Package Manager | `uv` | `0.13.5` | Manages `.venv` and deterministic `uv.lock` |
| Web UI Framework | Streamlit | `>=1.45.0,<2.0` | Local single-user web UI (`127.0.0.1` only) |
| Media Extraction | `yt-dlp` (Python API) | `==2026.10.21` | In-process `yt_dlp.YoutubeDL`; no CLI shelling |
| Media Transcoding | FFmpeg | `7.x` (system binary) | Resolved via `FFMPEG_LOCATION` env var or `PATH` |
| Datastore | Local Filesystem | N/A | Output directory (`downloads/` default); no database |
| Auth Provider | None (localhost-only) | N/A | Binds to `127.0.0.1` only; no remote exposure |
| Deploy Target | Local desktop (`streamlit run app.py`) | Windows / macOS / Linux | Cross-platform via `pathlib` + `shutil.which` |
| Acceptance Test Dir | `tests/acceptance/` | Locked in Phase 1.5 | Read-only for Coder; `tests/acceptance/smoke/` for Phase 4 |
| Test Framework | `pytest`, `hypothesis` | `pytest>=8.3.5,<10`, `hypothesis>=6.131.0,<7` | Acceptance, unit, and property-based tests |
| E2E / Smoke Framework | `pytest` + `streamlit.testing.v1.AppTest` + stdlib `urllib.request` | Bundled with `pytest` & `streamlit` | Runs in `tests/acceptance/smoke/` against `APP_URL` env var (default `http://127.0.0.1:8501`) in Phase 4 |
| Linting, Types & SAST | `ruff`, `mypy`, `bandit` | `ruff>=0.11.6,<1`, `mypy>=1.15.0,<2`, `bandit>=1.8.3,<2` | Enforced in Phase 2 self-check and Phase 3 Audit |
| Observability | Python `logging` (stderr) | stdlib | Sanitized structured logs; no external telemetry |

---

### B.2 Component Sketch

```mermaid
flowchart LR
    User["User Browser (Localhost)"]

    subgraph TB1["Trust Boundary 1: Local Host / Streamlit Process (127.0.0.1)"]
        UI["Streamlit UI · app.py · Streamlit"]
        Val["URL & Request Validator · youtube_download · Python stdlib"]
        Env["FFmpeg Resolver · youtube_download · shutil/os"]
        Core["Media Downloader Service · youtube_download · yt-dlp 2026.10.21 API"]
    end

    subgraph TB2["Trust Boundary 2: Local OS & Filesystem"]
        FFmpeg["FFmpeg Binary · 7.x"]
        FS["Output Directory (downloads/) · Local FS"]
    end

    subgraph TB3["Trust Boundary 3: External Network (Untrusted)"]
        YT["YouTube Endpoints · HTTPS"]
    end

    User -- "C-05: URL, format, bitrate" --> UI
    UI -- "C-01: validate_youtube_url" --> Val
    UI -- "C-03: fetch_video_metadata" --> Core
    UI -- "C-04: download_media(request, on_progress)" --> Core
    Core -- "C-01: validate_youtube_url" --> Val
    Core -- "C-02: resolve_ffmpeg_location" --> Env
    Core -- "HTTPS metadata & media streams" --> YT
    Core -- "Audio/video postprocessing" --> FFmpeg
    Core -- "Write sanitized media file (INV-04, INV-05)" --> FS
    UI -- "Read completed file for st.download_button" --> FS
```

**Component Responsibilities:**
1. **URL & Request Validator:** Pure validation and canonicalization of YouTube URLs (`C-01`) and `DownloadRequest` parameters (`E-01..E-06`). Zero I/O for URL parsing.
2. **FFmpeg Resolver:** Cross-platform lookup of `ffmpeg` via `FFMPEG_LOCATION` environment variable and system `PATH` (`C-02`, `E-07`, `INV-03`).
3. **Media Downloader Service:** In-process `yt_dlp.YoutubeDL` orchestration for metadata preview (`C-03`) and single-video download/transcoding (`C-04`), enforcing `noplaylist=True`, timeout/duration guardrails, progress monotonicity (`INV-06`), path containment (`INV-04`), temporary artifact cleanup, and error sanitization (`INV-07`).
4. **Streamlit UI (`app.py`):** Thin presentation layer (`C-05`) managing `st.session_state`, rendering metadata previews, live progress bars, `st.download_button`, and sanitized error alerts. Contains no `yt-dlp` or `subprocess` calls directly.

---

### B.3 Trust Boundaries

1. **`TB-1` — User Input → Validator (`User → UI → Validator`):**
   - *Untrusted:* Raw URL text, format selection, bitrate, and output directory inputs.
   - *Becomes trusted:* Only after `C-01` canonicalizes the URL against the YouTube host allowlist and 11-char video ID pattern, and `DownloadRequest` fields pass strict enum/type/range checks (`E-01..E-06`).
   - *Network scope:* Streamlit binds strictly to `127.0.0.1` (no LAN/public exposure).
2. **`TB-2` — Core Service → External Network (`Core → YouTube`):**
   - *Untrusted:* Remote video metadata (`title`, `uploader`, `thumbnail_url`) and media streams.
   - *Controls:* `noplaylist=True` prevents playlist expansion; `timeout_seconds` and `max_duration_seconds` bound runtime and disk usage; filenames derived from remote titles are restricted/sanitized and verified via `is_relative_to(output_dir.resolve())` (`INV-04`).
3. **`TB-3` — Core Service → Local OS / Filesystem (`Core → FFmpeg / FS`):**
   - *Controls:* FFmpeg binary is resolved exclusively from `FFMPEG_LOCATION` env var or system `PATH` (never user-supplied UI paths). No `subprocess` with `shell=True`; `yt-dlp` is called via its Python API.
4. **`TB-4` — Core Service → UI Error Surface (`Core → UI → User`):**
   - *Controls:* Every exception crossing out of Core is mapped to `DownloadError` with a closed `ErrorCode` (`E-01..E-12`) and sanitized message (`INV-07`). Detailed diagnostics remain in local `logging` only.

---

### B.4 Persistence & Legacy Consolidation

#### Data Ownership
| Store | Owner Component | Contents | Lifecycle |
| :--- | :--- | :--- | :--- |
| `output_dir` (default `downloads/`) | Media Downloader Service (write), Streamlit UI (read for browser download) | Finalized `.mp3` / `.m4a` / `.wav` / `.mp4` files | Persisted on local disk; excluded from git via `.gitignore`; temporary `.part` files cleaned up on failure or timeout. |
| `st.session_state` | Streamlit UI | Preview `VideoMetadata` and latest `DownloadResult` | Ephemeral; cleared when browser session ends. |

#### Database Schema Migration
- **Not applicable:** No database or structured schema is used.

#### Legacy Script Consolidation (Expand → Switchover → Archive)
Per workspace policy (**never delete files directly; move unused files to `delete/`**):
1. **Expand:** Implement `youtube_download` package, `app.py`, `pyproject.toml`, `.gitignore`, `README.md`, and tests without modifying legacy files.
2. **Switchover:** Verify all acceptance, unit, and lint/SAST checks pass against the new `youtube_download` package and `app.py`.
3. **Archive:** Create `delete/` at the repository root (if absent) and move `youtubeDownload.py` and `youtubeDownload-V1.py` into `delete/` (superseded `contracts.md` and `blueprint.md` are also archived in `delete/` so `design.md` is the single source of truth; `PROPOSAL.md` and `adr/` remain in place).
4. **Rollback:** Move `delete/youtubeDownload.py` and `delete/youtubeDownload-V1.py` back to the repository root.

---

### B.5 Inline Decision Notes

- **Decision 1 (`yt-dlp` Python API vs. CLI subprocess):** Use `yt_dlp.YoutubeDL` in-process instead of `subprocess.Popen` to eliminate CLI argument injection, pipe buffer deadlocks, and fragile stdout regex parsing while gaining structured `progress_hooks`. *(See existing `adr/0001-use-yt-dlp-python-api.md`.)*
- **Decision 2 (FFmpeg Discovery):** Resolve FFmpeg via `FFMPEG_LOCATION` env var falling back to `shutil.which("ffmpeg")` on `PATH`, eliminating the hardcoded Windows user path and restoring cross-platform portability. *(See existing `adr/0002-ffmpeg-discovery-via-env-and-path.md`.)*
- **Decision 3 (Decoupled Core vs. Streamlit UI):** Isolate all validation, metadata, and download logic in `youtube_download` with zero Streamlit imports so acceptance/property tests run headlessly and cleanly. *(See existing `adr/0003-decoupled-core-and-streamlit-ui.md`.)*

---

### B.6 Primary User Journeys (Smoke E2E — `tests/acceptance/smoke/`)

- **`J-01` (Preview Video Metadata):** User enters a valid YouTube URL (with optional playlist parameters), clicks "Preview Video", and sees the video's title, uploader, formatted duration, and thumbnail rendered in the UI.
- **`J-02` (Download Audio as MP3):** User enters a valid YouTube URL, selects `mp3` format and `192` kbps bitrate, clicks "Download", observes progress reach 100%, and receives a browser download button (`st.download_button`) serving the `.mp3` file.
- **`J-03` (Download Video as MP4):** User enters a valid YouTube URL, selects `mp4` format (with bitrate control hidden), clicks "Download", and receives a browser download button serving the `.mp4` file.
- **`J-04` (Sanitized Error on Invalid URL):** User enters an invalid or flag-like URL (e.g., `--exec calc` or `https://example.com/watch?v=12345678901`), clicks "Preview Video" or "Download", and sees a sanitized error alert containing no local paths or stack traces.

---

### B.7 Plan Review (Security & Logic Lite)

#### Security Signals (Resolve During Phase 2 Coding & Verify in Phase 3 Audit)
1. **CLI Argument & URL Injection (`TB-1`):** Reject leading `-`, non-HTTP(S) schemes, and non-YouTube hosts in `C-01`; never invoke `yt-dlp` or `ffmpeg` through a shell (`shell=True`).
2. **Path Traversal & Arbitrary Write (`TB-2`, `TB-3`):** Sanitize filenames derived from untrusted YouTube titles (`restrictfilenames`) and assert `result.file_path.resolve().is_relative_to(request.output_dir.resolve())` (`INV-04`); reject null bytes in `output_dir` (`E-04`).
3. **Unbounded Resource Consumption (`TB-2`):** Enforce single-video canonicalization (`C-01`, `INV-02`), `noplaylist=True`, `max_duration_seconds` (`E-09`), and `timeout_seconds` (`E-10`).
4. **Error & Path Disclosure (`TB-4`):** Strip or replace any host filesystem paths and raw tracebacks before constructing `DownloadError.message` (`INV-07`); bind Streamlit to `127.0.0.1` only.
5. **Binary Hijacking (`TB-3`):** Never accept an FFmpeg path from UI inputs; resolve strictly from `FFMPEG_LOCATION` or `PATH` (`C-02`).

#### Logical Completeness Signals (Resolved Before Phase 1.5)
1. **Closed Error Taxonomy for Numeric Bounds:** Resolved the open note from earlier drafts by adding dedicated `E-05` (`INVALID_TIMEOUT`) and `E-06` (`INVALID_MAX_DURATION`) codes and explicitly rejecting Python `bool` values (`isinstance(x, bool)`) as integers.
2. **Deterministic FFmpeg Check:** `download_media` (`C-04`) resolves FFmpeg upfront via `C-02` for all formats (required for `mp3`/`m4a`/`wav` transcoding and `mp4` stream muxing), ensuring `E-07` (`FFMPEG_NOT_FOUND`) fails fast before network download begins.
3. **Partial Artifact Cleanup:** On download failure, postprocess failure, or timeout, temporary `.part` and intermediate files created in `output_dir` are cleaned up so retries do not leave stale fragments.
4. **Streamlit Rerun Safety:** `app.py` stores results in `st.session_state` so clicking `st.download_button` (which triggers a Streamlit rerun) serves the cached file without re-invoking `download_media`.
