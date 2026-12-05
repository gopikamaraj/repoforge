"""Validator decision rules (no Harbor): ids with spaces, nop classification, wrong-patch expectations."""

from __future__ import annotations

from repoforge.packaging.validate import RunRecord, _check, read_id_list

SPACED = "test_runs[args0-json=False yaml=False]"


def _rec(label, reward, feature, problems=(), regression_failed=0):
    r = RunRecord(label=label, agent="oracle", patch="x", attempt=1)
    r.reward = {"reward": reward, "regression_failed": regression_failed}
    r.feature = feature
    r.problems = list(problems)
    return r


def test_id_list_keeps_parametrised_names_with_spaces(tmp_path):
    p = tmp_path / "feature_tests.txt"
    p.write_text(f"test_a\n{SPACED}\n\n", encoding="utf-8")
    assert read_id_list(p) == ["test_a", SPACED]


def test_oracle_passes_with_spaced_ids():
    rec = _rec("oracle", 1, {"test_a": ["PASSED", None], SPACED: ["PASSED", None]})
    _check(rec, ["test_a", SPACED])
    assert rec.checks == []


def test_oracle_missing_or_failing_test_is_a_check_failure():
    rec = _rec("oracle", 1, {"test_a": ["PASSED", None]})
    _check(rec, ["test_a", SPACED])
    assert rec.checks and SPACED in rec.checks[0]


def test_nop_requires_behavioural_failures_and_clean_baseline():
    good = _rec("nop", 0, {"t1": ["FAILED", "MISSING_API"], "t2": ["FAILED", "ASSERTION"]})
    _check(good, ["t1", "t2"])
    assert good.checks == []

    crash = _rec("nop", 0, {"t1": ["ERROR", "INVALID_TEST"], "t2": ["FAILED", "OTHER"]})
    _check(crash, ["t1", "t2"])
    assert any("not MISSING_API/ASSERTION" in c for c in crash.checks)

    undiscriminating = _rec("nop", 0, {"t1": ["PASSED", None], "t2": ["FAILED", "ASSERTION"]})
    _check(undiscriminating, ["t1", "t2"])
    assert any("do not discriminate" in c for c in undiscriminating.checks)

    dirty = _rec("nop", 0, {"t1": ["FAILED", "ASSERTION"]}, problems=["precheck failed"], regression_failed=3)
    _check(dirty, ["t1"])
    assert any("baseline not clean" in c for c in dirty.checks) and any("scorer problems" in c for c in dirty.checks)


def test_wrong_patch_must_be_rejected_by_the_expected_tests_for_the_right_reason():
    ok = _rec("wrong-w1", 0, {"t1": ["FAILED", "ASSERTION"], "t2": ["PASSED", None]})
    _check(ok, ["t1", "t2"], ("t1",))
    assert ok.checks == []

    accepted = _rec("wrong-w1", 1, {"t1": ["PASSED", None]})
    _check(accepted, ["t1"], ("t1",))
    assert any("wrong patch accepted" in c for c in accepted.checks)

    wrong_reason = _rec("wrong-w1", 0, {"t1": ["FAILED", "MISSING_API"]})
    _check(wrong_reason, ["t1"], ("t1",))
    assert any("expected ASSERTION" in c for c in wrong_reason.checks)


def test_nop_guard_tests_must_pass_and_the_rest_must_fail():
    """Change/bugfix tasks keep 'unchanged behaviour' guards that pass at the pin (ADR-024)."""
    guards = frozenset({"g1"})
    good = _rec("nop", 0, {"t1": ["FAILED", "ASSERTION"], "g1": ["PASSED", None]})
    _check(good, ["t1", "g1"], guards=guards)
    assert good.checks == []
    guard_broken = _rec("nop", 0, {"t1": ["FAILED", "ASSERTION"], "g1": ["FAILED", "ASSERTION"]})
    _check(guard_broken, ["t1", "g1"], guards=guards)
    assert any("guard" in c for c in guard_broken.checks)
    not_discriminating = _rec("nop", 0, {"t1": ["PASSED", None], "g1": ["PASSED", None]})
    _check(not_discriminating, ["t1", "g1"], guards=guards)
    assert any("do not discriminate" in c for c in not_discriminating.checks)
    only_guards = _rec("nop", 0, {"g1": ["PASSED", None]})
    _check(only_guards, ["g1"], guards=guards)
    assert any("nothing discriminates" in c for c in only_guards.checks)


def test_split_counts_and_description():
    from repoforge.packaging.validate import describe_split, split_counts
    feats = {"b1": ["FAILED", "ASSERTION"], "b2": ["PASSED", None], "g1": ["PASSED", None]}
    counts = split_counts(feats, ["b1", "b2", "g1"], frozenset({"g1"}))
    assert counts == {"behaviour_passed": 1, "behaviour_total": 2, "guards_passed": 1, "guards_total": 1}
    assert describe_split(counts) == "behaviour 1/2 pass, guards 1/1 pass"
    assert describe_split(split_counts(feats, ["b1"], frozenset())) == "behaviour 0/1 pass, no guards"


def test_oracle_reports_behaviour_and_guard_failures_separately():
    guards = frozenset({"g1"})
    rec = _rec("oracle", 1, {"b1": ["PASSED", None], "g1": ["FAILED", "ASSERTION"]})
    _check(rec, ["b1", "g1"], guards=guards)
    assert rec.checks == ["guard tests not passing: ['g1']"]
    rec = _rec("oracle", 1, {"b1": ["FAILED", "ASSERTION"], "g1": ["PASSED", None]})
    _check(rec, ["b1", "g1"], guards=guards)
    assert rec.checks == ["behaviour tests not passing: ['b1']"]


def test_factory_report_shows_the_split_and_derived_wrong_patches():
    from repoforge.packaging.factory import _markdown
    split = {"behaviour_passed": 0, "behaviour_total": 6, "guards_passed": 7, "guards_total": 7}
    runs = [{"label": "oracle", "reward": {"reward": 1}, "behaviour_passed": 6, "behaviour_total": 6,
             "guards_passed": 7, "guards_total": 7},
            {"label": "nop", "reward": {"reward": 0}, **split},
            {"label": "wrong-w1", "reward": {"reward": 0}}]
    row = {"contract": "contracts/x/t", "task_type": "change", "prior": "rejected_ai_pr", "verdict": "ACCEPTED",
           "runs": runs, "guard_note": "Guards keep flags unchanged.", "total_seconds": 1.0,
           "wrong_patches": [{"id": "w1", "label": "derived from public rejected PR https://x/pull/1", "breaks": "b"},
                             {"id": "w2", "label": "authored", "breaks": "c"}]}
    text = _markdown([row], 1.0)
    assert "0 (behaviour 0/6 pass, guards 7/7 pass)" in text
    assert "1 (behaviour 6/6 pass, guards 7/7 pass)" in text
    assert "| 2 (1) |" in text
    assert "`t` (7 guards): Guards keep flags unchanged." in text
