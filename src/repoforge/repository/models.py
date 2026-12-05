"""Public contracts for repository snapshots (Pydantic v2).

These models are persisted as JSON and consumed by later milestones
(verification, packaging). Treat field names and enum values as a versioned
contract: change them only with a schema-version bump and an ADR.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from repoforge.core.enums import (
    DependencyReproducibility,
    DigestKind,
    ImageResolution,
    LfsPolicy,
    SubmodulePolicy,
)
from repoforge.core.hashing import sha256_json


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


# --- Hash policy -------------------------------------------------------------

class ExclusionRule(_Frozen):
    id: str
    kind: Literal["dir_name", "file_suffix", "virtualenv_dir"]
    value: str
    description: str


class HashPolicy(_Frozen):
    version: str = Field(min_length=1)
    rules: tuple[ExclusionRule, ...]

    def policy_hash(self) -> str:
        return sha256_json(self.model_dump(mode="json"))


class HashPolicyRef(_Frozen):
    version: str
    sha256: str


# --- Tree contents -----------------------------------------------------------

class TreeEntry(_Frozen):
    path: str
    mode: str
    size: int
    sha256: str


class ExcludedEntry(_Frozen):
    path: str
    mode: str
    size: int
    rule_id: str


class SymlinkRecord(_Frozen):
    path: str
    target: str
    resolved: str  # repo-relative final target after following internal links; "" = repo root


class FileIndex(_Frozen):
    """Everything needed to rebuild the manifest independently."""

    included: tuple[TreeEntry, ...]
    excluded: tuple[ExcludedEntry, ...]
    symlinks: tuple[SymlinkRecord, ...]
    warnings: tuple[str, ...] = ()


# --- Environment -------------------------------------------------------------

class DependencyManifest(_Frozen):
    path: str
    kind: str
    sha256: str
    size: int


class DeclaredValue(_Frozen):
    source: str
    value: str


class DockerImageInfo(_Frozen):
    resolution: ImageResolution
    reference: str | None = None
    digest: str | None = None
    digest_kind: DigestKind | None = None
    image_id: str | None = None


class EnvironmentInfo(_Frozen):
    language: str
    language_evidence: dict[str, int]
    framework: str | None
    framework_evidence: tuple[str, ...]
    python_version: str | None
    python_version_sources: tuple[DeclaredValue, ...]
    dependency_manifests: tuple[DependencyManifest, ...]
    dependency_reproducibility: DependencyReproducibility
    dependency_reproducibility_reason: str
    dependency_lock_hash: str | None
    dependency_manifest_hash: str | None
    docker_image: DockerImageInfo


# --- Snapshot ----------------------------------------------------------------

class ArtifactRef(_Frozen):
    name: str
    sha256: str
    size: int


class RepositorySnapshot(_Frozen):
    schema_version: str
    snapshot_id: str
    repository_id: str
    repository_id_basis: str
    repository_url: str | None
    git_commit: str
    git_tree: str
    git_branch: str | None
    is_shallow: bool
    source_tree_hash: str
    hash_algorithm: Literal["sha256"] = "sha256"
    hash_policy: HashPolicyRef
    included_file_count: int
    excluded_file_count: int
    symlink_count: int
    total_included_bytes: int
    language: str
    framework: str | None
    python_version: str | None
    environment_image: str | None
    environment_digest: str | None
    dependency_lock_hash: str | None
    build_command: str | None
    test_command: str | None
    submodule_policy: SubmodulePolicy = SubmodulePolicy.REJECT
    lfs_policy: LfsPolicy = LfsPolicy.REJECT
    environment: EnvironmentInfo
    artifacts: tuple[ArtifactRef, ...]
    analyzer_version: str
    created_at: datetime
