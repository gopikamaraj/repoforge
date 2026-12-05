"""Shared enumerations. Values are part of the persisted contract: do not rename."""

from enum import StrEnum


class SubmodulePolicy(StrEnum):
    REJECT = "REJECT"


class LfsPolicy(StrEnum):
    REJECT = "REJECT"


class DependencyReproducibility(StrEnum):
    LOCKED = "LOCKED"          # a lockfile is present
    PINNED = "PINNED"          # requirements files pin every dependency with ==
    UNLOCKED = "UNLOCKED"      # dependencies declared but not locked or fully pinned
    CUSTOM = "CUSTOM"          # no Python dependency declarations, but a Dockerfile defines the environment
    NOT_DETECTED = "NOT_DETECTED"  # nothing recognised (extension to the architecture's four classes; see ADR-009)


class EntryMode(StrEnum):
    """Git tree entry modes that RepoForge accepts."""

    FILE = "100644"
    EXECUTABLE = "100755"
    SYMLINK = "120000"


class ImageResolution(StrEnum):
    NOT_REQUESTED = "NOT_REQUESTED"  # no --image given; environment digest is unknown
    RESOLVED = "RESOLVED"            # digest obtained from the local Docker daemon


class DigestKind(StrEnum):
    REGISTRY = "REGISTRY"      # name@sha256:... from RepoDigests; pullable and immutable
    LOCAL_ID = "LOCAL_ID"      # image config ID; immutable but only meaningful on hosts holding that image


class IntegrityStatus(StrEnum):
    OK = "OK"
    FAILED = "FAILED"


# --- Verification (M1) -------------------------------------------------------

class Verdict(StrEnum):
    """The five public verdicts (Master section 7). INVALID_* are internal error classes, not verdicts (ADR-014)."""

    PASS = "PASS"
    FAIL = "FAIL"
    BLOCKED = "BLOCKED"
    UNVERIFIED = "UNVERIFIED"
    FLAKY = "FLAKY"


class GateStatus(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    BLOCKED = "BLOCKED"
    SKIPPED = "SKIPPED"
    UNVERIFIED = "UNVERIFIED"
    FLAKY = "FLAKY"  # per-gate flakiness; not a Master gate status, see ADR-014


class GateId(StrEnum):
    G0 = "G0"  # snapshot integrity
    G1 = "G1"  # build
    G2 = "G2"  # feature acceptance
    G3 = "G3"  # regression
    G4 = "G4"  # invariants (not implemented in M1)
    G5 = "G5"  # test quality (not implemented in M1)
    G6 = "G6"  # integrity (protected paths)


class TestOutcome(StrEnum):
    __test__ = False  # not a pytest class

    PASSED = "PASSED"
    FAILED = "FAILED"
    ERROR = "ERROR"
    SKIPPED = "SKIPPED"  # includes xfail; never counted as a pass


class FailureClass(StrEnum):
    ASSERTION = "ASSERTION"        # the test ran and an assertion failed: a behavioural failure
    MISSING_API = "MISSING_API"    # ImportError / AttributeError / NameError: the feature does not exist yet
    INVALID_TEST = "INVALID_TEST"  # the test itself is broken (syntax error, fixture error)
    OTHER = "OTHER"                # any other exception


class ResultErrorKind(StrEnum):
    """Why a run produced no trustworthy result. Internal; mapped to a verdict by the verdict engine."""

    INFRASTRUCTURE = "INFRASTRUCTURE"      # Docker or the runner is unusable -> BLOCKED
    INVALID_RESULT = "INVALID_RESULT"      # missing or malformed JUnit -> UNVERIFIED
    INVALID_CHANGE = "INVALID_CHANGE"      # the patch does not apply cleanly -> FAIL
    INTEGRITY = "INTEGRITY"                # protected paths or snapshot tampered -> BLOCKED
    RESOURCE_TIMEOUT = "RESOURCE_TIMEOUT"  # candidate exceeded the time limit -> FAIL
    RESOURCE_OOM = "RESOURCE_OOM"          # candidate exceeded the memory limit -> FAIL


class RegressionClass(StrEnum):
    KNOWN_FAILURE = "KNOWN_FAILURE"                # failed on baseline too
    NEW_FAILURE = "NEW_FAILURE"                    # passed on baseline, fails now: a regression
    UNCLASSIFIED_FAILURE = "UNCLASSIFIED_FAILURE"  # not present on baseline


class ReplayOutcome(StrEnum):
    REPRODUCED = "REPRODUCED"
    MISMATCH = "MISMATCH"
    NON_COMPARABLE = "NON_COMPARABLE"
