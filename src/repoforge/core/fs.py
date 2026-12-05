"""Filesystem helpers that behave the same on Linux, macOS and Windows."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

# Windows only: total wait before giving up on a transiently locked rename.
_WINDOWS_RENAME_DELAYS = (0.05, 0.1, 0.2, 0.4, 0.8, 1.6, 2.0)


def publish_dir(staging: Path, target: Path) -> None:
    """Atomically rename a fully written staging directory to its final name.

    The rename never overwrites: if ``target`` exists, ``FileExistsError`` (or the
    platform's equivalent ``OSError``) is raised and is never retried.

    On Windows, a directory rename fails with ``PermissionError`` (WinError 5) while
    another process holds a handle on a file inside it, which antivirus scanners and
    the search indexer briefly do for newly written files. That case is retried with
    a short backoff (about 5 s in total) and then re-raised.
    """
    delays = _WINDOWS_RENAME_DELAYS if sys.platform == "win32" else ()
    for delay in (*delays, None):
        try:
            os.rename(staging, target)
            return
        except PermissionError:
            if delay is None or target.exists():
                raise
            time.sleep(delay)


def portable_path(p: Path) -> str:
    """A path for a record that may be published: relative to the working folder when it lies inside it (a
    repository checkout), absolute otherwise. Absolute paths under a user's home folder would publish the user name
    (release secret scan, 2026-11-30)."""
    full = Path(p).resolve()
    try:
        return full.relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return full.as_posix()
