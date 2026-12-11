"""Locked acceptance tests for C-01 (URL validation), E-01, INV-01, and INV-02."""

from __future__ import annotations

import re

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.acceptance.conftest import assert_download_error, import_youtube_download

_CANONICAL_RE = re.compile(r"^https://www\.youtube\.com/watch\?v=[A-Za-z0-9_-]{11}$")
_VIDEO_ID_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-"

_video_id_strategy = st.text(alphabet=_VIDEO_ID_ALPHABET, min_size=11, max_size=11)
_scheme_strategy = st.sampled_from(["http", "https"])
_full_host_strategy = st.sampled_from(
    ["youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"]
)
_whitespace_strategy = st.text(alphabet=" \t\r\n", max_size=3)


@st.composite
def valid_youtube_url_strategy(draw: st.DrawFn) -> tuple[str, str]:
    """Generate valid YouTube URLs across all supported hosts, paths, and tracking params."""
    video_id = draw(_video_id_strategy)
    scheme = draw(_scheme_strategy)
    prefix_ws = draw(_whitespace_strategy)
    suffix_ws = draw(_whitespace_strategy)
    variant = draw(st.sampled_from(["watch", "shorts", "embed", "youtu_be"]))

    extra_params: list[str] = []
    if draw(st.booleans()):
        extra_params.append("list=PL1234567890abcdef")
    if draw(st.booleans()):
        extra_params.append("index=3")
    if draw(st.booleans()):
        extra_params.append("start_radio=1")
    if draw(st.booleans()):
        extra_params.append("si=trackingTokenXYZ")

    if variant == "youtu_be":
        url = f"{scheme}://youtu.be/{video_id}"
        if extra_params:
            url += "?" + "&".join(extra_params)
    elif variant == "shorts":
        host = draw(_full_host_strategy)
        url = f"{scheme}://{host}/shorts/{video_id}"
        if extra_params:
            url += "?" + "&".join(extra_params)
    elif variant == "embed":
        host = draw(_full_host_strategy)
        url = f"{scheme}://{host}/embed/{video_id}"
        if extra_params:
            url += "?" + "&".join(extra_params)
    else:
        host = draw(_full_host_strategy)
        query_parts = [f"v={video_id}", *extra_params]
        url = f"{scheme}://{host}/watch?" + "&".join(query_parts)

    return f"{prefix_ws}{url}{suffix_ws}", video_id


@pytest.mark.parametrize(
    "raw_url,expected_id",
    [
        ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("http://youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("  https://m.youtube.com/watch?v=dQw4w9WgXcQ&list=PL123&index=2&start_radio=1&si=abc  ", "dQw4w9WgXcQ"),
        ("https://music.youtube.com/watch?v=aB1_cD2-eF3&si=xyz", "aB1_cD2-eF3"),
        ("https://youtu.be/dQw4w9WgXcQ?si=share123&list=PL999", "dQw4w9WgXcQ"),
        ("http://www.youtube.com/shorts/dQw4w9WgXcQ?feature=share", "dQw4w9WgXcQ"),
        ("https://www.youtube.com/embed/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
    ],
)
def test_c01_validate_youtube_url_canonicalizes_valid_urls(raw_url: str, expected_id: str) -> None:
    """C-01: Valid YouTube URLs are normalized to canonical HTTPS single-video form."""
    pkg = import_youtube_download()
    result = pkg.validate_youtube_url(raw_url)
    assert result == f"https://www.youtube.com/watch?v={expected_id}"


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "   ",
        None,
        12345,
        "-https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "--exec calc",
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ" + "a" * 2049,
        "ftp://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "javascript:alert(1)",
        "file:///C:/Windows/System32/cmd.exe",
        "https://example.com/watch?v=dQw4w9WgXcQ",
        "https://evil-youtube.com/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com/watch?v=short",
        "https://www.youtube.com/watch?v=toolongvideoid123",
        "https://www.youtube.com/watch?v=bad!char@11",
        "https://www.youtube.com/playlist?list=PL1234567890",
        "https://www.youtube.com/",
    ],
)
def test_e01_validate_youtube_url_rejects_invalid_inputs(bad_url: object) -> None:
    """E-01 / INV-07: Invalid URLs raise DownloadError(ErrorCode.INVALID_URL) with sanitized message."""
    pkg = import_youtube_download()
    with pytest.raises(Exception) as exc_info:
        pkg.validate_youtube_url(bad_url)
    assert_download_error(exc_info.value, pkg.ErrorCode.INVALID_URL)


@settings(max_examples=50, deadline=None)
@given(sample=valid_youtube_url_strategy())
def test_inv01_canonical_url_idempotency(sample: tuple[str, str]) -> None:
    """INV-01: validate_youtube_url(validate_youtube_url(u)) == validate_youtube_url(u)."""
    pkg = import_youtube_download()
    raw_url, expected_id = sample
    once = pkg.validate_youtube_url(raw_url)
    twice = pkg.validate_youtube_url(once)
    assert once == f"https://www.youtube.com/watch?v={expected_id}"
    assert twice == once


@settings(max_examples=50, deadline=None)
@given(sample=valid_youtube_url_strategy())
def test_inv02_no_playlist_leakage_and_flag_safety(sample: tuple[str, str]) -> None:
    """INV-02: Output always matches canonical regex, strips playlist/tracking params, never starts with '-'."""
    pkg = import_youtube_download()
    raw_url, _ = sample
    canonical = pkg.validate_youtube_url(raw_url)
    assert _CANONICAL_RE.match(canonical), f"Non-canonical URL output: {canonical!r}"
    assert not canonical.startswith("-")
    for forbidden in ("list=", "index=", "start_radio=", "si="):
        assert forbidden not in canonical
