"""Error message and filename sanitization helpers (INV-04, INV-07)."""

from __future__ import annotations

import re

_TRACEBACK_MARKER = "Traceback (most recent call last)"
_WINDOWS_PATH_RE = re.compile(r"[A-Za-z]:[\\/][^\s\"']*")
_UNC_PATH_RE = re.compile(r"\\\\[^\s\"']+")
_POSIX_PATH_RE = re.compile(
    r"(?:/home/|/Users/|/tmp/|/var/|/etc/|/root/|/opt/|/usr/|/private/)[^\s\"']*"
)
_FILE_URI_RE = re.compile(r"file://[^\s\"']+", re.IGNORECASE)
_WHITESPACE_RE = re.compile(r"\s+")

_UNSAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
_MULTI_DOT_RE = re.compile(r"\.{2,}")
_WINDOWS_RESERVED_NAMES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }
)
_MAX_STEM_LENGTH = 120


def sanitize_error_message(raw_message: str, fallback: str) -> str:
    """Strip host filesystem paths and Python tracebacks from error messages (INV-07)."""
    if not isinstance(raw_message, str):
        return fallback

    text = raw_message
    tb_index = text.find(_TRACEBACK_MARKER)
    if tb_index != -1:
        text = text[:tb_index]

    text = _FILE_URI_RE.sub("[path]", text)
    text = _WINDOWS_PATH_RE.sub("[path]", text)
    text = _UNC_PATH_RE.sub("[path]", text)
    text = _POSIX_PATH_RE.sub("[path]", text)

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    summary = lines[0] if lines else ""
    if summary.upper().startswith("ERROR:"):
        summary = summary[6:].strip()

    summary = _WHITESPACE_RE.sub(" ", summary).strip()
    if len(summary) > 240:
        summary = summary[:237].rstrip() + "..."

    if not summary or summary == "[path]":
        return fallback

    if (
        _WINDOWS_PATH_RE.search(summary)
        or _POSIX_PATH_RE.search(summary)
        or _TRACEBACK_MARKER in summary
    ):
        return fallback

    return summary


def sanitize_filename_stem(title: str, fallback: str = "video") -> str:
    """Convert an untrusted video title into a safe single-segment ASCII filename stem."""
    cleaned = _UNSAFE_FILENAME_RE.sub("_", title or "")
    cleaned = _MULTI_DOT_RE.sub("_", cleaned)
    cleaned = cleaned.strip("._-")
    if not cleaned:
        cleaned = fallback

    if len(cleaned) > _MAX_STEM_LENGTH:
        cleaned = cleaned[:_MAX_STEM_LENGTH].rstrip("._-") or fallback

    if cleaned.upper() in _WINDOWS_RESERVED_NAMES:
        cleaned = f"{cleaned}_media"

    return cleaned
