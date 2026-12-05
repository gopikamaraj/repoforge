"""Materialise a pinned commit, apply a patch, and observe exactly what changed on disk."""

from __future__ import annotations

import codecs
import fnmatch
import io
import os
import re
import shutil
import subprocess
import tarfile
from dataclasses import dataclass
from pathlib import Path

from repoforge.core.hashing import sha256_file
from repoforge.repository.git import GitRepository


def materialise(repo: GitRepository, commit: str, destination: Path) -> None:
    """Extract the commit's tracked files with ``git archive`` (ADR-002); never copies the working directory."""
    destination.mkdir(parents=True, exist_ok=True)
    archive = subprocess.run(  # noqa: S603
        ["git", "archive", "--format=tar", commit], cwd=repo.root, capture_output=True, check=True  # noqa: S607
    ).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(destination, filter="data")  # noqa: S202 - the "data" filter rejects unsafe members


def tree_state(root: Path) -> dict[str, str]:
    """path -> 'file:<sha256>:<exec>' | 'link:<target>' for every non-directory entry."""
    state: dict[str, str] = {}
    for current, dirs, files in os.walk(root):
        dirs.sort()
        for name in sorted(files):
            path = Path(current) / name
            rel = path.relative_to(root).as_posix()
            if path.is_symlink():
                state[rel] = f"link:{os.readlink(path)}"
            else:
                state[rel] = f"file:{sha256_file(path)}:{int(os.access(path, os.X_OK))}"
    return state


@dataclass(frozen=True)
class PatchOutcome:
    applied: bool
    detail: str
    changed: tuple[str, ...]
    new_symlinks: tuple[str, ...]


# Lines of ``git apply --summary`` that announce a symlink being created.
_SYMLINK_SUMMARY = re.compile(r"^ (?:create mode 120000|mode change \d{6} => 120000) (.+)$")


def _unquote_git_path(path: str) -> str:
    """Undo git's C-style quoting of unusual path names (for example ``"a\\tb"``)."""
    if len(path) >= 2 and path[0] == path[-1] == '"':
        raw = codecs.escape_decode(path[1:-1].encode("utf-8"))[0]
        return raw.decode("utf-8", "replace")  # type: ignore[union-attr]
    return path


def patch_symlinks(workspace: Path, patch: str) -> set[str]:
    """Paths the patch turns into symlinks, according to git's own patch parser.

    The on-disk observation in :func:`apply_patch` is authoritative where symlinks
    exist, but Git for Windows defaults to ``core.symlinks=false`` and writes a link
    as a plain file holding its target, so the disk shows no symlink (ADR-018 note).
    """
    proc = subprocess.run(  # noqa: S603
        ["git", "-c", "core.quotepath=false", "apply", "--summary", "-"],  # noqa: S607
        cwd=workspace, input=patch.encode("utf-8"), capture_output=True, check=False,
    )
    if proc.returncode != 0:
        return set()
    found = set()
    for line in proc.stdout.decode("utf-8", "replace").splitlines():
        match = _SYMLINK_SUMMARY.match(line)
        if match:
            found.add(_unquote_git_path(match.group(1)))
    return found


def apply_patch(workspace: Path, patch: str) -> PatchOutcome:
    declared_links = patch_symlinks(workspace, patch)
    before = tree_state(workspace)
    proc = subprocess.run(  # noqa: S603
        ["git", "apply", "--whitespace=nowarn", "-"],  # noqa: S607
        cwd=workspace, input=patch.encode("utf-8"), capture_output=True, check=False,
    )
    if proc.returncode != 0:
        # git apply is atomic: on failure nothing was changed.
        return PatchOutcome(False, proc.stderr.decode("utf-8", "replace").strip()[:1000], (), ())
    after = tree_state(workspace)
    changed = tuple(sorted(p for p in set(before) | set(after) if before.get(p) != after.get(p)))
    on_disk = {p for p in changed if after.get(p, "").startswith("link:")}
    # Union: a link git declares counts even if this host wrote it as a plain file.
    links = tuple(sorted(on_disk | declared_links))
    return PatchOutcome(True, "", changed, links)


def protected_violations(changed: tuple[str, ...], globs: tuple[str, ...]) -> list[str]:
    return [p for p in changed if any(fnmatch.fnmatchcase(p, g) for g in globs)]


def fresh_copy(source: Path, destination: Path) -> Path:
    shutil.copytree(source, destination, symlinks=True)
    return destination
