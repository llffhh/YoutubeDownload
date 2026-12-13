# YoutubeDownload — Code Review & Improvement Proposal

## Summary
This document captures the findings from reviewing `youtubeDownload.py` and `youtubeDownload-V1.py` and proposes a consolidated, secure, testable upgrade path executed under the Universal SDLC pipeline.

---

## Key Findings

### 1. Critical Bugs & Reliability
- **Invalid `--audio-quality` format:** Both scripts pass bare numbers (`"320"`, `"192"`, etc.) to `yt-dlp --audio-quality`. `yt-dlp` expects either a VBR quality index (`0`–`10`) or a bitrate with a `K` suffix (e.g., `192K`, `320K`).
- **Subprocess pipe deadlock risk:** `youtubeDownload.py` opens `stderr=subprocess.PIPE` without reading it (risk of pipe buffer deadlock). `youtubeDownload-V1.py` reads `stdout` and `stderr` sequentially in one loop, which can also block.
- **Wrong output path in V1:** `youtubeDownload-V1.py` creates `downloads/` and displays a message claiming files are saved there, but omits `--output`, saving files into the current working directory instead.
- **Hardcoded personal path:** `youtubeDownload-V1.py` hardcodes `C:\Users\hebe1\opt\ffmpeg\bin`, breaking portability across machines and operating systems.
- **No timeout or cleanup:** A stalled download can block the Streamlit worker indefinitely.
- **Type & lint defects:** `youtubeDownload.py` declares `-> Optional[str]` while returning `bool`; both files use bare `except:` clauses and contain unused imports (`time`, `Optional`).

### 2. Security Issues
- **CLI argument injection:** Unvalidated `url` input is passed directly to `yt-dlp` without `--` or scheme/host validation. A value beginning with `-` (e.g., `--exec ...`) is parsed as a CLI option.
- **Unbounded playlist downloads (DoS):** A YouTube URL containing `&list=...` triggers a full playlist download unless single-video mode (`noplaylist=True`) is enforced.
- **Internal path disclosure:** `youtubeDownload-V1.py` displays local filesystem paths (`os.getcwd()`, FFmpeg path) and raw subprocess commands/stderr in the UI.

### 3. Architecture & Engineering Hygiene
- **Duplicated entry points:** Two diverged scripts (`youtubeDownload.py` and `youtubeDownload-V1.py`) exist instead of a single maintained application.
- **UI coupled to download logic:** `download_audio()` calls Streamlit APIs directly, preventing isolated unit and acceptance testing.
- **Missing project scaffolding:** No `pyproject.toml`, `.gitignore` (risking accidental commits of `downloads/`), `README.md`, automated tests, or linter/SAST configuration.

---

## Improvement Roadmap (Full Scope: P0 + P1 + P2)

### P0 — Security & Correctness Fixes
1. Consolidate into a single application (archiving legacy scripts to `delete/` rather than deleting them directly).
2. Enforce strict YouTube URL validation (`http`/`https`, allowlisted YouTube hosts, reject flag-like strings and malformed URLs).
3. Fix bitrate formatting (`64K`–`320K`) and enforce single-video mode (`noplaylist=True`).
4. Replace hardcoded FFmpeg path with `FFMPEG_LOCATION` environment variable + `PATH` discovery (`shutil.which("ffmpeg")`).
5. Enforce configurable download timeout, file size/duration guardrails, and sanitized user-facing error messages.

### P1 — Architecture & Engineering Quality
1. Replace `subprocess` CLI invocation with the `yt-dlp` Python API (`yt_dlp.YoutubeDL`) using `progress_hooks` for structured progress reporting.
2. Decouple core services (URL validation, metadata extraction, FFmpeg resolution, media download) from the Streamlit UI.
3. Add `pyproject.toml`, `.gitignore`, `README.md`, `pytest` + `hypothesis` test suites, `ruff` + `mypy` + `bandit` checks.

### P2 — User Experience Enhancements
1. **Metadata preview:** Fetch and display title, channel, duration, and thumbnail before downloading.
2. **Format selection:** Support `mp3`, `m4a`, `wav` (audio) and `mp4` (video) with appropriate quality controls.
3. **Browser download button:** Provide `st.download_button` so users can save the completed file directly from their browser in addition to local storage.

---

## Next Steps (Universal SDLC)
- **Phase 1 (Current):** Review and approve [`contracts.md`](./contracts.md), [`blueprint.md`](./blueprint.md), and [`adr/`](./adr/).
- **Phase 2:** Completeness review and STRIDE threat model (`threat_model.md`).
- **Phase 3:** Test-first implementation (acceptance tests → core & UI implementation → unit tests).
- **Phase 4:** Static analysis (`ruff`, `mypy`, `bandit`) and bi-directional traceability audit.
- **Phase 5:** Integration & E2E validation.
