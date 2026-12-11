# Diff Report — Plan vs. Result (`main..sdlc/youtube-download-upgrade`)

- **Branch:** `sdlc/youtube-download-upgrade` (HEAD `69f2b2e`) vs. `main` (`f418f9d`)
- **SDLC Tier / Mode:** Standard · Autonomous (`auto`) · **0 Rejections**
- **Locked Acceptance Baseline SHA:** `29192cf` (`tests/acceptance/` unchanged since lock)
- **Diff Totals:** `38 files changed, 4014 insertions(+), 307 deletions(-)`

---

## 1. Before vs. After (Legacy Scripts → New Architecture)

| Area | Before (`main`) | After (`sdlc/youtube-download-upgrade`) |
| :--- | :--- | :--- |
| **Entry points** | Two diverged scripts: `youtubeDownload.py` & `youtubeDownload-V1.py` | Unified `app.py` (thin Streamlit UI) + decoupled `youtube_download/` package; legacy scripts archived to `delete/` |
| **yt-dlp integration** | `subprocess.Popen(['yt-dlp', ...])` with pipe deadlock & CLI flag injection risks | In-process `yt_dlp.YoutubeDL` Python API with structured `progress_hooks` (`youtube_download/downloader.py`) |
| **Audio quality flag** | Bare numbers (`"320"`, `"192"`) — invalid for `yt-dlp` bitrate | Formatted as `f"{bitrate}K"` (`64K`..`320K`) for `mp3`/`m4a`; `None` for `wav`/`mp4` |
| **URL & playlist safety** | Raw unvalidated URL; `&list=` could trigger full playlist download | Strict allowlist + 11-char video ID canonicalization (`C-01`), strips `list`/`index`/`start_radio`/`si`, enforces `noplaylist=True` |
| **FFmpeg resolution** | Hardcoded `C:\Users\hebe1\opt\ffmpeg\bin` in V1 | Cross-platform `FFMPEG_LOCATION` env var → `shutil.which("ffmpeg")` (`youtube_download/ffmpeg.py`) |
| **Output & storage** | V1 omitted `--output` (saved to cwd instead of `downloads/`) | Validated writable `output_dir` (`downloads/` default), `is_relative_to` containment check, `<title>_[<bitrate>kbps].<ext>` for `mp3`/`m4a` & `<title>.<ext>` for `wav`/`mp4`, `.part` cleanup on failure |
| **Error handling** | Bare `except:`; exposed `os.getcwd()`, FFmpeg path, raw commands & stderr in UI | Closed `ErrorCode` taxonomy (`E-01..E-12`), `DownloadError`, host-path & traceback sanitization (`youtube_download/sanitize.py`) |
| **Formats & UX** | MP3 only, no preview, no browser download | Metadata preview (`C-03`), `mp3`/`m4a`/`wav`/`mp4` (`C-04`), conditional bitrate selector, live progress bar, `st.download_button` (`C-05`) |
| **Testing, Lint & CI** | None (no `pyproject.toml`, `.gitignore`, `README.md`, tests, or CI) | `pyproject.toml`, `.gitignore`, `README.md`, `CHANGELOG.md`, 94 acceptance + 57 unit + 5 smoke E2E tests, `ruff`, `mypy --strict`, `bandit`, GitHub Actions `sdlc-ci.yml` + `dependabot.yml` |

---

## 2. Plan vs. Result Traceability

### Roadmap (`PROPOSAL.md` — P0 + P1 + P2)

| Scope | Planned Item | Status | Implemented In |
| :--- | :--- | :--- | :--- |
| **P0** | Consolidate into single app; archive legacy scripts to `delete/` | Done | `app.py`, `youtube_download/`, `delete/youtubeDownload*.py` |
| **P0** | Strict YouTube URL validation & flag-injection prevention | Done | `youtube_download/validator.py` (`C-01`, `E-01`) |
| **P0** | Fix bitrate formatting (`64K`–`320K`) & single-video `noplaylist=True` | Done | `youtube_download/validator.py`, `youtube_download/downloader.py` |
| **P0** | Portable FFmpeg resolution (`FFMPEG_LOCATION` → `PATH`) | Done | `youtube_download/ffmpeg.py` (`C-02`, `E-07`) |
| **P0** | Timeout, max-duration guardrails, `.part` cleanup, sanitized errors | Done | `youtube_download/downloader.py`, `youtube_download/sanitize.py` |
| **P1** | Replace `subprocess` with `yt_dlp.YoutubeDL` Python API + `progress_hooks` | Done | `youtube_download/downloader.py` |
| **P1** | Decouple core services from Streamlit UI | Done | `youtube_download/` (0 Streamlit imports) + `app.py` (0 `yt_dlp`/`subprocess` imports) |
| **P1** | Scaffolding: `pyproject.toml`, `.gitignore`, `README.md`, tests, lint/SAST, CI | Done | `pyproject.toml`, `.gitignore`, `README.md`, `tests/`, `.github/workflows/sdlc-ci.yml` |
| **P2** | Metadata preview (title, uploader, duration, thumbnail) | Done | `youtube_download/downloader.py` (`C-03`), `app.py` (`C-05`) |
| **P2** | Multi-format support (`mp3`, `m4a`, `wav`, `mp4`) | Done | `youtube_download/models.py`, `youtube_download/downloader.py`, `app.py` |
| **P2** | Browser download button (`st.download_button`) | Done | `app.py` (`st.session_state` + `st.download_button`) |

### Design Contracts (`design.md`)

| Contract / Group | IDs Covered | Implementation | Locked Acceptance / Smoke Tests |
| :--- | :--- | :--- | :--- |
| **URL Validation** | `C-01`, `E-01`, `INV-01`, `INV-02` | `youtube_download/validator.py` | `tests/acceptance/test_c01_url_validation.py` |
| **FFmpeg Resolver** | `C-02`, `E-07`, `INV-03` | `youtube_download/ffmpeg.py` | `tests/acceptance/test_c02_ffmpeg_resolver.py` |
| **Metadata Preview** | `C-03`, `E-01`, `E-05`, `E-08`, `E-10` | `youtube_download/downloader.py` | `tests/acceptance/test_c03_metadata.py` |
| **Media Download** | `C-04`, `E-01..E-12`, `INV-04..INV-07` | `youtube_download/downloader.py`, `models.py`, `sanitize.py` | `tests/acceptance/test_c04_download_media.py` |
| **Streamlit UI** | `C-05`, `J-01..J-04` | `app.py` | `tests/acceptance/test_c05_streamlit_ui.py`, `tests/acceptance/smoke/test_smoke_journeys.py` |

### Plan Deviations / Autonomous Decisions (`modify_review.md`)
- **Zero deviations** from the approved `design.md` contracts, error taxonomy, invariants, or blueprint.
- **MR-01 (autonomous fix):** Added `.gitignore` and removed `tests/acceptance/__pycache__` from the git index before locking baseline SHA `29192cf`.
- **MR-02 (critical stop `I`):** Stopped before pushing to remote, opening a PR, or merging into `main` pending user approval.

---

## 3. Commits & File Inventory (`main..HEAD`)

### Commits on `sdlc/youtube-download-upgrade`
1. `a8e4010` — `test(acceptance): baseline for youtube-download-upgrade`
2. `29192cf` — `test(acceptance): clean __pycache__ from locked baseline and add .gitignore` *(Locked Baseline SHA)*
3. `5c66533` — `chore(sdlc): record locked baseline SHA and coder checkpoint 1` *(Coder Checkpoint SHA)*
4. `69f2b2e` — `feat: upgrade YoutubeDownload with decoupled yt-dlp API, Streamlit UI, and CI gates`

### Changed Files by Category
- **Core Package (`youtube_download/`, +903 lines):** `__init__.py` (+30), `models.py` (+96), `validator.py` (+208), `ffmpeg.py` (+69), `sanitize.py` (+82), `downloader.py` (+418)
- **UI Entrypoint (+164 lines):** `app.py` (+164)
- **Locked Acceptance & Smoke Tests (`tests/acceptance/`, +1,526 lines):** `conftest.py` (+288), `test_c01_url_validation.py` (+136), `test_c02_ffmpeg_resolver.py` (+92), `test_c03_metadata.py` (+125), `test_c04_download_media.py` (+523), `test_c05_streamlit_ui.py` (+181), `smoke/test_smoke_journeys.py` (+179), `__init__.py` files (+2)
- **Unit Tests (`tests/unit/`, +516 lines):** `test_validator.py` (+150), `test_ffmpeg.py` (+66), `test_downloader.py` (+179), `test_app_ui.py` (+120), `__init__.py` (+1)
- **Project, Docs & CI (+905 lines):** `pyproject.toml` (+58), `README.md` (+65), `CHANGELOG.md` (+27), `.gitignore` (+26), `.github/workflows/sdlc-ci.yml` (+101), `.github/dependabot.yml` (+16), `.agents/rules/sdlc-guardrails.md` (+28), `.agents/rules/sdlc-project.md` (+10), `PROPOSAL.md` (+56), `design.md` (+342), `task.md` (+99), `modify_review.md` (+31), `adr/0001..0003` (+46)
- **Archived from Repo Root (-307 lines in git; preserved locally in `delete/`):** `youtubeDownload.py` (-138 → `delete/youtubeDownload.py`), `youtubeDownload-V1.py` (-169 → `delete/youtubeDownload-V1.py`). Earlier drafts `contracts.md` and `blueprint.md` are also archived in `delete/`.

---

## 4. Verification Summary

| Check | Result |
| :--- | :--- |
| Locked acceptance tests (`pytest tests/acceptance --ignore=tests/acceptance/smoke`) | **94 passed** (0 failed) |
| Unit tests (`pytest tests/unit`) | **57 passed** (0 failed) |
| Smoke E2E tests against live `127.0.0.1:8501` (`pytest tests/acceptance/smoke`) | **5 passed** (0 failed) |
| Acceptance lock integrity (`git diff --stat 29192cf -- tests/acceptance`) | **Clean** (empty) |
| Linter (`ruff check .`) | **0 findings** |
| Type checker (`mypy --strict youtube_download` & `mypy app.py`) | **0 issues** |
| SAST (`bandit -r youtube_download app.py`) | **0 issues** |
