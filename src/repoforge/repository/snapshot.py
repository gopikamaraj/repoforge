"""Append-only, content-addressed snapshot store on the local filesystem.

Layout::

    <data_dir>/snapshots/<snapshot_id>/
        snapshot.json        RepositorySnapshot (references the artifacts below by SHA-256)
        tree-manifest.tsv    canonical manifest; sha256(file) == source_tree_hash
        files.json           included / excluded / symlink records (canonical JSON)
        hash-policy.json     exact policy used (canonical JSON); sha256 == hash_policy.sha256

Snapshots are written to a temporary directory and atomically renamed, then made
read-only. An existing snapshot directory is never modified.
"""

from __future__ import annotations

import json
import logging
import re
import shutil
import stat
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import ValidationError

from repoforge.core.enums import IntegrityStatus
from repoforge.core.exceptions import (
    SnapshotConflictError,
    SnapshotIntegrityError,
    SnapshotNotFoundError,
)
from repoforge.core.fs import publish_dir
from repoforge.core.hashing import canonical_json, sha256_bytes, sha256_json
from repoforge.repository.models import ArtifactRef, FileIndex, HashPolicy, RepositorySnapshot
from repoforge.repository.tree_hash import build_manifest

log = logging.getLogger("repoforge.repository.snapshot")

SNAPSHOT_ID_RE = re.compile(r"^snap_[0-9a-f]{20}$")
MANIFEST_NAME = "tree-manifest.tsv"
FILES_NAME = "files.json"
POLICY_NAME = "hash-policy.json"
SNAPSHOT_NAME = "snapshot.json"
RECORD_DIGEST_NAME = "snapshot.json.sha256"  # `sha256sum -c` compatible


def snapshot_identity(snapshot: RepositorySnapshot) -> dict[str, object]:
    """Fields that define a snapshot's identity.

    Excluded on purpose: ``created_at`` (time), and ``repository_id`` / ``repository_url`` /
    ``is_shallow`` (they describe *how* the commit was obtained, not *what* it contains;
    the full commit SHA already pins content and history). See ADR-006.
    """
    return {
        "schema_version": snapshot.schema_version,
        "git_commit": snapshot.git_commit,
        "source_tree_hash": snapshot.source_tree_hash,
        "hash_policy_sha256": snapshot.hash_policy.sha256,
        "dependency_manifest_hash": snapshot.environment.dependency_manifest_hash,
        "environment_digest": snapshot.environment_digest,
        "build_command": snapshot.build_command,
        "test_command": snapshot.test_command,
    }


def compute_snapshot_id(identity: dict[str, object]) -> str:
    return "snap_" + sha256_json(identity)[:20]


@dataclass
class IntegrityReport:
    snapshot_id: str
    status: IntegrityStatus
    checks: list[tuple[str, bool, str]] = field(default_factory=list)

    def add(self, name: str, ok: bool, detail: str = "") -> None:
        self.checks.append((name, ok, detail))
        if not ok:
            self.status = IntegrityStatus.FAILED

    def as_dict(self) -> dict[str, object]:
        return {
            "snapshot_id": self.snapshot_id,
            "status": self.status.value,
            "checks": [{"check": n, "ok": ok, "detail": d} for n, ok, d in self.checks],
        }


class SnapshotStore:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.root = data_dir / "snapshots"

    def _dir(self, snapshot_id: str) -> Path:
        if not SNAPSHOT_ID_RE.match(snapshot_id):
            raise SnapshotNotFoundError("Malformed snapshot id", snapshot_id=snapshot_id)
        return self.root / snapshot_id

    def exists(self, snapshot_id: str) -> bool:
        return (self._dir(snapshot_id) / SNAPSHOT_NAME).is_file()

    @staticmethod
    def artifact_payloads(manifest: bytes, index: FileIndex, policy: HashPolicy) -> dict[str, bytes]:
        return {
            MANIFEST_NAME: manifest,
            FILES_NAME: canonical_json(index.model_dump(mode="json")),
            POLICY_NAME: canonical_json(policy.model_dump(mode="json")),
        }

    @staticmethod
    def artifact_refs(payloads: dict[str, bytes]) -> tuple[ArtifactRef, ...]:
        return tuple(
            ArtifactRef(name=name, sha256=sha256_bytes(data), size=len(data))
            for name, data in sorted(payloads.items())
        )

    def save(self, snapshot: RepositorySnapshot, payloads: dict[str, bytes]) -> tuple[RepositorySnapshot, bool]:
        """Persist a snapshot. Returns (stored snapshot, reused_existing)."""
        target = self._dir(snapshot.snapshot_id)
        if target.exists():
            existing = self.load(snapshot.snapshot_id)
            if snapshot_identity(existing) != snapshot_identity(snapshot):
                raise SnapshotConflictError(
                    "Snapshot id collision with different identity", snapshot_id=snapshot.snapshot_id
                )
            log.info("snapshot reused", extra={"fields": {"snapshot_id": snapshot.snapshot_id}})
            return existing, True

        self.root.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix=f".tmp-{snapshot.snapshot_id}-", dir=self.root))
        try:
            for name, data in payloads.items():
                (tmp / name).write_bytes(data)
            body = (json.dumps(snapshot.model_dump(mode="json"), indent=2, sort_keys=True) + "\n").encode("utf-8")
            (tmp / SNAPSHOT_NAME).write_bytes(body)
            (tmp / RECORD_DIGEST_NAME).write_text(f"{sha256_bytes(body)}  {SNAPSHOT_NAME}\n", encoding="utf-8")
            for child in tmp.iterdir():
                child.chmod(stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
            publish_dir(tmp, target)  # atomic on the same filesystem; fails if target appeared meanwhile
        except Exception:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
        target.chmod(stat.S_IRUSR | stat.S_IXUSR | stat.S_IRGRP | stat.S_IXGRP | stat.S_IROTH | stat.S_IXOTH)
        log.info("snapshot stored", extra={"fields": {"snapshot_id": snapshot.snapshot_id, "path": str(target)}})
        return snapshot, False

    def load(self, snapshot_id: str) -> RepositorySnapshot:
        path = self._dir(snapshot_id) / SNAPSHOT_NAME
        if not path.is_file():
            raise SnapshotNotFoundError("Snapshot not found", snapshot_id=snapshot_id, data_dir=str(self.data_dir))
        try:
            return RepositorySnapshot.model_validate_json(path.read_bytes())
        except ValidationError as exc:
            raise SnapshotIntegrityError("snapshot.json does not match the schema", reason=str(exc)) from exc

    def read_artifact(self, snapshot_id: str, name: str) -> bytes:
        return (self._dir(snapshot_id) / name).read_bytes()

    def load_index(self, snapshot_id: str) -> FileIndex:
        return FileIndex.model_validate_json(self.read_artifact(snapshot_id, FILES_NAME))

    def load_policy(self, snapshot_id: str) -> HashPolicy:
        return HashPolicy.model_validate_json(self.read_artifact(snapshot_id, POLICY_NAME))

    def verify(self, snapshot_id: str) -> IntegrityReport:
        snapshot = self.load(snapshot_id)
        report = IntegrityReport(snapshot_id=snapshot_id, status=IntegrityStatus.OK)
        directory = self._dir(snapshot_id)

        expected = {a.name for a in snapshot.artifacts} | {SNAPSHOT_NAME, RECORD_DIGEST_NAME}
        present = {p.name for p in directory.iterdir()}
        report.add("no-unexpected-files", present == expected,
                   "" if present == expected else f"present={sorted(present)} expected={sorted(expected)}")

        # Detects corruption or partial edits of any field. A deliberate editor can rewrite both
        # files; protection against that needs an external evidence ledger (M1+, see KNOWN_LIMITATIONS).
        digest_path = directory / RECORD_DIGEST_NAME
        if digest_path.is_file():
            recorded = digest_path.read_text(encoding="utf-8").split()[0]
            actual = sha256_bytes((directory / SNAPSHOT_NAME).read_bytes())
            report.add("record-digest", recorded == actual, "" if recorded == actual else "snapshot.json changed")
        else:
            report.add("record-digest", False, "missing")

        for ref in snapshot.artifacts:
            path = directory / ref.name
            if not path.is_file():
                report.add(f"artifact:{ref.name}", False, "missing")
                continue
            data = path.read_bytes()
            ok = sha256_bytes(data) == ref.sha256 and len(data) == ref.size
            report.add(f"artifact:{ref.name}", ok, "" if ok else "sha256 or size mismatch")

        recomputed_id = compute_snapshot_id(snapshot_identity(snapshot))
        report.add("snapshot-id", recomputed_id == snapshot.snapshot_id,
                   "" if recomputed_id == snapshot.snapshot_id else f"recomputed {recomputed_id}")
        report.add("directory-name", directory.name == snapshot.snapshot_id)

        try:
            manifest = self.read_artifact(snapshot_id, MANIFEST_NAME)
            report.add("manifest-hash", sha256_bytes(manifest) == snapshot.source_tree_hash)
            policy = self.load_policy(snapshot_id)
            report.add("policy-hash", policy.policy_hash() == snapshot.hash_policy.sha256
                       and policy.version == snapshot.hash_policy.version)
            index = self.load_index(snapshot_id)
            rebuilt = build_manifest(policy, list(index.included))
            report.add("manifest-rebuild", rebuilt == manifest,
                       "" if rebuilt == manifest else "files.json does not reproduce tree-manifest.tsv")
            counts_ok = (
                len(index.included) == snapshot.included_file_count
                and len(index.excluded) == snapshot.excluded_file_count
                and len(index.symlinks) == snapshot.symlink_count
                and sum(e.size for e in index.included) == snapshot.total_included_bytes
            )
            report.add("counts", counts_ok)
        except (OSError, ValidationError, ValueError) as exc:
            report.add("artifact-parse", False, str(exc))
        return report
