"""Append-only, content-hashed evidence store.

Each verification run is written once into ``evidence/<run_id>/`` via a temporary directory and an atomic
rename, then made read-only. ``evidence-manifest.json`` lists every file with its SHA-256; its own digest is
stored beside it. This is tamper-*evident*: anyone who can rewrite a file, the manifest and its digest can
forge a run. The manifest digest should be copied somewhere the writer cannot reach (see KNOWN_LIMITATIONS.md).
"""

from __future__ import annotations

import json
import re
import shutil
import stat
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path

from repoforge.core.exceptions import EvidenceIntegrityError, RunNotFoundError
from repoforge.core.fs import publish_dir
from repoforge.core.hashing import canonical_json, sha256_bytes, sha256_file, sha256_json
from repoforge.verification.models import EvidenceArtifact, VerificationResult

RUN_ID_RE = re.compile(r"^run_[0-9]{8}T[0-9]{6}_[0-9a-f]{8}$")
MANIFEST = "evidence-manifest.json"
MANIFEST_DIGEST = "evidence-manifest.json.sha256"
RESULT = "result.json"


def new_run_id() -> str:
    return f"run_{datetime.now(UTC):%Y%m%dT%H%M%S}_{uuid.uuid4().hex[:8]}"


def tree_digest(directory: Path) -> str:
    """Order-independent digest of a directory's files (relative path + content hash)."""
    entries = []
    for path in sorted(p for p in directory.rglob("*") if p.is_file() and not p.is_symlink()):
        entries.append([path.relative_to(directory).as_posix(), sha256_file(path)])
    return sha256_json(entries)


class EvidenceStore:
    def __init__(self, data_dir: Path) -> None:
        self.root = data_dir / "evidence"
        self.baselines = data_dir / "evidence-index" / "baselines"

    def run_dir(self, run_id: str) -> Path:
        if not RUN_ID_RE.match(run_id):
            raise RunNotFoundError("Malformed run id", run_id=run_id)
        return self.root / run_id

    def staging(self) -> Path:
        self.root.mkdir(parents=True, exist_ok=True)
        return Path(tempfile.mkdtemp(prefix=".staging-", dir=self.root))

    def commit(self, staging: Path, run_id: str, result: VerificationResult) -> VerificationResult:
        """Add result.json and the manifest to a staged run, then publish it atomically and read-only."""
        artifacts = tuple(
            EvidenceArtifact(path=p.relative_to(staging).as_posix(), sha256=sha256_file(p), size=p.stat().st_size)
            for p in sorted(staging.rglob("*")) if p.is_file()
        )
        final = result.model_copy(update={"artifacts": artifacts})
        (staging / RESULT).write_text(json.dumps(final.model_dump(mode="json"), indent=2, sort_keys=True) + "\n", encoding="utf-8")
        files = {
            p.relative_to(staging).as_posix(): sha256_file(p) for p in sorted(staging.rglob("*")) if p.is_file()
        }
        manifest = canonical_json({"run_id": run_id, "files": files})
        (staging / MANIFEST).write_bytes(manifest)
        (staging / MANIFEST_DIGEST).write_text(f"{sha256_bytes(manifest)}  {MANIFEST}\n", encoding="utf-8")
        target = self.run_dir(run_id)
        publish_dir(staging, target)  # fails if the run already exists: runs are never overwritten
        for path in target.rglob("*"):
            path.chmod(stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH | (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH if path.is_dir() else 0))
        target.chmod(stat.S_IRUSR | stat.S_IXUSR | stat.S_IRGRP | stat.S_IXGRP | stat.S_IROTH | stat.S_IXOTH)
        return final

    def load(self, run_id: str) -> VerificationResult:
        path = self.run_dir(run_id) / RESULT
        if not path.is_file():
            raise RunNotFoundError("Run not found", run_id=run_id)
        return VerificationResult.model_validate_json(path.read_bytes())

    def verify(self, run_id: str) -> list[tuple[str, bool, str]]:
        """Recompute every hash. Returns (check, ok, detail) tuples; any False means the evidence is not trustworthy."""
        directory = self.run_dir(run_id)
        if not directory.is_dir():
            raise RunNotFoundError("Run not found", run_id=run_id)
        checks: list[tuple[str, bool, str]] = []
        manifest_path = directory / MANIFEST
        digest_path = directory / MANIFEST_DIGEST
        if not manifest_path.is_file() or not digest_path.is_file():
            return [("manifest-present", False, "manifest or its digest file is missing")]
        manifest_bytes = manifest_path.read_bytes()
        recorded = digest_path.read_text(encoding="utf-8").split()[0]
        checks.append(("manifest-digest", sha256_bytes(manifest_bytes) == recorded, ""))
        manifest = json.loads(manifest_bytes)
        listed: dict[str, str] = manifest["files"]
        actual = {
            p.relative_to(directory).as_posix()
            for p in directory.rglob("*") if p.is_file() and p.name not in (MANIFEST, MANIFEST_DIGEST)
        }
        for name, digest in sorted(listed.items()):
            path = directory / name
            if not path.is_file():
                checks.append((f"file:{name}", False, "listed in the manifest but missing"))
            else:
                ok = sha256_file(path) == digest
                checks.append((f"file:{name}", ok, "" if ok else "content differs from the manifest"))
        extra = sorted(actual - set(listed))
        checks.append(("no-unlisted-files", not extra, ", ".join(extra)))
        return checks

    def baseline_index_path(self, key: str) -> Path:
        return self.baselines / f"{key}.json"

    def record_baseline(self, key: str, run_id: str) -> None:
        self.baselines.mkdir(parents=True, exist_ok=True)
        path = self.baseline_index_path(key)
        if not path.exists():  # append-only: the first baseline recorded for a key stays the baseline
            path.write_text(json.dumps({"run_id": run_id}), encoding="utf-8")

    def find_baseline(self, key: str) -> str | None:
        path = self.baseline_index_path(key)
        return json.loads(path.read_text(encoding="utf-8"))["run_id"] if path.is_file() else None

    def list_runs(self) -> list[str]:
        if not self.root.is_dir():
            return []
        return sorted(p.name for p in self.root.iterdir() if RUN_ID_RE.match(p.name))


def copy_bundle(source: Path, destination: Path) -> None:
    shutil.copytree(source, destination, symlinks=False, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
