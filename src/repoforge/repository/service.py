"""Snapshot use cases: create, inspect, re-verify against source."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

from repoforge import __version__
from repoforge.repository.line_endings import require_lf_checkout
from repoforge.config import SNAPSHOT_SCHEMA_VERSION
from repoforge.core.exceptions import DataDirInsideRepositoryError, DirtyWorkingTreeError
from repoforge.core.hashing import sha256_json
from repoforge.repository.environment import inspect_environment, resolve_docker_image, wants_contents
from repoforge.repository.git import GitRepository
from repoforge.repository.models import HashPolicy, HashPolicyRef, RepositorySnapshot
from repoforge.repository.snapshot import (
    IntegrityReport,
    SnapshotStore,
    compute_snapshot_id,
    snapshot_identity,
)
from repoforge.repository.tree_hash import DEFAULT_POLICY, compute_tree

log = logging.getLogger("repoforge.repository.service")

MAX_REPORTED_DIRTY = 50


@dataclass(frozen=True)
class SnapshotOutcome:
    snapshot: RepositorySnapshot
    reused: bool
    path: Path
    warnings: tuple[str, ...]


def normalize_remote(url: str) -> str:
    """Map equivalent remote spellings to one key: host/path, no scheme, user, port or .git suffix.

    https://github.com/O/R.git, git@github.com:O/R, ssh://git@github.com/O/R -> github.com/O/R
    """
    if "://" in url:
        parts = urlsplit(url)
        host = (parts.hostname or "").lower()
        path = parts.path
    elif ":" in url and not url.startswith("/"):
        host_part, path = url.split(":", 1)
        host = host_part.rsplit("@", 1)[-1].lower()
    else:
        return url.rstrip("/").removesuffix(".git")  # local filesystem remote
    return f"{host}/{path.strip('/').removesuffix('.git')}"


def _repository_identity(repo: GitRepository, commit: str, shallow: bool, url: str | None) -> tuple[str, str]:
    """Descriptive identifier for the repository (ADR-006). Not part of snapshot identity."""
    if url:
        return "repo_" + sha256_json({"remote": normalize_remote(url)})[:20], "remote-url"
    if not shallow:
        roots = repo.root_commits(commit)
        return "repo_" + sha256_json({"root_commits": roots})[:20], "root-commits"
    return "repo_" + sha256_json({"commit": commit})[:20], "commit-only"


def _check_data_dir(repo: GitRepository, data_dir: Path) -> None:
    try:
        relative = data_dir.resolve().relative_to(repo.root)
    except ValueError:
        return
    rel = relative.as_posix()
    if rel == "." or not repo.is_ignored(rel + "/"):
        raise DataDirInsideRepositoryError(
            "Data directory is inside the target repository and not git-ignored; it would make the tree dirty",
            data_dir=str(data_dir), repository=str(repo.root),
        )


class SnapshotService:
    def __init__(self, data_dir: Path) -> None:
        self.store = SnapshotStore(data_dir)

    def create(
        self,
        path: Path,
        revision: str = "HEAD",
        image: str | None = None,
        build_command: str | None = None,
        test_command: str | None = None,
        policy: HashPolicy = DEFAULT_POLICY,
    ) -> SnapshotOutcome:
        repo = GitRepository(path)
        _check_data_dir(repo, self.store.data_dir)
        commit = repo.resolve_commit(revision)

        dirty = repo.status()
        if dirty:
            raise DirtyWorkingTreeError(
                "Working tree has uncommitted or untracked changes",
                repository=str(repo.root),
                changes=[f"{e.code} {e.path}" for e in dirty[:MAX_REPORTED_DIRTY]],
                total=len(dirty),
            )
        require_lf_checkout(repo.root)  # a converted clone is "clean" to git, yet patches would not apply

        tree = compute_tree(repo, commit, policy, keep_contents=wants_contents)
        docker_image = resolve_docker_image(image)
        env = inspect_environment(tree.index.included, tree.contents, docker_image)

        shallow = repo.is_shallow()
        url = repo.remote_url()
        repository_id, basis = _repository_identity(repo, commit, shallow, url)
        head = repo.head_commit()
        branch = repo.current_branch() if head == commit else None

        payloads = SnapshotStore.artifact_payloads(tree.manifest, tree.index, policy)
        draft = RepositorySnapshot(
            schema_version=SNAPSHOT_SCHEMA_VERSION,
            snapshot_id="snap_" + "0" * 20,
            repository_id=repository_id,
            repository_id_basis=basis,
            repository_url=url,
            git_commit=commit,
            git_tree=repo.tree_of(commit),
            git_branch=branch,
            is_shallow=shallow,
            source_tree_hash=tree.source_tree_hash,
            hash_policy=HashPolicyRef(version=policy.version, sha256=policy.policy_hash()),
            included_file_count=len(tree.index.included),
            excluded_file_count=len(tree.index.excluded),
            symlink_count=len(tree.index.symlinks),
            total_included_bytes=tree.total_included_bytes,
            language=env.language,
            framework=env.framework,
            python_version=env.python_version,
            environment_image=docker_image.reference,
            environment_digest=docker_image.digest,
            dependency_lock_hash=env.dependency_lock_hash,
            build_command=build_command,
            test_command=test_command,
            environment=env,
            artifacts=SnapshotStore.artifact_refs(payloads),
            analyzer_version=__version__,
            created_at=datetime.now(UTC),
        )
        snapshot = draft.model_copy(update={"snapshot_id": compute_snapshot_id(snapshot_identity(draft))})
        stored, reused = self.store.save(snapshot, payloads)
        return SnapshotOutcome(
            snapshot=stored, reused=reused,
            path=self.store.root / stored.snapshot_id, warnings=tree.index.warnings,
        )

    def inspect(self, snapshot_id: str) -> tuple[RepositorySnapshot, IntegrityReport]:
        return self.store.load(snapshot_id), self.store.verify(snapshot_id)

    def verify_against_source(self, snapshot_id: str, path: Path) -> dict[str, tuple[bool, str]]:
        """Re-derive every deterministic field from a clone and compare with the stored record.

        Reads only the object database, so the clone need not be clean or checked out at the commit.
        The Docker digest is not re-resolved (it depends on the host's image store).
        """
        snapshot = self.store.load(snapshot_id)
        policy = self.store.load_policy(snapshot_id)
        repo = GitRepository(path)
        commit = repo.resolve_commit(snapshot.git_commit)
        tree = compute_tree(repo, commit, policy, keep_contents=wants_contents)
        env = inspect_environment(tree.index.included, tree.contents, snapshot.environment.docker_image)
        stored_index = self.store.load_index(snapshot_id)

        def check(stored: object, recomputed: object) -> tuple[bool, str]:
            return stored == recomputed, "" if stored == recomputed else f"recomputed {recomputed!r}"

        return {
            "source-tree-hash": check(snapshot.source_tree_hash, tree.source_tree_hash),
            "git-tree": check(snapshot.git_tree, repo.tree_of(commit)),
            "file-index": check(stored_index, tree.index),
            "environment": check(snapshot.environment, env),
            "summary-fields": check(
                (snapshot.language, snapshot.framework, snapshot.python_version, snapshot.dependency_lock_hash),
                (env.language, env.framework, env.python_version, env.dependency_lock_hash),
            ),
        }
