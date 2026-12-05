"""Public contracts of the Verification Engine (Pydantic v2). Versioned: change only with a schema bump and an ADR."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from repoforge.core.enums import (
    FailureClass,
    GateId,
    GateStatus,
    RegressionClass,
    ResultErrorKind,
    TestOutcome,
    Verdict,
)
from repoforge.core.hashing import sha256_json

VERIFICATION_SCHEMA_VERSION = "repoforge.verification/1"

DEFAULT_PROTECTED_GLOBS: tuple[str, ...] = (
    "tests/*", "test/*", "*/tests/*", "*/test/*", "test_*.py", "*/test_*.py", "*_test.py", "*/*_test.py",
    "conftest.py", "*/conftest.py", "pytest.ini", "tox.ini", "setup.cfg", ".coveragerc",
)


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class VerificationProfile(_Frozen):
    """Everything about *how* verification runs. Part of the replay contract."""

    image: str
    image_id: str | None = None  # resolved from the local Docker daemon at run time
    timeout_seconds: int = Field(default=120, ge=1, le=3600)
    memory_mb: int = Field(default=512, ge=64)
    cpus: float = Field(default=1.0, gt=0)
    pids: int = Field(default=128, ge=16)
    repeats: int = Field(default=2, ge=1, le=10, description="Runs per gate; differing outcomes give FLAKY")
    seed: int = 0
    build_command: tuple[str, ...] | None = None
    protected_globs: tuple[str, ...] = DEFAULT_PROTECTED_GLOBS

    def profile_hash(self) -> str:
        return sha256_json(self.model_dump(mode="json"))


class CodeChange(_Frozen):
    patch: str
    sha256: str
    files: tuple[str, ...]


class VerificationRequest(_Frozen):
    snapshot_id: str
    repo_path: str
    profile: VerificationProfile
    bundle_path: str | None = None  # directory of protected feature tests; None = baseline-style run
    patch_path: str | None = None
    label: str = ""


class TestResultRecord(_Frozen):
    __test__ = False

    identity: str
    outcome: TestOutcome
    failure_class: FailureClass | None = None
    message: str = ""
    regression_class: RegressionClass | None = None


class ExecutionResult(_Frozen):
    gate: GateId
    attempt: int
    command: tuple[str, ...]
    exit_code: int | None
    duration_seconds: float
    timed_out: bool
    oom_killed: bool
    error_kind: ResultErrorKind | None = None
    error_detail: str = ""
    tests: tuple[TestResultRecord, ...] = ()
    collection_errors: tuple[TestResultRecord, ...] = ()
    ambiguous_identities: tuple[str, ...] = ()


class GateResult(_Frozen):
    gate: GateId
    name: str
    status: GateStatus
    mandatory: bool
    reason: str
    error_kind: ResultErrorKind | None = None
    executions: tuple[ExecutionResult, ...] = ()
    failure_classes: tuple[FailureClass, ...] = ()
    regressions: tuple[TestResultRecord, ...] = ()


class EvidenceArtifact(_Frozen):
    path: str
    sha256: str
    size: int


class VerificationResult(_Frozen):
    schema_version: Literal["repoforge.verification/1"] = VERIFICATION_SCHEMA_VERSION
    run_id: str
    kind: Literal["baseline", "change"]
    snapshot_id: str
    git_commit: str
    source_tree_hash: str
    image: str
    image_id: str | None
    profile_hash: str
    patch_sha256: str | None
    bundle_sha256: str | None
    verdict: Verdict
    verdict_reason: str
    gates: tuple[GateResult, ...]
    baseline_run_id: str | None = None
    created_at: datetime
    artifacts: tuple[EvidenceArtifact, ...] = ()

    def gate(self, gate: GateId) -> GateResult:
        return next(g for g in self.gates if g.gate == gate)

    def behavioural_summary(self) -> dict[str, object]:
        """What replay compares: gate statuses, verdict, and per-test outcomes. Never logs or timings."""
        return {
            "verdict": self.verdict.value,
            "gates": {g.gate.value: g.status.value for g in self.gates},
            "tests": {
                g.gate.value: sorted(
                    (t.identity, t.outcome.value) for e in g.executions[:1] for t in e.tests
                )
                for g in self.gates
            },
        }


class TaskValidationResult(_Frozen):
    accepted: bool
    reasons: tuple[str, ...]
    start_run_id: str
    reference_run_id: str
    incorrect_run_ids: tuple[str, ...]
    verdicts: dict[str, str]
    start_failure_classes: tuple[FailureClass, ...]
    reference_replay: str = "NOT_RUN"


class ReplayResult(_Frozen):
    original_run_id: str
    replay_run_id: str | None
    outcome: Literal["REPRODUCED", "MISMATCH", "NON_COMPARABLE"]
    reasons: tuple[str, ...]
    original: dict[str, object]
    replayed: dict[str, object] | None
