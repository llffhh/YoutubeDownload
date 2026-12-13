# ADR-0002: Resolve FFmpeg via `FFMPEG_LOCATION` and `PATH`

## Context
`youtubeDownload-V1.py` hardcoded `--ffmpeg-location r"C:\Users\hebe1\opt\ffmpeg\bin"` and displayed that path in the Streamlit UI. This fails on any other machine or OS and discloses local user filesystem paths in the UI. Meanwhile, `youtubeDownload.py` omitted `--ffmpeg-location` completely, causing failures when FFmpeg is installed outside the system `PATH`.

## Decision
Resolve FFmpeg dynamically in `resolve_ffmpeg_location()` with the following precedence:
1. Check the `FFMPEG_LOCATION` environment variable (supporting either a directory containing `ffmpeg` or a direct path to the `ffmpeg` executable).
2. Fall back to `shutil.which("ffmpeg")` on the system `PATH`.
3. If neither yields an existing executable, raise `DownloadError(ErrorCode.FFMPEG_NOT_FOUND, ...)` with a sanitized instructional message.

## Consequences
- **Positive:** Portable across Windows, macOS, and Linux; zero hardcoded personal paths in source code; works both when FFmpeg is on `PATH` and when placed in a custom directory (such as `C:\Users\hebe1\opt\ffmpeg\bin`) by setting `FFMPEG_LOCATION`.
- **Negative:** Users whose FFmpeg is not on `PATH` must set the `FFMPEG_LOCATION` environment variable (documented in `README.md`).
