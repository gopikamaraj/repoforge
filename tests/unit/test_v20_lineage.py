"""v2.0 (V20-D38): the lineage panel of a spec made on the page, and its "Re-check in Lean"."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from repoforge.lean import certify as LEAN
from repoforge.ui import lineage as L
from repoforge.ui import create, runner, server, world_api

ROOT = Path(__file__).resolve().parents[2]
RID = "ui-20261210T000001Z"
PID = RID + "-01"
MAN = {"task": "fixturemode-keep-default", "module": "RF.Tasks.FixturemodeKeepDefault", "certificates": [
    {"id": "case_c001", "kind": "case", "source": "c001", "test": "test_a_c001", "checked": True, "axioms": ["propext"]},
    {"id": "row_r001", "kind": "row", "source": "r001", "test": "test_b", "checked": True, "axioms": []}]}


@pytest.fixture()
def made(tmp_path, monkeypatch):
    runs = tmp_path / "runs"
    base = runs / RID
    for d in ("candidates", "specs", f"work/{PID}/lean", f"code/{PID}"):
        (base / d).mkdir(parents=True)
    (base / "run.json").write_text(json.dumps({"repo": "click", "ideas": 1, "chooser": "heuristic"}))
    shutil.copyfile(ROOT / "tests" / "fixtures" / "v19" / "df-type-lower.ir.yaml", base / "specs" / f"{PID}.ir.yaml")
    (base / "candidates" / f"{PID}.json").write_text(json.dumps({
        "pid": PID, "status": "ready", "chooser": "heuristic", "model": "none", "task": "fixturemode-keep-default",
        "target": "type-multi", "rules": ["default-extend", "lower"], "type_name": "FixtureMode",
        "gap": {"gap_id": "scn:setting-default-values-for-processed-options:b56b1ebb",
                "name": "Setting default values for processed options", "family": "default",
                "peers": ["javascript:commander-js"], "evidence": ["ev:288b893815"]},
        "lean": {"status": "certified", "checked": 2, "certificates": 2}}))
    (base / "work" / PID / "lean" / "manifest.json").write_text(json.dumps(MAN))
    (base / "work" / PID / "lean" / "FixturemodeKeepDefault.lean").write_text("theorem case_c001 : True := trivial\n")
    monkeypatch.setattr(runner, "MADE_RUNS", runs)
    monkeypatch.setattr(runner, "RUNS", tmp_path / "ui-runs")
    monkeypatch.setattr(runner, "LOCK", tmp_path / "ui-runs" / ".lock")
    monkeypatch.setattr(runner, "docker_containers", lambda: [])
    monkeypatch.setattr(runner.RunStore, "_runs", {})
    monkeypatch.setattr(create, "JOBS", tmp_path / "jobs")
    monkeypatch.setattr(create, "LOCK", tmp_path / "jobs" / ".lock")
    monkeypatch.setattr(world_api, "_RATE", __import__("collections").defaultdict(__import__("collections").deque))
    return base


SID = "s-testsession01"


def ok_check(src, module, man):
    for c in man["certificates"]:
        c["checked"] = True
    return {"certificates": 2, "checked": 2, "failed": [], "errors": [], "banned": [], "seconds": 1, "compiled": True}


def lean_ok(monkeypatch, check=ok_check):
    monkeypatch.setattr(LEAN, "lake", lambda: "lake")
    monkeypatch.setattr(LEAN, "kernel_check", check)
    monkeypatch.setattr(LEAN, "_run", lambda cmd, timeout=0: type("P", (), {"returncode": 0, "stdout": "Lean (version 4.36.0)\n"})())


def test_lineage_runs_from_the_gap_to_the_harbor_runs(made) -> None:
    v = L.lineage({"id": "made:" + RID})
    assert v["counted"] is False and v["gap"]["gap_id"].startswith("scn:setting-default-values")
    m = v["gap"]["mapping"]  # the active world version's row for this gap (V20-D35: computed by code)
    assert m["capability"] == "cap:command-line-parsing:setting-default-values-for-processed-options"
    assert m["accepted"] and m["operations"] == ["default_rule"] and m["world_version"]
    assert "default_rule" in v["operations"]["answering"] and v["operations"]["mapping_ops_in_spec"] == ["default_rule"]
    assert all(o["plumbing"] for o in v["operations"]["in_spec"] if o["op"] == "read_source")
    assert v["spec"]["path"].endswith(f"{RID}/specs/{PID}.ir.yaml") and len(v["spec"]["sha256"]) == 64
    assert v["lean"]["count"] == 2 and v["lean"]["checked"] == 2 and v["lean"]["by_kind"] == {"case": 1, "row": 1}
    assert v["lean"]["stage"].startswith("create") and v["lean"]["recheck"] is None
    assert v["harbor"] is None  # not built yet

    (made / "code" / PID / "build.json").write_text(json.dumps({
        "accepted": True, "validation": "full", "stop": None, "lean": {"status": "certified"},
        "harbor": {"verdict": "ACCEPTED", "reasons": [], "runs": [{"label": "oracle", "reward": 1.0},
                                                                  {"label": "nop", "reward": 0.0}]}}))
    final = made / "work" / PID / "build" / "lean-final"
    final.mkdir(parents=True)
    (final / "manifest.json").write_text(json.dumps(MAN))
    v = L.lineage({"id": "made:" + RID})
    assert v["harbor"]["verdict"] == "ACCEPTED" and [r["label"] for r in v["harbor"]["runs"]] == ["oracle", "nop"]
    assert v["lean"]["stage"].startswith("build")  # the certificates checked against this run's Docker results


def test_a_failed_build_shows_its_error(made) -> None:
    (made / "code" / PID / "build.json").write_text(json.dumps(
        {"accepted": False, "stop": "build_error", "error": "FileNotFoundError: x"}))
    h = L.lineage({"id": "made:" + RID})["harbor"]
    assert h["accepted"] is False and h["stop"] == "build_error" and h["error"] == "FileNotFoundError: x"


def test_bad_ids_are_refused(made) -> None:
    for bad in ("made:../x", "made:ui-local", "ui-20261210T000001Z/../../etc"):
        with pytest.raises(ValueError):
            L.lineage({"id": bad})


def test_recheck_kernel_checks_a_copy_and_records_the_result(made, monkeypatch) -> None:
    seen = {}

    def fake_check(src, module, man):
        seen.update(src=src, module=module)
        for c in man["certificates"]:
            c["checked"] = True
        return {"certificates": 2, "checked": 2, "failed": [], "errors": [], "banned": [], "seconds": 1, "compiled": True}

    monkeypatch.setattr(LEAN, "lake", lambda: "lake")
    monkeypatch.setattr(LEAN, "kernel_check", fake_check)
    monkeypatch.setattr(LEAN, "_run", lambda cmd, timeout=0: type("P", (), {"returncode": 0, "stdout": "Lean (version 4.36.0)\n"})())
    before = (made / "work" / PID / "lean" / "manifest.json").read_bytes()
    r = L.recheck({"id": "made:" + RID, "_session": SID})
    assert r["status"] == "pass" and r["checked"] == 2 and r["agrees_with_record"] and r["lean"].startswith("Lean")
    assert seen["module"] == "FixturemodeKeepDefault" and seen["src"].startswith("theorem")
    assert (made / "work" / PID / "lean" / "manifest.json").read_bytes() == before  # the record is never rewritten
    assert json.loads((made / "code" / PID / "lean-recheck.json").read_text())["status"] == "pass"
    assert L.lineage({"id": "made:" + RID})["lean"]["recheck"]["status"] == "pass"


def test_recheck_fails_when_a_certificate_does_not_check(made, monkeypatch) -> None:
    def bad_check(src, module, man):
        man["certificates"][1]["checked"] = False
        return {"certificates": 2, "checked": 1, "failed": ["row_r001"], "errors": ["x: error"], "banned": [],
                "seconds": 1, "compiled": False}

    monkeypatch.setattr(LEAN, "lake", lambda: "lake")
    monkeypatch.setattr(LEAN, "kernel_check", bad_check)
    monkeypatch.setattr(LEAN, "_run", lambda cmd, timeout=0: type("P", (), {"returncode": 1, "stdout": ""})())
    r = L.recheck({"id": "made:" + RID, "_session": SID})
    assert r["status"] == "fail" and r["failed"] == ["row_r001"] and r["agrees_with_record"] is False


def test_recheck_says_when_lean_is_missing(made, monkeypatch) -> None:
    monkeypatch.setattr(LEAN, "lake", lambda: None)
    with pytest.raises(ValueError, match="not installed"):
        L.recheck({"id": "made:" + RID, "_session": SID})


def test_routes_are_registered_and_the_recheck_is_not_public() -> None:
    assert set(L.GET_ROUTES) == {"made/lineage"} and set(L.POST_ROUTES) == {"made/lean-recheck"}
    assert "made/lean-recheck" not in server.PUBLIC_POST  # like runner/start: a CPU job, not on the public site


def test_recheck_needs_a_session_and_is_rate_limited_per_session(made, monkeypatch) -> None:
    lean_ok(monkeypatch)
    with pytest.raises(ValueError, match="no session"):
        L.recheck({"id": "made:" + RID})
    for _ in range(world_api.RATE_PER_MIN):
        assert L.recheck({"id": "made:" + RID, "_session": SID})["status"] == "pass"
    with pytest.raises(ValueError, match="too many requests"):
        L.recheck({"id": "made:" + RID, "_session": SID})
    assert L.recheck({"id": "made:" + RID, "_session": "s-othersession02"})["status"] == "pass"  # per session


def test_recheck_is_refused_while_a_run_or_a_create_job_holds_the_lock(made, monkeypatch) -> None:
    import os

    lean_ok(monkeypatch)
    runner.RUNS.mkdir(parents=True, exist_ok=True)
    runner.LOCK.write_text(json.dumps({"run": "20261210T000000Z", "pid": os.getpid(), "started": "x"}))
    r = L.recheck({"id": "made:" + RID, "_session": SID})
    assert r["busy"] and "already in progress" in r["why"]
    runner.LOCK.unlink()
    create.JOBS.mkdir(parents=True, exist_ok=True)
    create.LOCK.write_text(json.dumps({"job": "20261210T000000Z", "pid": os.getppid(), "started": "x"}))  # a live process
    r = L.recheck({"id": "made:" + RID, "_session": SID})
    assert r["busy"] and "being created" in r["why"]
    create.LOCK.unlink()
    monkeypatch.setattr(runner, "docker_containers", lambda: ["harbor-trial"])
    assert L.recheck({"id": "made:" + RID, "_session": SID})["busy"]  # a Docker job counts as a running job
    monkeypatch.setattr(runner, "docker_containers", lambda: None)
    assert L.recheck({"id": "made:" + RID, "_session": SID})["status"] == "pass"  # Docker down: Lean still runs


def test_recheck_holds_the_job_lock_while_it_runs_and_always_releases_it(made, monkeypatch) -> None:
    seen = {}

    def check(src, module, man):
        seen["runner"] = runner.busy_reason()
        seen["create"] = create.busy_reason()
        return ok_check(src, module, man)

    lean_ok(monkeypatch, check)
    assert L.recheck({"id": "made:" + RID, "_session": SID})["status"] == "pass"
    assert "lean-recheck" in seen["runner"] and "Lean re-check" in seen["create"]
    assert not runner.LOCK.exists() and runner.busy_reason() is None and create.busy_reason() is None

    def boom(src, module, man):
        raise RuntimeError("lean crashed")

    lean_ok(monkeypatch, boom)
    with pytest.raises(RuntimeError):
        L.recheck({"id": "made:" + RID, "_session": SID})
    assert not runner.LOCK.exists()  # released on failure too
