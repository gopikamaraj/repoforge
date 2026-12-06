"""Package runner, no Docker: result parsing and the reward panel on the saved evidence, streaming and cancel with a
fake subprocess, the lock, and the exact commands."""

import json
import shutil
import sys
import time
from pathlib import Path

import pytest

from repoforge.ui import package_api, runner

ROOT = Path(__file__).resolve().parents[2]
FAKE = Path(__file__).with_name("fake_harbor.py")
ROWS = list(package_api.manifest_rows())


def _kinds(row):
    return ["nop", "oracle"] + [f"wrong:{w['id']}" for w in package_api.wrong_solutions(row)]


@pytest.mark.parametrize("row", ROWS, ids=[r["id"] for r in ROWS])
def test_reward_panel_equals_recorded_reward_in_replay(row):
    for kind in _kinds(row):
        v = runner.replay({"id": row["id"], "kind": kind})
        p = v["reward_panel"]
        assert p["recorded"] is not None, (row["id"], kind)
        assert p["equal"], (row["id"], kind, p["reward"], p["recorded"])
        if kind == "nop":
            assert p["reward"] == 0.0
        elif kind == "oracle":
            assert p["reward"] == 1.0
        else:
            assert p["reward"] < 1.0  # rule 6: a wrong solution scores below 1.0


def test_parsing_three_tasks_matches_the_verifier_summary():
    for mid in ("trim-value-min-size-value-regex", "max-uses", "format-help-list"):
        v = runner.replay({"id": mid, "kind": "oracle"})
        files, _ = runner.replay_files(mid, "oracle")
        s = json.loads(files.read("verifier/score-summary.json"))
        c = v["reward_panel"]["counts"]
        assert c["feature_passed"] == s["feature_passed"] and c["feature_total"] == s["feature_total"]
        assert c["regression_failed"] == s["regression_failed"] and c["guard_failed"] == s["guards_failed"]
        assert v["tests"]["counts"]["regression"] == s["regression_baseline"]
        assert "replay of the run on" in v["label"]


def test_nop_has_every_feature_test_failing():
    v = runner.replay({"id": "trim-value-min-size-value-regex", "kind": "nop"})
    feat = [r for r in v["tests"]["rows"] if r[1] == "feature"]
    assert len(feat) == 57 and all(r[2] == "failed" for r in feat)
    assert all(r[2] == "passed" for r in v["tests"]["rows"] if r[1] != "feature")


def test_commands_are_the_guides():
    row = package_api.resolve("click-max-uses")
    assert runner.command_args(row, "nop", "OUT") == ["harbor", "run", "-p", "tasks/research-ir/click-max-uses", "-a", "nop",
                                                      "-k", "1", "-o", "OUT", "--no-delete", "-y"]
    assert runner.command_args(row, "oracle", "OUT")[5] == "oracle"
    w = runner.command_args(row, "wrong:x", "OUT", task_dir="T")
    assert w[:6] == ["harbor", "run", "-p", "T", "-a", "oracle"] and w[-3:] == ["wrong", "-y", "-q"]


def test_file_route_refuses_escapes():
    for bad in ("../x", "/etc/passwd", "tasks/x", "verifier/../../x"):
        with pytest.raises(ValueError):
            runner.read_file({"mode": "replay", "id": "click-max-uses", "kind": "oracle", "path": bad})
    rel, raw = runner.read_file({"mode": "replay", "id": "click-max-uses", "kind": "oracle", "path": "verifier/reward.txt"})
    assert raw.strip() == b"1.0"


def test_scrub_removes_the_home_folder():
    assert "Users" not in runner.scrub(r"C:\Users\someone\x and C:/Users/other/y")


@pytest.fixture()
def fake(monkeypatch):
    runs = ROOT / "runs" / "test-ui"
    shutil.rmtree(runs, ignore_errors=True)
    monkeypatch.setattr(runner, "RUNS", runs)
    monkeypatch.setattr(runner, "LOCK", runs / ".lock")
    monkeypatch.setattr(runner, "docker_containers", lambda: [])
    src = next((ROOT / "evidence/validation/max-uses/official/oracle").glob("*/*/result.json")).parent
    monkeypatch.setattr(runner, "HARBOR_PREFIX", [sys.executable, str(FAKE), "run", "--source", str(src)])
    monkeypatch.setattr(runner.RunStore, "_runs", {})

    def watch(run):  # the fake has no containers: mark phases from the folders it creates (docker events are live-only)
        while run.status == "running":
            t = run.trial_dir()
            if t is not None and (t / "agent").exists():
                run.mark("starting"), run.mark("agent")
            if t is not None and (t / "verifier").exists():
                run.mark("tests")
            if t is not None and (t / "verifier" / "regression-junit.xml").exists():
                run.mark("reward")
            time.sleep(0.1)
    monkeypatch.setattr(runner, "_watch", watch)
    yield runs
    shutil.rmtree(runs, ignore_errors=True)


def _wait(run, status, secs=30):
    t = time.time()
    while run.status != status and time.time() - t < secs:
        time.sleep(0.1)
    assert run.status == status, run.status


def test_live_run_streams_phases_log_and_result(fake):
    r = runner.start({"id": "click-max-uses", "kind": "oracle"})
    run = runner.RunStore.get(r["run"])
    assert (fake / ".lock").is_file()
    assert runner.start({"id": "click-max-uses", "kind": "nop"})["busy"] is True  # a second job is refused
    frames = b"".join(runner.stream(run.id)).decode()
    _wait(run, "done")
    assert "event: start" in frames and "event: end" in frames
    assert "Building image" in frames and "progress 1/1" in frames  # \r separated output becomes lines
    for ph in ("building", "agent", "tests", "reward"):
        assert f'"phase": "{ph}"' in frames, ph
    assert run.view and run.view["reward_panel"]["reward"] == 1.0 and run.view["reward_panel"]["equal"]
    assert not (fake / ".lock").exists()  # the lock is released
    assert (fake / run.id / "run.json").is_file() and (fake / run.id / "console.txt").is_file()
    assert runner.result({"run": run.id})["view"]["reward_panel"]["equal"]


def test_cancel_stops_only_this_runs_process_and_containers(fake, monkeypatch):
    calls = []
    real = runner._run  # taskkill must really stop the fake; docker commands are only recorded

    def record(cmd, timeout=15):
        calls.append(cmd)
        return real(cmd, timeout) if cmd[0] == "taskkill" else None
    monkeypatch.setattr(runner, "_run", record)
    seen: list = []  # Docker is free when the run starts; containers appear afterwards
    monkeypatch.setattr(runner, "docker_containers", lambda: list(seen))
    monkeypatch.setattr(runner, "HARBOR_PREFIX", [sys.executable, str(FAKE), "run", "--source", str(ROOT), "x", "hang"])
    r = runner.start({"id": "click-max-uses", "kind": "nop"})
    run = runner.RunStore.get(r["run"])
    seen.extend([{"id": "mine", "name": "click-max-uses__abc__env-main-1", "project": "click-max-uses__abc__env"},
                 {"id": "other", "name": "somebody-elses-db", "project": ""}])
    time.sleep(2.5)
    runner.cancel({"run": run.id})
    _wait(run, "cancelled")
    removed = [c[-1] for c in calls if c[:3] == ["docker", "rm", "-f"]]
    assert removed == ["mine"]  # the other container is never touched
    assert not (fake / ".lock").exists()


def test_wrong_solution_run_marks_phases_from_containers_named_after_the_copy(monkeypatch):
    """v1.8.3: a wrong solution runs from ``runs/ui/<run>/task``, so Harbor names the containers ``task__<id>...``."""
    import types

    ev = [f"{cid}|{act}|{name}" for cid, act, name in (
        ("a" * 64, "create", "task__rmncfrt__env-main-1"), ("a" * 64, "exec_start: bash /solution/solve.sh", "task__rmncfrt__env-main-1"),
        ("b" * 64, "create", "task__rmncfrt__verifier__trial-main-1"),
        ("b" * 64, "archive-path", "task__rmncfrt__verifier__trial-main-1"),
        ("c" * 64, "create", "other-task__xyz__env-main-1"))]  # not this run's: no ``task__`` prefix
    monkeypatch.setattr(runner.subprocess, "Popen",
                        lambda *a, **k: types.SimpleNamespace(stdout=iter(l + "\n" for l in ev), poll=lambda: 0))
    marks, seen = {}, {}
    run = types.SimpleNamespace(kind="wrong:m2-shift", row={"id": "max-uses"}, containers=seen, phase_marks=marks,
                                mark=lambda p: marks.setdefault(p, 0.0), events_proc=None)
    assert runner._token(run) == "task__"  # noqa: SLF001
    runner._watch(run)  # noqa: SLF001
    assert list(marks) == ["starting", "agent", "tests", "reward"]
    assert set(seen) == {"a" * 12, "b" * 12}
