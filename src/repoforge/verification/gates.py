"""Gate evaluation: pure functions from execution results to gate results.

Attempt statuses are aggregated with the precedence BLOCKED > UNVERIFIED > FLAKY > (FAIL | PASS):
infrastructure and untrustworthy results can never be hidden by a pass elsewhere, and attempts whose
outcomes differ are FLAKY rather than whichever happened to run first.
"""

from __future__ import annotations

from collections.abc import Sequence

from repoforge.core.enums import (
    FailureClass,
    GateId,
    GateStatus,
    RegressionClass,
    ResultErrorKind,
    TestOutcome,
)
from repoforge.verification.models import ExecutionResult, GateResult, TestResultRecord

_NOT_PASSED = (TestOutcome.FAILED, TestOutcome.ERROR)


def _signature(e: ExecutionResult, status: GateStatus) -> tuple[object, ...]:
    return (
        status.value,
        e.error_kind.value if e.error_kind else None,
        tuple(sorted((t.identity, t.outcome.value) for t in e.tests)),
        len(e.collection_errors),
    )


def _error_status(e: ExecutionResult) -> tuple[GateStatus, str] | None:
    """Status implied by how the run ended, before looking at test results."""
    if e.error_kind is ResultErrorKind.INFRASTRUCTURE:
        return GateStatus.BLOCKED, f"infrastructure: {e.error_detail}"
    if e.error_kind is ResultErrorKind.INVALID_RESULT:
        return GateStatus.UNVERIFIED, f"no trustworthy test result: {e.error_detail}"
    if e.error_kind is ResultErrorKind.RESOURCE_TIMEOUT:
        return GateStatus.FAIL, "the run exceeded the time limit"
    if e.error_kind is ResultErrorKind.RESOURCE_OOM:
        return GateStatus.FAIL, "the run exceeded the memory limit"
    if e.ambiguous_identities:
        return GateStatus.UNVERIFIED, f"ambiguous test identities, needs review: {list(e.ambiguous_identities)[:5]}"
    return None


def aggregate(
    executions: Sequence[ExecutionResult], per_attempt: Sequence[tuple[GateStatus, str]]
) -> tuple[GateStatus, str]:
    statuses = [s for s, _ in per_attempt]
    for wanted in (GateStatus.BLOCKED, GateStatus.UNVERIFIED):
        for status, reason in per_attempt:
            if status is wanted:
                return status, reason
    sigs = {_signature(e, s) for e, s in zip(executions, statuses, strict=True)}
    if len(sigs) > 1:
        return GateStatus.FLAKY, f"{len(executions)} identical runs produced different outcomes"
    return per_attempt[0]


def _classes(e: ExecutionResult) -> tuple[FailureClass, ...]:
    found = {t.failure_class for t in (*e.tests, *e.collection_errors) if t.failure_class and t.outcome in _NOT_PASSED}
    return tuple(sorted(found, key=lambda c: c.value))


def feature_gate(executions: Sequence[ExecutionResult], mandatory: bool) -> GateResult:
    per: list[tuple[GateStatus, str]] = []
    for e in executions:
        err = _error_status(e)
        if err:
            per.append(err)
            continue
        problems = [t for t in e.tests if t.outcome is not TestOutcome.PASSED]
        if not e.tests and not e.collection_errors:
            per.append((GateStatus.UNVERIFIED, "no feature tests were executed"))
        elif e.collection_errors or problems:
            skipped = [t for t in problems if t.outcome is TestOutcome.SKIPPED]
            failed = [t for t in problems if t.outcome in _NOT_PASSED]
            if not failed and not e.collection_errors:
                per.append((GateStatus.UNVERIFIED, f"{len(skipped)} feature test(s) skipped; skipped is not passed"))
            else:
                n = len(failed) + len(e.collection_errors)
                per.append((GateStatus.FAIL, f"{n} feature test(s) failed or could not be collected"))
        else:
            per.append((GateStatus.PASS, f"{len(e.tests)} feature test(s) passed"))
    status, reason = aggregate(executions, per)
    first = executions[0]
    return GateResult(
        gate=GateId.G2, name="Feature acceptance", status=status, mandatory=mandatory, reason=reason,
        error_kind=_first_error(executions), executions=tuple(executions), failure_classes=_classes(first),
    )


def baseline_gate(executions: Sequence[ExecutionResult]) -> GateResult:
    """Baseline health: PASS if every test passed; FAIL if some failed (they become KNOWN_FAILUREs)."""
    per: list[tuple[GateStatus, str]] = []
    for e in executions:
        err = _error_status(e)
        if err:
            per.append(err)
            continue
        bad = [t for t in e.tests if t.outcome in _NOT_PASSED]
        skipped = sum(1 for t in e.tests if t.outcome is TestOutcome.SKIPPED)
        if bad or e.collection_errors:
            per.append((GateStatus.FAIL, f"{len(bad) + len(e.collection_errors)} existing failing test(s) recorded as known failures"))
        else:
            per.append((GateStatus.PASS, f"{len(e.tests)} tests, all passed ({skipped} skipped)"))
    status, reason = aggregate(executions, per)
    return GateResult(
        gate=GateId.G3, name="Regression (baseline)", status=status, mandatory=True, reason=reason,
        error_kind=_first_error(executions), executions=tuple(executions),
    )


def baseline_usable(gate: GateResult) -> bool:
    return gate.status in (GateStatus.PASS, GateStatus.FAIL) and all(e.error_kind is None for e in gate.executions)


def classify_regressions(current: ExecutionResult, baseline: ExecutionResult) -> list[TestResultRecord]:
    """Compare a post-change run with the baseline. Skipped never counts as a pass; deleted tests are regressions."""
    base = {t.identity: t for t in baseline.tests}
    now = {t.identity: t for t in current.tests}
    found: list[TestResultRecord] = []
    for identity, t in sorted(now.items()):
        if t.outcome in _NOT_PASSED:
            before = base.get(identity)
            if before is None:
                cls = RegressionClass.UNCLASSIFIED_FAILURE
            elif before.outcome in _NOT_PASSED:
                cls = RegressionClass.KNOWN_FAILURE
            else:
                cls = RegressionClass.NEW_FAILURE
            found.append(t.model_copy(update={"regression_class": cls}))
        elif t.outcome is TestOutcome.SKIPPED and base.get(identity) and base[identity].outcome is TestOutcome.PASSED:
            found.append(t.model_copy(update={"regression_class": RegressionClass.NEW_FAILURE, "message": "passed on baseline, now skipped"}))
    for identity, before in sorted(base.items()):
        if identity not in now and before.outcome is TestOutcome.PASSED:
            found.append(TestResultRecord(
                identity=identity, outcome=TestOutcome.ERROR, regression_class=RegressionClass.NEW_FAILURE,
                message="passed on baseline, absent now",
            ))
    base_collection = {t.message for t in baseline.collection_errors}
    for t in current.collection_errors:
        cls = RegressionClass.KNOWN_FAILURE if t.message in base_collection else RegressionClass.NEW_FAILURE
        found.append(t.model_copy(update={"regression_class": cls}))
    return found


def regression_gate(executions: Sequence[ExecutionResult], baseline_first: ExecutionResult | None) -> GateResult:
    per: list[tuple[GateStatus, str]] = []
    regressions: list[TestResultRecord] = []
    for i, e in enumerate(executions):
        err = _error_status(e)
        if err:
            per.append(err)
            continue
        if baseline_first is None:
            per.append((GateStatus.UNVERIFIED, "no usable baseline, so failures cannot be classified"))
            continue
        found = classify_regressions(e, baseline_first)
        if i == 0:
            regressions = found
        new = [r for r in found if r.regression_class is RegressionClass.NEW_FAILURE]
        unclassified = [r for r in found if r.regression_class is RegressionClass.UNCLASSIFIED_FAILURE]
        known = [r for r in found if r.regression_class is RegressionClass.KNOWN_FAILURE]
        if new:
            per.append((GateStatus.FAIL, f"{len(new)} new failure(s) versus baseline"))
        elif unclassified:
            per.append((GateStatus.UNVERIFIED, f"{len(unclassified)} failure(s) not present on baseline, needs review"))
        else:
            note = f", {len(known)} known baseline failure(s) ignored" if known else ""
            per.append((GateStatus.PASS, f"no regressions versus baseline{note}"))
    status, reason = aggregate(executions, per)
    return GateResult(
        gate=GateId.G3, name="Regression", status=status, mandatory=True, reason=reason,
        error_kind=_first_error(executions), executions=tuple(executions), regressions=tuple(regressions),
    )


def build_gate(execution: ExecutionResult | None) -> GateResult:
    if execution is None:
        return skipped(GateId.G1, "Build", "no build command configured", mandatory=False)
    err = _error_status(execution)
    if err:
        status, reason = err
    elif execution.exit_code == 0:
        status, reason = GateStatus.PASS, "build command exited 0"
    else:
        status, reason = GateStatus.FAIL, f"build command exited {execution.exit_code}"
    return GateResult(
        gate=GateId.G1, name="Build", status=status, mandatory=True, reason=reason,
        error_kind=execution.error_kind, executions=(execution,),
    )


def skipped(gate: GateId, name: str, reason: str, mandatory: bool = False) -> GateResult:
    return GateResult(gate=gate, name=name, status=GateStatus.SKIPPED, mandatory=mandatory, reason=reason)


def _first_error(executions: Sequence[ExecutionResult]) -> ResultErrorKind | None:
    return next((e.error_kind for e in executions if e.error_kind), None)
