# ADR-0003: Decouple Core Downloader from Streamlit UI

## Context
Both legacy scripts placed URL handling, download logic, and Streamlit UI calls (`st.error`, `st.write`, `st.progress`) inside the same functions. This made it impossible to test validation, error mapping, or download invariants without a running Streamlit runtime, and led to two diverged copies (`youtubeDownload.py` and `youtubeDownload-V1.py`).

## Decision
Separate the application into:
1. A pure-Python core layer (URL validation, FFmpeg discovery, metadata extraction, and media download) with zero imports of `streamlit`.
2. A thin Streamlit UI layer (`app.py`) that renders controls, invokes core contracts, passes a progress callback to update `st.progress`, and exposes `st.download_button`.
3. Archive legacy scripts `youtubeDownload.py` and `youtubeDownload-V1.py` into `delete/` once the new application is verified.

## Consequences
- **Positive:** Core contracts and invariants are 100% testable with `pytest` and `hypothesis` without Streamlit; eliminates code duplication; allows future interfaces (e.g., CLI or FastAPI) to reuse the core layer without changes.
- **Negative:** Slightly more files than a single-file script, offset by clear module boundaries and maintainability.
