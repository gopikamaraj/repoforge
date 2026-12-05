"""Patch application, protected paths, and the append-only evidence store."""

import os
import stat
from datetime import UTC, datetime
from pathlib import Path

import pytest

from repoforge.core.enums import GateId, GateStatus, ResultErrorKind, Verdict
from repoforge.core.exceptions import RunNotFoundError
from repoforge.evidence.store import EvidenceStore, new_run_id, tree_digest
from repoforge.runner.junit import parse_junit  # noqa: F401  (import check)
from repoforge.sandbox.docker import ExecutionRecord
from repoforge.verification.engine import VerificationEngine
from repoforge.verification.models import DEFAULT_PROTECTED_GLOBS, GateResult, VerificationResult
from repoforge.verification.workspace import apply_patch, protected_violations

PATCH = """diff --git a/calc.py b/calc.py
--- a/calc.py
+++ b/calc.py
@@ -1 +1,2 @@
 x = 1
+y = 2
"""


@pytest.fixture
def ws(tmp_path):
    root = tmp_path / "ws"
    root.mkdir()
    (root / "calc.py").write_text("x = 1\n")
    return root


def test_apply_patch_reports_exactly_what_changed(ws):
    out = apply_patch(ws, PATCH)
    assert out.applied and out.changed == ("calc.py",) and (ws / "calc.py").read_text() == "x = 1\ny = 2\n"


def test_non_applying_patch_changes_nothing(ws):
    bad = PATCH.replace(" x = 1", " x = 999")
    out = apply_patch(ws, bad)
    assert not out.applied and out.detail and (ws / "calc.py").read_text() == "x = 1\n"


def test_patch_escaping_the_workspace_is_rejected(ws, tmp_path):
    evil = "diff --git a/../outside.py b/../outside.py\nnew file mode 100644\n--- /dev/null\n+++ b/../outside.py\n@@ -0,0 +1 @@\n+pwn\n"
    out = apply_patch(ws, evil)
    assert not out.applied and not (tmp_path / "outside.py").exists()


def test_patch_adding_a_symlink_is_detected(ws):
    link = "diff --git a/lnk b/lnk\nnew file mode 120000\n--- /dev/null\n+++ b/lnk\n@@ -0,0 +1 @@\n+/etc/passwd\n\\ No newline at end of file\n"
    out = apply_patch(ws, link)
    assert out.applied and out.new_symlinks == ("lnk",)


def test_symlink_detected_when_git_writes_it_as_a_plain_file(ws, monkeypatch):
    # Git for Windows defaults to core.symlinks=false: the link lands on disk as a regular
    # file holding its target. Force that behaviour on every OS.
    monkeypatch.setenv("GIT_CONFIG_PARAMETERS", "'core.symlinks=false'")
    link = "diff --git a/lnk b/lnk\nnew file mode 120000\n--- /dev/null\n+++ b/lnk\n@@ -0,0 +1 @@\n+/etc/passwd\n\\ No newline at end of file\n"
    out = apply_patch(ws, link)
    assert out.applied
    assert not (ws / "lnk").is_symlink()
    assert out.new_symlinks == ("lnk",)


def test_regular_file_replaced_by_symlink_is_detected(ws, monkeypatch):
    monkeypatch.setenv("GIT_CONFIG_PARAMETERS", "'core.symlinks=false'")
    (ws / "victim.txt").write_text("hi\n", encoding="utf-8")
    swap = (
        "diff --git a/victim.txt b/victim.txt\ndeleted file mode 100644\n--- a/victim.txt\n+++ /dev/null\n"
        "@@ -1 +0,0 @@\n-hi\n"
        "diff --git a/victim.txt b/victim.txt\nnew file mode 120000\n--- /dev/null\n+++ b/victim.txt\n"
        "@@ -0,0 +1 @@\n+/etc/passwd\n\\ No newline at end of file\n"
    )
    out = apply_patch(ws, swap)
    assert out.applied and out.new_symlinks == ("victim.txt",)


@pytest.mark.parametrize("path", ["tests/test_a.py", "pkg/tests/test_b.py", "test_top.py", "pkg/test_x.py", "conftest.py",
                                  "pkg/conftest.py", "pytest.ini", "tox.ini", "setup.cfg", "pkg/x_test.py"])
def test_protected_globs_cover_test_and_config_files(path):
    assert protected_violations((path,), DEFAULT_PROTECTED_GLOBS) == [path]


@pytest.mark.parametrize("path", ["calculator.py", "src/pkg/core.py", "README.md"])
def test_ordinary_source_is_not_protected(path):
    assert protected_violations((path,), DEFAULT_PROTECTED_GLOBS) == []


def _result(run_id):
    return VerificationResult(
        run_id=run_id, kind="change", snapshot_id="snap_x", git_commit="a" * 40, source_tree_hash="b" * 64, image="img",
        image_id="sha256:1", profile_hash="c" * 64, patch_sha256=None, bundle_sha256=None, verdict=Verdict.PASS,
        verdict_reason="ok", created_at=datetime.now(UTC),
        gates=(GateResult(gate=GateId.G0, name="n", status=GateStatus.PASS, mandatory=True, reason="r"),),
    )


def _commit(store, tmp_path):
    run_id = new_run_id()
    staging = store.staging()
    (staging / "logs").mkdir()
    (staging / "logs" / "a.txt").write_text("hello")
    store.commit(staging, run_id, _result(run_id))
    return run_id


def test_evidence_commit_is_verified_and_read_only(tmp_path):
    store = EvidenceStore(tmp_path)
    run_id = _commit(store, tmp_path)
    assert all(ok for _, ok, _ in store.verify(run_id))
    assert store.load(run_id).artifacts
    mode = (store.run_dir(run_id) / "logs" / "a.txt").stat().st_mode
    assert not mode & stat.S_IWUSR


def test_evidence_tampering_is_detected(tmp_path):
    store = EvidenceStore(tmp_path)
    run_id = _commit(store, tmp_path)
    target = store.run_dir(run_id) / "logs" / "a.txt"
    os.chmod(target.parent, 0o755)
    os.chmod(target, 0o644)
    target.write_text("tampered")
    failed = [n for n, ok, _ in store.verify(run_id) if not ok]
    assert failed == ["file:logs/a.txt"]


def test_unlisted_and_missing_evidence_files_are_detected(tmp_path):
    store = EvidenceStore(tmp_path)
    run_id = _commit(store, tmp_path)
    d = store.run_dir(run_id)
    os.chmod(d, 0o755)
    os.chmod(d / "logs", 0o755)
    (d / "logs" / "extra.txt").write_text("injected")
    os.chmod(d / "logs" / "a.txt", 0o644)
    (d / "logs" / "a.txt").unlink()
    failed = {n for n, ok, _ in store.verify(run_id) if not ok}
    assert failed == {"file:logs/a.txt", "no-unlisted-files"}


def test_runs_are_never_overwritten(tmp_path):
    store = EvidenceStore(tmp_path)
    run_id = _commit(store, tmp_path)
    staging = store.staging()
    (staging / "x.txt").write_text("again")
    with pytest.raises(OSError):
        store.commit(staging, run_id, _result(run_id))


def test_unknown_and_malformed_run_ids(tmp_path):
    store = EvidenceStore(tmp_path)
    with pytest.raises(RunNotFoundError):
        store.load("run_20260101T000000_deadbeef")
    with pytest.raises(RunNotFoundError):
        store.run_dir("../../etc")


def test_baseline_index_keeps_the_first_baseline(tmp_path):
    store = EvidenceStore(tmp_path)
    store.record_baseline("k", "run_20260101T000000_aaaaaaaa")
    store.record_baseline("k", "run_20260101T000001_bbbbbbbb")
    assert store.find_baseline("k") == "run_20260101T000000_aaaaaaaa"


def test_tree_digest_depends_on_content_and_paths_only(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    for d in (a, b):
        (d / "sub").mkdir(parents=True)
        (d / "sub" / "f.py").write_text("x")
    assert tree_digest(a) == tree_digest(b)
    (b / "sub" / "f.py").write_text("y")
    assert tree_digest(a) != tree_digest(b)


# --- how a finished container run becomes an ExecutionResult ----------------------------------------------

GOOD = b'<testsuites><testsuite><testcase classname="t" name="a"/></testsuite></testsuites>'
BAD = b'<testsuites><testsuite><testcase classname="t" name="a"><failure message="assert False"/></testcase></testsuite></testsuites>'


def rec(**kw):
    base = dict(command=["pytest"], exit_code=0, stdout="", stderr="", duration_seconds=0.1)
    return ExecutionRecord(**{**base, **kw})


def to_result(record, junit):
    return VerificationEngine._to_result(GateId.G2, 1, ["pytest"], record, junit, True)


def test_exit_zero_with_failing_xml_is_not_trusted():
    assert to_result(rec(exit_code=0), BAD).error_kind is ResultErrorKind.INVALID_RESULT


def test_exit_one_with_all_passing_xml_is_not_trusted():
    assert to_result(rec(exit_code=1), GOOD).error_kind is ResultErrorKind.INVALID_RESULT


@pytest.mark.parametrize("code", [3, 4, 5, 137, 139])
def test_unexpected_exit_codes_are_not_trusted(code):
    assert to_result(rec(exit_code=code), GOOD).error_kind is ResultErrorKind.INVALID_RESULT


def test_missing_xml_is_invalid_result():
    assert to_result(rec(exit_code=0), None).error_kind is ResultErrorKind.INVALID_RESULT


def test_consistent_runs_are_accepted():
    assert to_result(rec(exit_code=0), GOOD).error_kind is None
    assert to_result(rec(exit_code=1), BAD).error_kind is None


def test_infrastructure_timeout_and_oom_take_precedence_over_xml():
    assert to_result(rec(infrastructure_error="docker down"), GOOD).error_kind is ResultErrorKind.INFRASTRUCTURE
    assert to_result(rec(timed_out=True, exit_code=None), GOOD).error_kind is ResultErrorKind.RESOURCE_TIMEOUT
    assert to_result(rec(oom_killed=True, exit_code=137), None).error_kind is ResultErrorKind.RESOURCE_OOM
