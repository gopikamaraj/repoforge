"""Repository-relative path normalisation and containment checks.

Paths come from Git as raw bytes. RepoForge keeps them byte-faithful (no Unicode
normalisation) but requires valid UTF-8 and rejects characters that would make
the tab-separated manifest ambiguous or that behave differently across platforms.
"""

from __future__ import annotations

import posixpath

from repoforge.core.exceptions import UnsupportedPathError

_FORBIDDEN_CHARS = {"\t": "tab", "\n": "newline", "\r": "carriage return", "\\": "backslash"}


def normalize_repo_path(raw: bytes) -> str:
    """Decode and validate a Git path. Returns a POSIX relative path."""
    try:
        path = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise UnsupportedPathError(
            "Path is not valid UTF-8", path_repr=repr(raw)
        ) from exc
    for char, name in _FORBIDDEN_CHARS.items():
        if char in path:
            raise UnsupportedPathError(f"Path contains a {name}", path=path)
    if not path or path.startswith("/"):
        raise UnsupportedPathError("Path must be relative and non-empty", path=path)
    parts = path.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise UnsupportedPathError("Path has empty, '.' or '..' components", path=path)
    return path


def path_sort_key(path: str) -> bytes:
    """Lexicographic order on UTF-8 bytes: platform- and locale-independent."""
    return path.encode("utf-8")


def resolve_relative(link_path: str, target: str) -> str | None:
    """Resolve ``target`` relative to the directory of ``link_path``.

    Returns the normalised repo-relative path, or ``None`` if it escapes the
    repository root. Does not follow further symlinks.
    """
    base = posixpath.dirname(link_path)
    joined = posixpath.normpath(posixpath.join(base, target)) if base else posixpath.normpath(target)
    if joined == ".":
        return ""
    if joined == ".." or joined.startswith("../") or joined.startswith("/"):
        return None
    return joined
