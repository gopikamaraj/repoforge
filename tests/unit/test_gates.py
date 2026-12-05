"""Gate logic: baseline comparison, skipped handling, flakiness, resource classification."""

from repoforge.core.enums import FailureClass, GateId, GateStatus, RegressionClass, ResultErrorKind, TestOutcome
from repoforge.verification import gates as G
from repoforge.verification.models import ExecutionResult, TestResultRecord

P, F, E, S = TestOutcome.PASSED, TestOutcome.FAILED, TestOutcome.ERROR, TestOutcome.SKIPPED


def ex(tests=(), gate=GateId.G3, attempt=1, error=None, collection=(), ambiguous=(), exit_code=0):
    return ExecutionResult(
        gate=gate, attempt=attempt, command=("pytest",), exit_code=exit_code, duration_seconds=0.1, timed_out=False,
        oom_killed=False, error_kind=error, error_detail="x" if error else "",
        tests=tuple(TestResultRecord(identity=i, outcome=o, failure_class=FailureClass.ASSERTION if o in (F, E) else None) for i, o in tests),
        collection_errors=tuple(collection), ambiguous_identities=tuple(ambiguous),
    )


def test_known_new_and_unclassified_failures():
    base = ex([("a", P), ("b", F), ("c", P)])
    now = ex([("a", F), ("b", F), ("c", P), ("d", F)])
    got = {r.identity: r.regression_class for r in G.classify_regressions(now, base)}
    assert got == {"a": RegressionClass.NEW_FAILURE, "b": RegressionClass.KNOWN_FAILURE, "d": RegressionClass.UNCLASSIFIED_FAILURE}


def test_a_test_that_passed_and_is_now_skipped_is_a_regression():
    got = G.classify_regressions(ex([("a", S)]), ex([("a", P)]))
    assert got[0].regression_class is RegressionClass.NEW_FAILURE


def test_a_deleted_passing_test_is_a_regression():
    got = G.classify_regressions(ex([("b", P)]), ex([("a", P), ("b", P)]))
    assert [(r.identity, r.regression_class) for r in got] == [("a", RegressionClass.NEW_FAILURE)]


def test_regression_gate_ignores_known_failures():
    base = ex([("a", P), ("b", F)])
    gate = G.regression_gate([ex([("a", P), ("b", F)]), ex([("a", P), ("b", F)], attempt=2)], base)
    assert gate.status is GateStatus.PASS and "known baseline failure" in gate.reason


def test_regression_gate_fails_on_new_failure():
    gate = G.regression_gate([ex([("a", F)]), ex([("a", F)], attempt=2)], ex([("a", P)]))
    assert gate.status is GateStatus.FAIL


def test_unclassified_failure_is_unverified_not_pass_or_fail():
    now = [("a", P), ("zz", F)]
    gate = G.regression_gate([ex(now), ex(now, attempt=2)], ex([("a", P)]))
    assert gate.status is GateStatus.UNVERIFIED


def test_no_baseline_is_unverified():
    assert G.regression_gate([ex([("a", P)])], None).status is GateStatus.UNVERIFIED


def test_new_collection_error_after_change_is_a_regression():
    err = TestResultRecord(identity="<collection>", outcome=E, failure_class=FailureClass.OTHER, message="SyntaxError in calculator.py")
    gate = G.regression_gate([ex([], collection=[err])], ex([("a", P)]))
    assert gate.status is GateStatus.FAIL


def test_feature_gate_all_pass():
    assert G.feature_gate([ex([("f", P)], gate=GateId.G2), ex([("f", P)], gate=GateId.G2, attempt=2)], True).status is GateStatus.PASS


def test_skipped_feature_test_is_not_a_pass():
    gate = G.feature_gate([ex([("f", S)], gate=GateId.G2)], True)
    assert gate.status is GateStatus.UNVERIFIED and "skipped" in gate.reason


def test_feature_failure_with_a_skip_is_still_fail():
    assert G.feature_gate([ex([("f", S), ("g", F)], gate=GateId.G2)], True).status is GateStatus.FAIL


def test_zero_feature_tests_is_unverified():
    assert G.feature_gate([ex([], gate=GateId.G2)], True) is not None
    # an execution with neither tests nor collection errors cannot come from parse_junit, but must still not pass
    assert G.feature_gate([ex([], gate=GateId.G2)], True).status is GateStatus.UNVERIFIED


def test_differing_attempts_are_flaky():
    gate = G.feature_gate([ex([("f", P)], gate=GateId.G2), ex([("f", F)], gate=GateId.G2, attempt=2)], True)
    assert gate.status is GateStatus.FLAKY


def test_timeout_then_pass_is_flaky_but_repeated_timeout_is_fail():
    t = ex([], gate=GateId.G2, error=ResultErrorKind.RESOURCE_TIMEOUT)
    ok = ex([("f", P)], gate=GateId.G2, attempt=2)
    assert G.feature_gate([t, ok], True).status is GateStatus.FLAKY
    assert G.feature_gate([t, t.model_copy(update={"attempt": 2})], True).status is GateStatus.FAIL


def test_infrastructure_and_invalid_result_never_look_like_failures():
    infra = ex([], gate=GateId.G2, error=ResultErrorKind.INFRASTRUCTURE)
    invalid = ex([], gate=GateId.G2, error=ResultErrorKind.INVALID_RESULT)
    assert G.feature_gate([infra], True).status is GateStatus.BLOCKED
    assert G.feature_gate([invalid], True).status is GateStatus.UNVERIFIED
    assert G.feature_gate([ex([("f", P)], gate=GateId.G2), invalid], True).status is GateStatus.UNVERIFIED


def test_oom_is_a_candidate_failure():
    assert G.feature_gate([ex([], gate=GateId.G2, error=ResultErrorKind.RESOURCE_OOM)], True).status is GateStatus.FAIL


def test_ambiguous_identities_need_review():
    assert G.feature_gate([ex([("f", P)], gate=GateId.G2, ambiguous=["f"])], True).status is GateStatus.UNVERIFIED


def test_baseline_gate_records_known_failures_as_fail_and_is_usable():
    gate = G.baseline_gate([ex([("a", P), ("b", F)])])
    assert gate.status is GateStatus.FAIL and G.baseline_usable(gate)


def test_baseline_with_timeout_is_not_usable():
    gate = G.baseline_gate([ex([], error=ResultErrorKind.RESOURCE_TIMEOUT)])
    assert not G.baseline_usable(gate)


def test_build_gate_outcomes():
    assert G.build_gate(None).status is GateStatus.SKIPPED
    assert G.build_gate(ex([], gate=GateId.G1, exit_code=0)).status is GateStatus.PASS
    assert G.build_gate(ex([], gate=GateId.G1, exit_code=1)).status is GateStatus.FAIL
    assert G.build_gate(ex([], gate=GateId.G1, error=ResultErrorKind.INFRASTRUCTURE)).status is GateStatus.BLOCKED
