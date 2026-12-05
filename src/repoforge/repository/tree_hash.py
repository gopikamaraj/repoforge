"""Deterministic source-tree hashing (hash policy ``repoforge-tree-v1``).

Scope: the blobs recorded in the Git tree of the pinned commit, read from the object
database. Working-tree files are never read, so local edits, ignored files and
filesystem metadata cannot influence the hash.

Manifest format (UTF-8, LF line endings, one record per line)::

    repoforge-source-tree-manifest/1
    policy-version<TAB><policy version>
    policy-sha256<TAB><sha256 of canonical policy JSON>
    <path><TAB><git mode><TAB><size in bytes><TAB><sha256 of content>
    ...

Records are sorted by the UTF-8 bytes of the path. For symlinks, "content" is the
link target string, as stored by Git. ``source_tree_hash = sha256(manifest bytes)``.
"""

from __future__ import annotations

import json
import logging
import posixpath
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import ValidationError

from repoforge.core.enums import EntryMode
from repoforge.core.exceptions import (
    InvalidHashPolicyError,
    LfsNotSupportedError,
    SubmodulesNotSupportedError,
    UnsafeSymlinkError,
    UnsupportedEntryError,
)
from repoforge.core.hashing import sha256_bytes
from repoforge.core.paths import normalize_repo_path, path_sort_key
from repoforge.repository.git import GitRepository, RawTreeEntry
from repoforge.repository.models import (
    ExcludedEntry,
    ExclusionRule,
    FileIndex,
    HashPolicy,
    SymlinkRecord,
    TreeEntry,
)

log = logging.getLogger("repoforge.repository.tree_hash")

MANIFEST_HEADER = "repoforge-source-tree-manifest/1"
MAX_SYMLINK_HOPS = 40
LFS_POINTER_PREFIX = b"version https://git-lfs.github.com/spec/"
_LFS_POINTER_MAX_SIZE = 1024

DEFAULT_POLICY = HashPolicy(
    version="repoforge-tree-v1",
    rules=(
        ExclusionRule(id="git-dir", kind="dir_name", value=".git", description="Git metadata (defensive)"),
        ExclusionRule(id="venv-dot", kind="virtualenv_dir", value=".venv",
                      description="Virtual environment: excluded only if it contains pyvenv.cfg"),
        ExclusionRule(id="venv", kind="virtualenv_dir", value="venv",
                      description="Virtual environment: excluded only if it contains pyvenv.cfg"),
        ExclusionRule(id="pycache", kind="dir_name", value="__pycache__", description="Python bytecode cache"),
        ExclusionRule(id="pytest-cache", kind="dir_name", value=".pytest_cache", description="pytest cache"),
        ExclusionRule(id="mypy-cache", kind="dir_name", value=".mypy_cache", description="mypy cache"),
        ExclusionRule(id="ruff-cache", kind="dir_name", value=".ruff_cache", description="ruff cache"),
        ExclusionRule(id="tox", kind="dir_name", value=".tox", description="tox environments"),
        ExclusionRule(id="nox", kind="dir_name", value=".nox", description="nox environments"),
        ExclusionRule(id="repoforge-data", kind="dir_name", value="repoforge-data",
                      description="RepoForge artifact directory"),
        ExclusionRule(id="repoforge-dot", kind="dir_name", value=".repoforge",
                      description="RepoForge artifact directory"),
        ExclusionRule(id="pyc", kind="file_suffix", value=".pyc", description="Compiled Python"),
        ExclusionRule(id="pyo", kind="file_suffix", value=".pyo", description="Compiled Python"),
    ),
)


def load_policy(path: Path) -> HashPolicy:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        policy = HashPolicy.model_validate(data)
    except (OSError, json.JSONDecodeError, ValidationError) as exc:
        raise InvalidHashPolicyError("Could not load hash policy", path=str(path), reason=str(exc)) from exc
    if policy.version == DEFAULT_POLICY.version and policy != DEFAULT_POLICY:
        raise InvalidHashPolicyError(
            "A custom policy must not reuse the built-in policy version label", version=policy.version
        )
    return policy


@dataclass
class TreeHashResult:
    index: FileIndex
    manifest: bytes
    source_tree_hash: str
    contents: dict[str, bytes] = field(default_factory=dict)

    @property
    def total_included_bytes(self) -> int:
        return sum(e.size for e in self.index.included)


@dataclass(frozen=True)
class _Entry:
    path: str
    raw: RawTreeEntry


def build_manifest(policy: HashPolicy, entries: list[TreeEntry]) -> bytes:
    lines = [
        MANIFEST_HEADER,
        f"policy-version\t{policy.version}",
        f"policy-sha256\t{policy.policy_hash()}",
    ]
    for entry in sorted(entries, key=lambda e: path_sort_key(e.path)):
        lines.append(f"{entry.path}\t{entry.mode}\t{entry.size}\t{entry.sha256}")
    return ("\n".join(lines) + "\n").encode("utf-8")


def _match_exclusion(path: str, policy: HashPolicy, virtualenv_dirs: set[str]) -> str | None:
    parts = path.split("/")
    dirs = parts[:-1]
    name = parts[-1]
    for rule in policy.rules:
        if rule.kind == "dir_name" and rule.value in dirs:
            return rule.id
        if rule.kind == "file_suffix" and name.endswith(rule.value):
            return rule.id
        if rule.kind == "virtualenv_dir":
            for depth, part in enumerate(dirs):
                if part == rule.value and "/".join(dirs[: depth + 1]) in virtualenv_dirs:
                    return rule.id
    return None


def _find_virtualenvs(paths: list[str], policy: HashPolicy) -> tuple[set[str], list[str]]:
    names = {r.value for r in policy.rules if r.kind == "virtualenv_dir"}
    confirmed = {posixpath.dirname(p) for p in paths if p.endswith("/pyvenv.cfg")}
    confirmed = {d for d in confirmed if posixpath.basename(d) in names}
    warnings: list[str] = []
    seen_named: set[str] = set()
    for p in paths:
        parts = p.split("/")[:-1]
        for depth, part in enumerate(parts):
            if part in names:
                d = "/".join(parts[: depth + 1])
                if d not in confirmed and d not in seen_named:
                    seen_named.add(d)
                    warnings.append(f"Directory '{d}' is named like a virtualenv but has no pyvenv.cfg; included")
    return confirmed, warnings


def _resolve_symlink(link: str, links: dict[str, str]) -> str:
    """Resolve like realpath, but inside the repository tree. Raises on escape, absolute or cycle."""
    target = links[link]
    if target.startswith("/"):
        raise UnsafeSymlinkError("Symlink target is absolute", path=link, target=target)
    stack = link.split("/")[:-1]  # parent directories are real directories in a Git tree
    queue = target.split("/")
    hops = 0
    while queue:
        comp = queue.pop(0)
        if comp in ("", "."):
            continue
        if comp == "..":
            if not stack:
                raise UnsafeSymlinkError("Symlink resolves outside the repository", path=link, target=target)
            stack.pop()
            continue
        candidate = "/".join([*stack, comp])
        if candidate in links:
            hops += 1
            if hops > MAX_SYMLINK_HOPS:
                raise UnsafeSymlinkError("Symlink cycle or excessive chain", path=link, target=target)
            nested = links[candidate]
            if nested.startswith("/"):
                raise UnsafeSymlinkError(
                    "Symlink chain reaches an absolute target", path=link, via=candidate, target=nested
                )
            queue = nested.split("/") + queue
            continue
        stack.append(comp)
    return "/".join(stack)


def compute_tree(
    repo: GitRepository,
    commit: str,
    policy: HashPolicy = DEFAULT_POLICY,
    keep_contents: Callable[[str], bool] | None = None,
) -> TreeHashResult:
    raw_entries = repo.ls_tree(commit)
    entries = [_Entry(path=normalize_repo_path(r.path), raw=r) for r in raw_entries]

    gitlinks = [e.path for e in entries if e.raw.mode == "160000" or e.raw.obj_type == "commit"]
    gitmodules = [e.path for e in entries if posixpath.basename(e.path) == ".gitmodules"]
    if gitlinks or gitmodules:
        raise SubmodulesNotSupportedError(
            "Git submodules are rejected by the MVP snapshot policy",
            gitlinks=gitlinks, gitmodules_files=gitmodules,
        )
    allowed_modes = {m.value for m in EntryMode}
    bad = [(e.path, e.raw.mode) for e in entries if e.raw.mode not in allowed_modes]
    if bad:
        raise UnsupportedEntryError("Unsupported Git tree entry modes", entries=bad[:20])

    all_paths = [e.path for e in entries]
    virtualenvs, warnings = _find_virtualenvs(all_paths, policy)

    links: dict[str, str] = {}
    included: list[TreeEntry] = []
    excluded: list[ExcludedEntry] = []
    contents: dict[str, bytes] = {}

    with repo.blob_reader() as reader:
        # LFS: attributes anywhere in the tree (included or not) are checked.
        for e in entries:
            if posixpath.basename(e.path) == ".gitattributes":
                text = reader.read(e.raw.oid).decode("utf-8", errors="replace")
                if "filter=lfs" in text:
                    raise LfsNotSupportedError(
                        "Git LFS is rejected by the MVP snapshot policy", gitattributes=e.path
                    )
        for e in sorted(entries, key=lambda x: path_sort_key(x.path)):
            size = e.raw.size if e.raw.size is not None else 0
            rule_id = _match_exclusion(e.path, policy, virtualenvs)
            if rule_id is not None:
                excluded.append(ExcludedEntry(path=e.path, mode=e.raw.mode, size=size, rule_id=rule_id))
                continue
            data = reader.read(e.raw.oid)
            if len(data) != size:
                raise UnsupportedEntryError("Blob size mismatch", path=e.path, ls_tree=size, read=len(data))
            if e.raw.mode == EntryMode.SYMLINK:
                try:
                    links[e.path] = data.decode("utf-8")
                except UnicodeDecodeError as exc:
                    raise UnsafeSymlinkError("Symlink target is not UTF-8", path=e.path) from exc
            elif size <= _LFS_POINTER_MAX_SIZE and data.startswith(LFS_POINTER_PREFIX):
                raise LfsNotSupportedError("File is a Git LFS pointer", path=e.path)
            included.append(TreeEntry(path=e.path, mode=e.raw.mode, size=size, sha256=sha256_bytes(data)))
            if keep_contents is not None and e.raw.mode != EntryMode.SYMLINK and keep_contents(e.path):
                contents[e.path] = data

    # Symlinks: must stay inside the repo, no cycles, and point at something that exists.
    real_files = {e.path for e in entries if e.raw.mode != EntryMode.SYMLINK}
    symlinks: list[SymlinkRecord] = []
    for link in sorted(links, key=path_sort_key):
        resolved = _resolve_symlink(link, links)
        is_dir = resolved == "" or any(p.startswith(resolved + "/") for p in real_files)
        if resolved not in real_files and not is_dir:
            raise UnsafeSymlinkError("Symlink target does not exist in the tree", path=link, target=links[link])
        symlinks.append(SymlinkRecord(path=link, target=links[link], resolved=resolved))

    manifest = build_manifest(policy, included)
    result = TreeHashResult(
        index=FileIndex(
            included=tuple(included), excluded=tuple(excluded), symlinks=tuple(symlinks), warnings=tuple(warnings)
        ),
        manifest=manifest,
        source_tree_hash=sha256_bytes(manifest),
        contents=contents,
    )
    log.info(
        "tree hashed",
        extra={"fields": {
            "commit": commit, "included": len(included), "excluded": len(excluded),
            "symlinks": len(symlinks), "source_tree_hash": result.source_tree_hash,
        }},
    )
    return result
