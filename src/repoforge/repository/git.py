"""Thin, read-only wrapper over the Git CLI.

Design choices (see ARCHITECTURE_DECISIONS.md, ADR-003):
* Git CLI via subprocess, argument lists only (no shell), so no GitPython dependency.
* GIT_OPTIONAL_LOCKS=0 so ``git status`` never rewrites the index of the inspected repo.
* File contents are read from the object database (``git cat-file --batch``), not the
  working tree, so the snapshot reflects the commit exactly.
"""

from __future__ import annotations

import logging
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType
from urllib.parse import urlsplit, urlunsplit

from repoforge.core.exceptions import (
    CommitNotFoundError,
    EmptyRepositoryError,
    GitCommandError,
    NotAGitRepositoryError,
)

log = logging.getLogger("repoforge.repository.git")


@dataclass(frozen=True)
class RawTreeEntry:
    mode: str
    obj_type: str
    oid: str
    size: int | None
    path: bytes


@dataclass(frozen=True)
class StatusEntry:
    code: str
    path: str


def _git_env() -> dict[str, str]:
    env = dict(os.environ)
    env.update(
        {
            "GIT_OPTIONAL_LOCKS": "0",
            "GIT_TERMINAL_PROMPT": "0",
            "LC_ALL": "C",
            "GIT_PAGER": "cat",
        }
    )
    return env


def redact_url(url: str) -> str:
    """Remove credentials from a remote URL. scp-like ``user@host:path`` is left as-is."""
    if "://" not in url:
        return url
    parts = urlsplit(url)
    if "@" not in parts.netloc:
        return url
    userinfo, host = parts.netloc.rsplit("@", 1)
    if parts.scheme in ("http", "https"):
        netloc = host  # tokens are commonly carried in the username for HTTPS
    else:
        user = userinfo.split(":", 1)[0]
        netloc = f"{user}@{host}" if user else host
    return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))


class GitRepository:
    def __init__(self, path: Path) -> None:
        candidate = path.expanduser().resolve()
        if not candidate.exists():
            raise NotAGitRepositoryError("Path does not exist", path=str(candidate))
        if not candidate.is_dir():
            raise NotAGitRepositoryError("Path is not a directory", path=str(candidate))
        try:
            top = self._run_raw(["rev-parse", "--show-toplevel"], cwd=candidate).decode().strip()
        except GitCommandError as exc:
            raise NotAGitRepositoryError(
                "Not inside a Git working tree", path=str(candidate), git_error=exc.details.get("stderr")
            ) from exc
        self.root = Path(top).resolve()
        if self._run(["rev-parse", "--is-bare-repository"]).decode().strip() == "true":
            raise NotAGitRepositoryError("Bare repositories are not supported", path=str(self.root))

    # -- process helpers ---------------------------------------------------

    @staticmethod
    def _run_raw(args: list[str], cwd: Path, check: bool = True) -> bytes:
        cmd = ["git", "-c", "core.quotepath=off", *args]
        log.debug("git", extra={"fields": {"argv": cmd, "cwd": str(cwd)}})
        try:
            proc = subprocess.run(cmd, cwd=cwd, env=_git_env(), capture_output=True, check=False)
        except FileNotFoundError as exc:
            raise GitCommandError("git executable not found on PATH") from exc
        if check and proc.returncode != 0:
            raise GitCommandError(
                f"git {' '.join(args[:2])} failed",
                argv=cmd,
                returncode=proc.returncode,
                stderr=proc.stderr.decode(errors="replace").strip(),
            )
        return proc.stdout

    def _run(self, args: list[str], check: bool = True) -> bytes:
        return self._run_raw(args, cwd=self.root, check=check)

    def _try(self, args: list[str]) -> str | None:
        cmd = ["git", "-c", "core.quotepath=off", *args]
        proc = subprocess.run(cmd, cwd=self.root, env=_git_env(), capture_output=True, check=False)
        if proc.returncode != 0:
            return None
        return proc.stdout.decode(errors="replace").strip()

    # -- queries -----------------------------------------------------------

    def resolve_commit(self, rev: str = "HEAD") -> str:
        if rev.startswith("-"):
            raise CommitNotFoundError("Revision must not start with '-'", revision=rev)
        sha = self._try(["rev-parse", "--verify", "--quiet", "--end-of-options", f"{rev}^{{commit}}"])
        if sha:
            return sha
        if rev == "HEAD" and not self._try(["rev-list", "-n", "1", "--all"]):
            raise EmptyRepositoryError("Repository has no commits", path=str(self.root))
        raise CommitNotFoundError("Revision does not resolve to a commit", revision=rev)

    def tree_of(self, commit: str) -> str:
        return self._run(["rev-parse", "--verify", f"{commit}^{{tree}}"]).decode().strip()

    def current_branch(self) -> str | None:
        return self._try(["symbolic-ref", "--short", "-q", "HEAD"]) or None

    def head_commit(self) -> str | None:
        return self._try(["rev-parse", "--verify", "--quiet", "HEAD"]) or None

    def is_shallow(self) -> bool:
        return self._run(["rev-parse", "--is-shallow-repository"]).decode().strip() == "true"

    def remote_url(self, name: str = "origin") -> str | None:
        """The URL as configured in the repository, credentials removed.

        ``git remote get-url`` applies ``url.*.insteadOf`` rewrites from the operator's
        environment; the raw config value does not, so it is what we record (ADR-006).
        """
        url = self._try(["config", "--get", f"remote.{name}.url"])
        return redact_url(url) if url else None

    def root_commits(self, commit: str) -> list[str]:
        out = self._run(["rev-list", "--max-parents=0", commit]).decode().split()
        return sorted(out)

    def status(self) -> list[StatusEntry]:
        out = self._run(["status", "--porcelain=v1", "-z", "--untracked-files=all", "--ignore-submodules=none"])
        entries: list[StatusEntry] = []
        records = out.split(b"\0")
        i = 0
        while i < len(records):
            rec = records[i]
            i += 1
            if not rec:
                continue
            code = rec[:2].decode(errors="replace")
            path = rec[3:].decode(errors="replace")
            entries.append(StatusEntry(code=code, path=path))
            if code[0] in ("R", "C"):
                i += 1  # rename/copy: next record is the source path
        return entries

    def is_ignored(self, relative_path: str) -> bool:
        proc = subprocess.run(
            ["git", "check-ignore", "-q", "--no-index", "--", relative_path],
            cwd=self.root, env=_git_env(), capture_output=True, check=False,
        )
        return proc.returncode == 0

    def ls_tree(self, commit: str) -> list[RawTreeEntry]:
        out = self._run(["ls-tree", "-r", "-z", "-l", "--full-tree", commit])
        entries: list[RawTreeEntry] = []
        for record in out.split(b"\0"):
            if not record:
                continue
            meta, path = record.split(b"\t", 1)
            mode, obj_type, oid, size = meta.decode().split()
            entries.append(
                RawTreeEntry(mode=mode, obj_type=obj_type, oid=oid, size=None if size == "-" else int(size), path=path)
            )
        return entries

    def blob_reader(self) -> BlobReader:
        return BlobReader(self.root)


class BlobReader:
    """Streams blob contents through one long-lived ``git cat-file --batch`` process."""

    def __init__(self, root: Path) -> None:
        self._root = root
        self._proc: subprocess.Popen[bytes] | None = None

    def __enter__(self) -> BlobReader:
        self._proc = subprocess.Popen(
            ["git", "cat-file", "--batch"],
            cwd=self._root, env=_git_env(),
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        return self

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        if self._proc is not None:
            assert self._proc.stdin is not None
            self._proc.stdin.close()
            self._proc.wait(timeout=30)
            self._proc = None

    def read(self, oid: str) -> bytes:
        if self._proc is None or self._proc.stdin is None or self._proc.stdout is None:
            raise GitCommandError("BlobReader used outside its context")
        self._proc.stdin.write(oid.encode() + b"\n")
        self._proc.stdin.flush()
        header = self._proc.stdout.readline().decode().strip()
        parts = header.split()
        if len(parts) != 3 or parts[1] != "blob":
            raise GitCommandError("Unexpected cat-file response", oid=oid, header=header)
        size = int(parts[2])
        data = self._proc.stdout.read(size)
        trailer = self._proc.stdout.read(1)
        if len(data) != size or trailer != b"\n":
            raise GitCommandError("Truncated blob read", oid=oid, expected=size, got=len(data))
        return data
