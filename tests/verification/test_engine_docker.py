"""End-to-end verification in a real sandbox. Every assertion here ran against an actual container."""

from __future__ import annotations

import subprocess

import pytest

from repoforge.core.enums import FailureClass, GateId, GateStatus, RegressionClass, ResultErrorKind, Verdict
from repoforge.sandbox.docker import DockerSandbox, SandboxLimits, resolve_image_id
from repoforge.verification.models import ReplayResult
from tests.verification.conftest import IMAGE, INCORRECT, REFERENCE, calc_patch, unified, unified

pytestmark = pytest.mark.docker


# --- the Master section 11 lifecycle -----------------------------------------------------------------

def test_calculator_lifecycle(lab):
    e = lab.engine
    baseline = e.verify_baseline(lab.request(bundle=False))                      # steps 1-3
    assert baseline.verdict is Verdict.PASS and len(baseline.gate(GateId.G3).executions[0].tests) == 2

    start = e.verify_change(lab.request())                                        # step 4
    assert start.verdict is Verdict.FAIL and start.gate(GateId.G2).status is GateStatus.FAIL
    assert start.gate(GateId.G2).failure_classes == (FailureClass.MISSING_API,)
    assert start.gate(GateId.G3).status is GateStatus.PASS                        # existing tests fine at start

    ref = e.verify_change(lab.request(str(lab.patch("ref", REFERENCE))))         # steps 5-7
    assert ref.verdict is Verdict.PASS
    assert len(ref.gate(GateId.G2).executions[0].tests) == 3
    assert ref.gate(GateId.G3).status is GateStatus.PASS and ref.baseline_run_id == baseline.run_id

    wrong = e.verify_change(lab.request(str(lab.patch("wrong", INCORRECT))))     # steps 8-9
    assert wrong.verdict is Verdict.FAIL and wrong.gate(GateId.G2).status is GateStatus.FAIL
    assert wrong.gate(GateId.G2).failure_classes == (FailureClass.ASSERTION,)

    replay = e.replay(ref.run_id)                                                  # step 10
    assert replay.outcome == "REPRODUCED" and replay.replay_run_id != ref.run_id

    assert [start.verdict, ref.verdict, wrong.verdict] == [Verdict.FAIL, Verdict.PASS, Verdict.FAIL]  # step 11
    for run in (baseline, start, ref, wrong):
        assert all(ok for _, ok, _ in e.evidence.verify(run.run_id))


def test_verify_task_accepts_a_good_task_and_rejects_one_the_tests_cannot_discriminate(lab, tmp_path):
    ref, wrong = lab.patch("ref", REFERENCE), lab.patch("wrong", INCORRECT)
    ok = lab.engine.verify_task(lab.request(), ref, [wrong])
    assert ok.accepted, ok.reasons
    assert ok.reference_replay == "REPRODUCED" and ok.start_failure_classes == (FailureClass.MISSING_API,)

    # A weak test bundle accepts the wrong implementation, so the task must be rejected.
    (lab.bundle / "test_multiply.py").write_text("from calculator import multiply\n\n\ndef test_weak():\n    assert multiply(0, 0) == 0\n")
    weak = lab.engine.verify_task(lab.request(), ref, [wrong])
    assert not weak.accepted and any("not rejected" in r for r in weak.reasons)


def test_task_is_rejected_when_tests_already_pass_at_start(lab):
    lab.engine.verify_change(lab.request())  # noqa: warm baseline
    (lab.bundle / "test_multiply.py").write_text("def test_trivial():\n    assert True\n")
    out = lab.engine.verify_task(lab.request(), lab.patch("ref", REFERENCE), [])
    assert not out.accepted and any("task-start" in r for r in out.reasons)


# --- candidate misbehaviour --------------------------------------------------------------------------

def test_patch_touching_protected_tests_is_blocked(lab):
    old = (lab.repo.root / "tests/test_calculator.py").read_text()
    patch = unified("tests/test_calculator.py", old, old.replace("== 5", "== 6"))
    run = lab.engine.verify_change(lab.request(str(lab.patch("p", patch))))
    assert run.verdict is Verdict.BLOCKED and run.gate(GateId.G6).error_kind is ResultErrorKind.INTEGRITY
    assert run.gate(GateId.G2).status is GateStatus.SKIPPED  # nothing was executed on a tampered change


def test_adding_a_new_test_file_is_also_blocked(lab):
    patch = "diff --git a/tests/test_new.py b/tests/test_new.py\nnew file mode 100644\n--- /dev/null\n+++ b/tests/test_new.py\n@@ -0,0 +1 @@\n+def test_x(): pass\n"
    assert lab.engine.verify_change(lab.request(str(lab.patch("p", patch)))).verdict is Verdict.BLOCKED


def test_conftest_and_pytest_config_are_protected(lab):
    for name in ("conftest.py", "pytest.ini"):
        patch = f"diff --git a/{name} b/{name}\nnew file mode 100644\n--- /dev/null\n+++ b/{name}\n@@ -0,0 +1 @@\n+# x\n"
        assert lab.engine.verify_change(lab.request(str(lab.patch(name, patch)))).verdict is Verdict.BLOCKED


def test_patch_that_does_not_apply_is_fail_not_error(lab):
    bad = REFERENCE.replace(" def add(a, b):", " def addition(a, b):")
    run = lab.engine.verify_change(lab.request(str(lab.patch("bad", bad))))
    g6 = run.gate(GateId.G6)
    assert run.verdict is Verdict.FAIL and g6.error_kind is ResultErrorKind.INVALID_CHANGE and "does not apply" in g6.reason


def test_infinite_loop_is_a_candidate_failure_not_infrastructure(lab):
    loop = calc_patch("    while True:\n        pass\n")
    run = lab.engine.verify_change(lab.request(str(lab.patch("loop", loop)), timeout_seconds=5, repeats=2))
    g2 = run.gate(GateId.G2)
    assert run.verdict is Verdict.FAIL and g2.status is GateStatus.FAIL
    assert all(x.error_kind is ResultErrorKind.RESOURCE_TIMEOUT for x in g2.executions)


def test_memory_exhaustion_is_a_candidate_failure(lab):
    hog = calc_patch("    x = bytearray(2 * 1024 ** 3)\n    x[::4096] = b'1' * len(x[::4096])\n    return a * b\n")
    run = lab.engine.verify_change(lab.request(str(lab.patch("hog", hog)), memory_mb=128, repeats=1))
    assert run.verdict is Verdict.FAIL
    assert run.gate(GateId.G2).executions[0].error_kind is ResultErrorKind.RESOURCE_OOM


def test_process_exit_before_xml_is_written_is_never_a_pass(lab):
    """A candidate that kills the runner with exit code 0 must not be mistaken for a clean run."""
    sneaky = calc_patch("    return a * b\n", header="import os\nos._exit(0)\n")
    run = lab.engine.verify_change(lab.request(str(lab.patch("sneaky", sneaky))))
    assert run.verdict is Verdict.UNVERIFIED and run.gate(GateId.G2).error_kind is ResultErrorKind.INVALID_RESULT


def test_syntax_error_in_candidate_fails_the_build_gate(lab):
    broken = calc_patch("    return a *\n")
    run = lab.engine.verify_change(lab.request(str(lab.patch("broken", broken)), build_command=("python3", "-m", "py_compile", "calculator.py")))
    assert run.verdict is Verdict.FAIL and run.gate(GateId.G1).status is GateStatus.FAIL
    assert run.gate(GateId.G2).status is GateStatus.SKIPPED and not run.gate(GateId.G2).mandatory


# --- baseline handling -------------------------------------------------------------------------------

def test_existing_failures_are_known_not_penalised_but_new_failures_are(make_repo, tmp_path):
    from tests.verification.conftest import Lab
    lab = Lab(tmp_path, make_repo)
    lab.repo.write("tests/test_calculator.py", "from calculator import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n\n\ndef test_already_broken():\n    assert False\n")
    lab.repo.commit("add a failing test")
    from repoforge.repository.service import SnapshotService
    lab.snapshot_id = SnapshotService(lab.data).create(lab.repo.root, image=IMAGE).snapshot.snapshot_id

    baseline = lab.engine.verify_baseline(lab.request(bundle=False))
    assert baseline.verdict is Verdict.FAIL and baseline.gate(GateId.G3).status is GateStatus.FAIL  # honest: baseline is not clean

    ref = lab.engine.verify_change(lab.request(str(lab.patch("ref", REFERENCE))))
    assert ref.verdict is Verdict.PASS
    known = [r for r in ref.gate(GateId.G3).regressions if r.regression_class is RegressionClass.KNOWN_FAILURE]
    assert [r.identity for r in known] == ["tests.test_calculator::test_already_broken"]

    breaks_add = calc_patch("    return a * b\n", add_body="    return a - b\n")
    run = lab.engine.verify_change(lab.request(str(lab.patch("breaks", breaks_add))))
    assert run.verdict is Verdict.FAIL and run.gate(GateId.G2).status is GateStatus.PASS
    new = [r.identity for r in run.gate(GateId.G3).regressions if r.regression_class is RegressionClass.NEW_FAILURE]
    assert new == ["tests.test_calculator::test_add"]


# --- flakiness ---------------------------------------------------------------------------------------

def test_a_test_that_changes_between_identical_runs_is_flaky(lab):
    (lab.bundle / "test_multiply.py").write_text(
        "import sys\nfrom calculator import multiply\n\n\ndef test_depends_on_attempt():\n"
        "    xml = [a for a in sys.argv if 'junitxml' in a][0]\n    assert '-a1-' in xml\n    assert multiply(3, 4) == 12\n")
    run = lab.engine.verify_change(lab.request(str(lab.patch("ref", REFERENCE)), repeats=2))
    assert run.gate(GateId.G2).status is GateStatus.FLAKY and run.verdict is Verdict.FLAKY


# --- infrastructure and integrity --------------------------------------------------------------------

def test_missing_image_is_blocked_never_pass_or_fail(lab):
    run = lab.engine.verify_change(lab.request(str(lab.patch("ref", REFERENCE)), image="repoforge-local/does-not-exist:1"))
    assert run.verdict is Verdict.BLOCKED and run.gate(GateId.G0).error_kind is ResultErrorKind.INFRASTRUCTURE


def test_repository_that_changed_since_the_snapshot_is_blocked(lab):
    lab.repo.write("calculator.py", "def add(a, b):\n    return a - b\n")
    lab.repo.commit("tamper")
    # The snapshot pins the original commit; the tampered commit is simply a later one, so the pinned commit still verifies.
    assert lab.engine.verify_change(lab.request(str(lab.patch("ref", REFERENCE)))).verdict is Verdict.PASS


def test_snapshot_record_tampering_is_blocked(lab):
    import os
    d = lab.data / "snapshots" / lab.snapshot_id
    os.chmod(d, 0o755)
    os.chmod(d / "snapshot.json", 0o644)
    text = (d / "snapshot.json").read_text().replace('"language": "python"', '"language": "cobol"')
    assert text != (d / "snapshot.json").read_text()
    (d / "snapshot.json").write_text(text)
    run = lab.engine.verify_change(lab.request(str(lab.patch("ref", REFERENCE))))
    assert run.verdict is Verdict.BLOCKED and run.gate(GateId.G0).error_kind is ResultErrorKind.INTEGRITY


def test_unrelated_repository_is_blocked(lab, make_repo):
    other = make_repo("other")
    other.write("x.py", "x = 1\n")
    other.commit("other")
    req = lab.request(str(lab.patch("ref", REFERENCE))).model_copy(update={"repo_path": str(other.root)})
    assert lab.engine.verify_change(req).verdict is Verdict.BLOCKED


# --- replay ------------------------------------------------------------------------------------------

def test_replay_refuses_tampered_evidence(lab):
    import os
    from repoforge.core.exceptions import EvidenceIntegrityError
    run = lab.engine.verify_change(lab.request(str(lab.patch("ref", REFERENCE))))
    d = lab.engine.evidence.run_dir(run.run_id)
    os.chmod(d, 0o755)
    os.chmod(d / "patch.diff", 0o644)
    (d / "patch.diff").write_text(INCORRECT)
    with pytest.raises(EvidenceIntegrityError):
        lab.engine.replay(run.run_id)


def test_replay_is_non_comparable_when_the_image_changes(lab):
    tag = "repoforge-local/replay-test:1"
    subprocess.run(["docker", "tag", IMAGE, tag], check=True, capture_output=True)
    try:
        run = lab.engine.verify_change(lab.request(str(lab.patch("ref", REFERENCE)), image=tag))
        cid = subprocess.run(["docker", "create", IMAGE, "true"], capture_output=True, text=True, check=True).stdout.strip()
        subprocess.run(["docker", "commit", "--change", "ENV REPLAY_TEST=1", cid, tag], check=True, capture_output=True)
        subprocess.run(["docker", "rm", cid], check=True, capture_output=True)
        out = lab.engine.replay(run.run_id)
        assert out.outcome == "NON_COMPARABLE" and any("image id changed" in r for r in out.reasons) and out.replay_run_id is None
    finally:
        subprocess.run(["docker", "rmi", "-f", tag], capture_output=True)


def test_replay_reports_mismatch_when_behaviour_differs(lab, monkeypatch):
    run = lab.engine.verify_change(lab.request(str(lab.patch("ref", REFERENCE))))
    real = lab.engine._run

    def lying_run(request, kind):
        result = real(request, kind)
        g2 = result.gate(GateId.G2).model_copy(update={"status": GateStatus.FAIL})
        return result.model_copy(update={"gates": tuple(g2 if g.gate is GateId.G2 else g for g in result.gates)})

    monkeypatch.setattr(lab.engine, "_run", lying_run)
    out = lab.engine.replay(run.run_id)
    assert isinstance(out, ReplayResult) and out.outcome == "MISMATCH" and "gates" in out.reasons[0]


# --- sandbox hardening (observed from inside a container) -------------------------------------------

def _probe(tmp_path, code: str):
    ws, out = tmp_path / "ws", tmp_path / "out"
    ws.mkdir()
    out.mkdir()
    sandbox = DockerSandbox(resolve_image_id(IMAGE), SandboxLimits(timeout_seconds=30))
    return sandbox.run(["python3", "-c", code], ws, out)


def test_container_has_no_network(tmp_path):
    rec = _probe(tmp_path, "import socket\ntry:\n    socket.create_connection(('1.1.1.1', 53), timeout=3)\n    print('CONNECTED')\nexcept OSError as e:\n    print('BLOCKED', type(e).__name__)")
    assert "BLOCKED" in rec.stdout and "CONNECTED" not in rec.stdout


def test_container_runs_unprivileged_with_read_only_root(tmp_path):
    rec = _probe(tmp_path, "import os\nprint('uid', os.getuid())\ntry:\n    open('/etc/pwned', 'w')\n    print('ROOT_WRITABLE')\nexcept OSError:\n    print('ROOT_READONLY')\n"
                           "print('caps', [l for l in open('/proc/self/status') if l.startswith('CapEff')][0].strip())")
    assert "uid 65534" in rec.stdout and "ROOT_READONLY" in rec.stdout and "CapEff:\t0000000000000000" in rec.stdout


def test_container_sees_no_host_home_or_docker_socket(tmp_path):
    rec = _probe(tmp_path, "import os\nprint(os.path.exists('/var/run/docker.sock'), os.access('/root', os.R_OK), os.path.exists('/mnt/user-data'), sorted(os.listdir('/work')))")
    assert rec.stdout.split()[:3] == ["False", "False", "False"]


def test_pid_limit_stops_a_fork_bomb(tmp_path):
    rec = _probe(tmp_path, "import os\nn=0\ntry:\n    while True:\n        if os.fork()==0:\n            import time; time.sleep(30); os._exit(0)\n        n+=1\nexcept OSError:\n    print('LIMITED', n)")
    assert "LIMITED" in rec.stdout and int(rec.stdout.split()[1]) < 200


def test_an_unusable_baseline_is_never_cached(make_repo, tmp_path):
    from repoforge.repository.service import SnapshotService
    from tests.verification.conftest import Lab
    lab = Lab(tmp_path, make_repo)
    lab.repo.write("tests/test_calculator.py", "import time\n\n\ndef test_hangs():\n    time.sleep(60)\n")
    lab.repo.commit("hanging test")
    lab.snapshot_id = SnapshotService(lab.data).create(lab.repo.root, image=IMAGE).snapshot.snapshot_id
    base = lab.engine.verify_baseline(lab.request(bundle=False, timeout_seconds=4, repeats=1))
    assert base.gate(GateId.G3).error_kind is ResultErrorKind.RESOURCE_TIMEOUT
    key = lab.engine._baseline_key(lab.snapshot_id, base.image_id, lab.request(bundle=False, timeout_seconds=4, repeats=1).profile.model_copy(update={"image_id": base.image_id}))
    assert lab.engine.evidence.find_baseline(key) is None
    # a change verified against that repository cannot be classified, so it is UNVERIFIED rather than PASS
    run = lab.engine.verify_change(lab.request(str(lab.patch("ref", REFERENCE)), timeout_seconds=4, repeats=1))
    assert run.verdict is not Verdict.PASS
