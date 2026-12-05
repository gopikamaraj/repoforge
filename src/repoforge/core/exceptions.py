"""RepoForge exception hierarchy.

Every error carries a stable machine-readable ``code`` and a process exit code,
so the CLI can fail with a predictable status and scripts can branch on it.
"""

from __future__ import annotations

from typing import Any

EXIT_GENERAL = 1
EXIT_POLICY_REJECTION = 3
EXIT_INTEGRITY = 4
EXIT_NOT_FOUND = 5
EXIT_ENVIRONMENT = 6


class RepoForgeError(Exception):
    code = "REPOFORGE_ERROR"
    exit_code = EXIT_GENERAL

    def __init__(self, message: str, **details: Any) -> None:
        super().__init__(message)
        self.message = message
        self.details = details

    def to_dict(self) -> dict[str, Any]:
        return {"error": self.code, "message": self.message, "details": self.details}


# --- Git / repository input -------------------------------------------------

class GitCommandError(RepoForgeError):
    code = "GIT_COMMAND_FAILED"


class NotAGitRepositoryError(RepoForgeError):
    code = "NOT_A_GIT_REPOSITORY"


class EmptyRepositoryError(RepoForgeError):
    code = "EMPTY_REPOSITORY"


class CommitNotFoundError(RepoForgeError):
    code = "COMMIT_NOT_FOUND"
    exit_code = EXIT_NOT_FOUND


# --- Snapshot policy rejections ---------------------------------------------

class PolicyRejectionError(RepoForgeError):
    code = "POLICY_REJECTION"
    exit_code = EXIT_POLICY_REJECTION


class DirtyWorkingTreeError(PolicyRejectionError):
    code = "DIRTY_WORKING_TREE"


class SubmodulesNotSupportedError(PolicyRejectionError):
    code = "SUBMODULES_NOT_SUPPORTED"


class LfsNotSupportedError(PolicyRejectionError):
    code = "LFS_NOT_SUPPORTED"


class UnsafeSymlinkError(PolicyRejectionError):
    code = "UNSAFE_SYMLINK"


class UnsupportedPathError(PolicyRejectionError):
    code = "UNSUPPORTED_PATH"


class UnsupportedEntryError(PolicyRejectionError):
    code = "UNSUPPORTED_TREE_ENTRY"


class DataDirInsideRepositoryError(PolicyRejectionError):
    code = "DATA_DIR_INSIDE_REPOSITORY"


# --- Store / integrity -------------------------------------------------------

class SnapshotNotFoundError(RepoForgeError):
    code = "SNAPSHOT_NOT_FOUND"
    exit_code = EXIT_NOT_FOUND


class SnapshotIntegrityError(RepoForgeError):
    code = "SNAPSHOT_INTEGRITY_FAILED"
    exit_code = EXIT_INTEGRITY


class SnapshotConflictError(RepoForgeError):
    code = "SNAPSHOT_CONFLICT"
    exit_code = EXIT_INTEGRITY


class InvalidHashPolicyError(RepoForgeError):
    code = "INVALID_HASH_POLICY"


# --- Environment -------------------------------------------------------------

class DockerUnavailableError(RepoForgeError):
    code = "DOCKER_UNAVAILABLE"
    exit_code = EXIT_ENVIRONMENT


class ImageNotFoundError(RepoForgeError):
    code = "IMAGE_NOT_FOUND"
    exit_code = EXIT_ENVIRONMENT


# --- Verification (M1) -------------------------------------------------------

class VerificationError(RepoForgeError):
    code = "VERIFICATION_ERROR"


class SandboxUnavailableError(VerificationError):
    """Docker (or the image) cannot be used. The engine maps this to a BLOCKED verdict, never to PASS or FAIL."""

    code = "SANDBOX_UNAVAILABLE"
    exit_code = EXIT_ENVIRONMENT


class RunNotFoundError(VerificationError):
    code = "RUN_NOT_FOUND"
    exit_code = EXIT_NOT_FOUND


class EvidenceIntegrityError(VerificationError):
    code = "EVIDENCE_INTEGRITY_FAILED"
    exit_code = EXIT_INTEGRITY


class InvalidVerificationRequestError(VerificationError):
    code = "INVALID_VERIFICATION_REQUEST"


# --- Factory: contracts, adapters, package build and validation (Step 2) ------

class ContractError(RepoForgeError):
    code = "CONTRACT_INVALID"
    exit_code = EXIT_POLICY_REJECTION


class PackageBuildError(RepoForgeError):
    code = "PACKAGE_BUILD_FAILED"


class BaselineFailuresError(PackageBuildError):
    """The repository's own suite has failures at the pin. Never silently dropped."""

    code = "BASELINE_HAS_FAILURES"


class FactoryInfrastructureError(RepoForgeError):
    """Docker, an image build or Harbor could not run. Never a pass or a fail."""

    code = "FACTORY_INFRASTRUCTURE"
    exit_code = EXIT_ENVIRONMENT
