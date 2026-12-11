"""Streamlit web UI entrypoint for YoutubeDownload (C-05)."""

from __future__ import annotations

import streamlit as st

import youtube_download

_FORMAT_OPTIONS: tuple[str, ...] = ("mp3", "m4a", "wav", "mp4")
_BITRATE_OPTIONS: tuple[int, ...] = (64, 96, 128, 192, 256, 320)
_MIME_TYPES: dict[youtube_download.MediaFormat, str] = {
    youtube_download.MediaFormat.MP3: "audio/mpeg",
    youtube_download.MediaFormat.M4A: "audio/mp4",
    youtube_download.MediaFormat.WAV: "audio/wav",
    youtube_download.MediaFormat.MP4: "video/mp4",
}


def format_duration(seconds: int) -> str:
    """Format duration in seconds as ``MM:SS`` or ``H:MM:SS``."""
    total = max(0, int(seconds))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def _init_session_state() -> None:
    """Ensure required session state keys are initialized."""
    defaults: dict[str, object] = {
        "preview_metadata": None,
        "download_result": None,
        "download_bytes": None,
        "download_filename": None,
        "download_mime": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _clear_download_state() -> None:
    """Reset cached download artifact state."""
    st.session_state["download_result"] = None
    st.session_state["download_bytes"] = None
    st.session_state["download_filename"] = None
    st.session_state["download_mime"] = None


def _render_metadata_preview(meta: youtube_download.VideoMetadata) -> None:
    """Render metadata preview card for a fetched YouTube video."""
    st.subheader(meta.title)
    st.caption(
        f"Uploader: {meta.uploader} | Duration: {format_duration(meta.duration_seconds)}"
    )
    if meta.thumbnail_url:
        st.image(meta.thumbnail_url)


def main() -> None:
    """Render and handle the Streamlit YouTube Media Downloader UI."""
    st.set_page_config(
        page_title="YouTube Media Downloader",
        page_icon="🎵",
        layout="centered",
    )
    _init_session_state()

    st.title("YouTube Media Downloader")
    st.write(
        "Preview video details and download single YouTube videos as MP3, M4A, WAV, or MP4."
    )

    url_input = st.text_input(
        "YouTube Video URL",
        placeholder="https://www.youtube.com/watch?v=...",
    )

    selected_format = st.selectbox(
        "Output Format",
        options=list(_FORMAT_OPTIONS),
        index=0,
    )

    selected_bitrate: int | None = None
    if selected_format in {"mp3", "m4a"}:
        selected_bitrate = st.selectbox(
            "Audio Bitrate (kbps)",
            options=list(_BITRATE_OPTIONS),
            index=3,
        )

    col_preview, col_download = st.columns(2)
    with col_preview:
        preview_clicked = st.button("Preview Video")
    with col_download:
        download_clicked = st.button("Download")

    if preview_clicked:
        try:
            meta = youtube_download.fetch_video_metadata(url_input)
            st.session_state["preview_metadata"] = meta
        except youtube_download.DownloadError as exc:
            st.session_state["preview_metadata"] = None
            st.error(exc.message)
        except Exception:
            st.session_state["preview_metadata"] = None
            st.error("Unable to fetch video metadata. Please check the URL and try again.")

    if download_clicked:
        progress_bar = st.progress(0.0)
        status_placeholder = st.empty()

        def _on_progress(event: youtube_download.ProgressEvent) -> None:
            pct = max(0.0, min(1.0, event.percent))
            progress_bar.progress(pct)
            status_placeholder.caption(f"{event.status.capitalize()}: {int(pct * 100)}%")

        try:
            request = youtube_download.DownloadRequest(
                url=url_input,
                media_format=youtube_download.MediaFormat(selected_format),
                audio_bitrate_kbps=selected_bitrate,
            )
            result = youtube_download.download_media(request, on_progress=_on_progress)
            payload = result.file_path.read_bytes()
            st.session_state["preview_metadata"] = result.metadata
            st.session_state["download_result"] = result
            st.session_state["download_bytes"] = payload
            st.session_state["download_filename"] = result.file_path.name
            st.session_state["download_mime"] = _MIME_TYPES.get(
                result.media_format, "application/octet-stream"
            )
            st.success(f"Ready to save {result.file_path.name}")
        except youtube_download.DownloadError as exc:
            _clear_download_state()
            st.error(exc.message)
        except Exception:
            _clear_download_state()
            st.error("Download failed due to an unexpected error.")

    cached_meta = st.session_state.get("preview_metadata")
    if isinstance(cached_meta, youtube_download.VideoMetadata):
        _render_metadata_preview(cached_meta)

    cached_bytes = st.session_state.get("download_bytes")
    cached_filename = st.session_state.get("download_filename")
    cached_mime = st.session_state.get("download_mime")
    if (
        isinstance(cached_bytes, bytes)
        and isinstance(cached_filename, str)
        and isinstance(cached_mime, str)
    ):
        st.download_button(
            label=f"Save {cached_filename}",
            data=cached_bytes,
            file_name=cached_filename,
            mime=cached_mime,
        )


if __name__ == "__main__":
    main()
