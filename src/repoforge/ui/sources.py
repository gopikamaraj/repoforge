"""Read-only access to repository data for the product pages (Code Factory, Research).

A source is a path in this worktree, or ``<ref>:<path>`` for a file committed on another branch, read with
``git show`` (Phase 5 and Wave 1 live on their own branches). Nothing here writes, and the paths are checked:

* relative, no ``..``, no drive letters;
* never a ``.env`` file or anything under ``.git``, ``.repoforge``, ``repoforge-data`` or ``workspace``;
* refs are plain branch names (letters, digits, ``/._-``).

Every read is cached for the life of the process, because the evidence is committed and does not change under a
running server; ``clear()`` drops the cache.

A public clone has only ``main`` and ``preview``, not the research branches. When ``<ref>`` is not in this clone, a
``<ref>:<path>`` source is read from ``docs/branch-copies/<ref>/<path>``: a byte-for-byte copy of the file at the
branch's head, committed for exactly the files the pages read (``scripts/post/branch_copies.py``).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from functools import lru_cache
from pathlib import Path, PurePosixPath
from typing import Any

REPO = Path(__file__).resolve().parents[3]
_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9/._-]{0,100}$")
_DENY_PARTS = {".git", ".repoforge", "repoforge-data", "workspace", "node_modules", ".venv"}
BRANCH_COPIES = "docs/branch-copies"


def _is_secret_name(name: str) -> bool:
    n = name.lower()
    return n == ".env" or n.startswith(".env.") and n != ".env.example"


def check_path(path: str) -> str:
    """The normalised relative POSIX path, or ValueError."""
    p = str(path or "").replace("\\", "/").strip()
    if not p or p.startswith("/") or re.match(r"^[A-Za-z]:", p):
        raise ValueError("paths must be relative to the repository")
    parts = PurePosixPath(p).parts
    if any(x in ("..", "") for x in parts):
        raise ValueError("path escapes the repository")
    if any(x in _DENY_PARTS for x in parts) or any(_is_secret_name(x) for x in parts):
        raise ValueError("that path is not served")
    return "/".join(parts)


def split(src: str) -> tuple[str | None, str]:
    """``ref:path`` -> (ref, path); a plain path -> (None, path)."""
    if ":" in src and not re.match(r"^[A-Za-z]:[\\/]", src):
        ref, path = src.split(":", 1)
        if not _REF.match(ref) or ".." in ref:
            raise ValueError("bad ref")
        return ref, check_path(path)
    return None, check_path(src)


def _git(*args: str) -> bytes | None:
    try:
        r = subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, timeout=30, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


@lru_cache(maxsize=4096)
def read_bytes(src: str) -> bytes | None:
    ref, path = split(src)
    if ref is None:
        f = REPO / path
        return f.read_bytes() if f.is_file() else None
    b = _git("show", f"{ref}:{path}")
    if b is None and not branch_exists(ref):
        f = REPO / BRANCH_COPIES / ref / path
        return f.read_bytes() if f.is_file() else None
    return b


def read_text(src: str) -> str | None:
    b = read_bytes(src)
    return None if b is None else b.decode("utf-8", errors="replace").replace("\r\n", "\n")


def read_json(src: str) -> Any:
    t = read_text(src)
    if t is None:
        return None
    try:
        return json.loads(t)
    except ValueError:
        return None


def exists(src: str) -> bool:
    ref, path = split(src)
    if ref is None:
        return (REPO / path).exists()
    return path in set(tree(ref, path.rsplit("/", 1)[0] if "/" in path else "")) or bool(tree(ref, path))


@lru_cache(maxsize=512)
def _ls_tree(ref: str, prefix: str) -> tuple[str, ...]:
    out = _git("ls-tree", "-r", "--name-only", ref, "--", prefix or ".")
    return tuple(out.decode("utf-8", errors="replace").splitlines()) if out else ()


def tree(ref: str | None, prefix: str) -> list[str]:
    """Every file path under ``prefix`` (recursive), on ``ref`` or in the worktree."""
    prefix = check_path(prefix) if prefix else ""
    if ref is not None:
        if not _REF.match(ref):
            raise ValueError("bad ref")
        if not branch_exists(ref):  # a public clone: the committed copies of that branch's files
            base = f"{BRANCH_COPIES}/{ref}"
            return [p.removeprefix(base + "/") for p in tree(None, f"{base}/{prefix}" if prefix else base)]
        return [p for p in _ls_tree(ref, prefix) if not any(_is_secret_name(x) for x in p.split("/"))]
    root = REPO / prefix if prefix else REPO
    if not root.exists():
        return []
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        here = Path(dirpath)
        # prune denied folders, and Harbor's per-run copy of the target repository (artifacts/app, git-ignored, huge)
        dirnames[:] = [d for d in dirnames if d not in _DENY_PARTS and not _is_secret_name(d)
                       and not (d == "app" and here.name == "artifacts")]
        base = here.relative_to(REPO).as_posix()
        for name in filenames:
            if not _is_secret_name(name):
                out.append(name if base == "." else f"{base}/{name}")
    return sorted(out)


def src_of(ref: str | None, path: str) -> str:
    return f"{ref}:{path}" if ref else path


@lru_cache(maxsize=64)
def branch_exists(ref: str) -> bool:
    return bool(_REF.match(ref)) and _git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}") is not None


def clear() -> None:
    read_bytes.cache_clear()
    _ls_tree.cache_clear()
    branch_exists.cache_clear()
