"""v1.9 Stage 8: the creation routes (block 1), their lock and guards, and block 2's build of a page-made spec."""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from repoforge.ui import create, product_api, runner

ROOT = Path(__file__).resolve().parents[2]
FAKE = ROOT / "tests" / "fixtures" / "v19ui" / "fake_factory.py"


@pytest.fixture()
def jobs(tmp_path, monkeypatch):
    runs = tmp_path / "runs"
    runs.mkdir()
    monkeypatch.setattr(create, "JOBS", tmp_path / "jobs")
    monkeypatch.setattr(create, "LOCK", tmp_path / "jobs" / ".lock")
    monkeypatch.setattr(create, "RUNS", runs)
    monkeypatch.setattr(create.Jobs, "_jobs", {})
    monkeypatch.setattr(runner, "MADE_RUNS", runs)
    monkeypatch.setattr(runner, "RUNS", tmp_path / "ui-runs")
    monkeypatch.setattr(runner, "LOCK", tmp_path / "ui-runs" / ".lock")
    monkeypatch.setattr(runner, "docker_containers", lambda: [])
    monkeypatch.setattr(runner.RunStore, "_runs", {})

    def mode(m: str) -> None:
        monkeypatch.setattr(create, "COMMAND_PREFIX", [sys.executable, str(FAKE), str(runs), m])
    mode("ready")
    return runs, mode


def wait(job: create.Job, seconds: float = 30) -> None:
    end = time.monotonic() + seconds
    while job.status in ("starting", "running") and time.monotonic() < end:
        time.sleep(0.05)
    assert job.status not in ("starting", "running")


def test_registry_and_command() -> None:
    names = [r["name"] for r in create.repos()]
    assert names == ["click", "zod", "jsoncpp"]
    by = {r["name"]: r for r in create.repos()}
    assert by["click"]["create"] and by["click"]["build"] and len(by["click"]["pin"]) == 40
    assert not by["jsoncpp"]["create"] and by["jsoncpp"]["status"] == "not supported yet"
    cmd = create.command("click", "code", "ui-20261209T010203Z")
    assert cmd == ["repoforge", "factory", "run", "--repo", "click", "--no-model", "--ideas", "1", "--run-id",
                   "ui-20261209T010203Z", "--through", "portfolio"]
    assert "--chooser" in create.command("click", "model", "ui-20261209T010203Z")
    with pytest.raises(ValueError):
        create.command("click", "code", "ui-../../x")


def test_inputs_are_fixed_lists_only(jobs) -> None:
    with pytest.raises(ValueError):
        create.start({"repo": "click", "chooser": "code", "prompt": "free text"})
    with pytest.raises(ValueError):
        create.start({"repo": "click", "chooser": "anything"})
    with pytest.raises(ValueError):
        create.start({"repo": "jsoncpp", "chooser": "code"})  # not supported yet
    with pytest.raises(ValueError):
        create.start({"repo": "nope", "chooser": "code"})


def test_a_job_ends_at_a_ready_spec_with_its_gates(jobs) -> None:
    runs, _ = jobs
    r = create.start({"repo": "click", "chooser": "code"})
    job = create.Jobs.get(r["job"])
    assert r["command"].endswith("--ideas 1 --run-id " + job.run_id + " --through portfolio") and r["cancel_key"]
    wait(job)
    assert job.status == "done", job.events[-3:]
    v = job.view
    assert v["headline"] == "new spec ready: fixturemode-keep-default"
    assert [g["verdict"] for g in v["gates"]] == ["passed"] * 5
    assert v["gap"]["peers"] == ["javascript:commander-js"] and v["instruction"] and v["answers"]
    types = [e["type"] for e in job.events]
    assert types[0] == "start" and "step" in types and "trial" in types and types[-1] == "end"
    assert not create.LOCK.exists()  # released
    made = create.made_runs()
    assert [m["task"] for m in made] == ["fixturemode-keep-default"] and made[0]["counted"] is False
    assert product_api.made_entries()[0]["group"] == "made"


def test_one_job_at_a_time_and_cancel_only_with_its_key(jobs) -> None:
    _, mode = jobs
    mode("hang")
    r = create.start({"repo": "click", "chooser": "code"})
    job = create.Jobs.get(r["job"])
    time.sleep(1.1)  # a second start in the same second would be refused anyway
    busy = create.start({"repo": "click", "chooser": "code"})
    assert busy["busy"] and busy["active"]["job"] == r["job"]
    with pytest.raises(ValueError):
        create.cancel({"job": r["job"], "cancel_key": "someone else"})
    assert create.cancel({"job": r["job"], "cancel_key": r["cancel_key"]})["cancelled"]
    wait(job)
    assert job.status == "cancelled" and not create.LOCK.exists()


def test_a_missing_endpoint_is_said_plainly(jobs) -> None:
    _, mode = jobs
    mode("endpoint")
    r = create.start({"repo": "click", "chooser": "model"})
    job = create.Jobs.get(r["job"])
    wait(job)
    assert job.status == "endpoint-unavailable" and job.exit == 6
    assert "code chooser" in job.events[-1]["message"] and job.view is None


def test_time_limit(jobs, monkeypatch) -> None:
    _, mode = jobs
    mode("hang")
    monkeypatch.setattr(create, "MAX_JOB_SECONDS", 0)
    r = create.start({"repo": "click", "chooser": "code"})
    job = create.Jobs.get(r["job"])
    wait(job)
    assert job.status == "cancelled" and any("time limit" in e.get("line", "") for e in job.events)


def test_gate_rows_stop_at_the_failing_gate() -> None:
    rows = create.gate_rows({"status": "distinct", "findings": ["too close to max-uses"]})
    assert [r["verdict"] for r in rows] == ["passed", "passed", "passed", "stopped", "not reached"]
    assert rows[3]["reason"] == "too close to max-uses"
    assert create.gate_rows({"status": "lean", "findings": []})[4]["verdict"] == "stopped"


def test_block_2_builds_a_page_made_spec_quick_by_default(jobs, monkeypatch) -> None:
    runs, _ = jobs
    r = create.start({"repo": "click", "chooser": "code"})
    wait(create.Jobs.get(r["job"]))
    made = create.made_runs()[0]
    monkeypatch.setattr(runner, "FACTORY_PREFIX", [sys.executable, str(FAKE), str(runs), "build"])
    monkeypatch.setattr(runner, "_watch", lambda run: None)
    with pytest.raises(ValueError):
        runner.start({"id": made["id"], "kind": "oracle"})  # quick or full only
    out = runner.start({"id": made["id"], "kind": "quick"})
    assert out["command"] == f"repoforge factory run --repo click --run-id {made['run_id']}"
    run = runner.RunStore.get(out["run"])
    end = time.monotonic() + 30
    while run.status in ("starting", "running") and time.monotonic() < end:
        time.sleep(0.05)
    assert run.status == "done" and run.view["verdict"] == "QUICK_OK" and run.view["counted"] is False
    assert json.loads((runs / made["run_id"] / "run.json").read_text())["validate"] == "quick"
    with pytest.raises(ValueError):
        runner.start({"id": made["id"], "kind": "quick"})  # built once


def test_the_new_routes_need_the_token_and_only_two_are_added(tmp_path) -> None:
    from tests.unit._uiserver import running

    assert set(create.POST_ROUTES) == {"create/start", "create/cancel"}
    assert set(runner.POST_ROUTES) == {"runner/start", "runner/cancel"}
    with running(tmp_path / "traces", rebuild=True, sessions_dir=tmp_path / "s", data_dir=tmp_path / "d") as srv:
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        req = urllib.request.Request(base + "/api/create/start", data=b'{"repo": "click", "chooser": "code"}',
                                     headers={"Content-Type": "application/json", "Origin": base}, method="POST")
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(req, timeout=10)
        assert e.value.code == 403
        e.value.close()
        with urllib.request.urlopen(base + "/api/create/state", timeout=30) as r:
            st = json.loads(r.read())
        assert [x["name"] for x in st["repos"]] == ["click", "zod", "jsoncpp"] and st["gates"][-1] == "certified"


def test_start_live_run_uses_the_allowed_route() -> None:
    js = (ROOT / "src/repoforge/ui/static/factory.js").read_text(encoding="utf-8")
    body = js[js.index("async function viewFactoryRun"):js.index("const RUN_FLOW_LABEL")]
    assert 'post("runner/start"' in body and "debug/create" not in body and "debug/control" not in body
    html = (ROOT / "src/repoforge/ui/static/index.html").read_text(encoding="utf-8")
    assert 'src="static/create.js"' in html


def test_time_limit_holds_for_a_silent_job(jobs, monkeypatch) -> None:
    _, mode = jobs
    mode("silent")
    monkeypatch.setattr(create, "MAX_JOB_SECONDS", 1)
    r = create.start({"repo": "click", "chooser": "code"})
    job = create.Jobs.get(r["job"])
    wait(job)
    assert job.status == "cancelled" and not create.LOCK.exists()


def test_runner_finds_repoforge_beside_python_when_not_on_path(monkeypatch):
    """The block 2 build of a made spec starts `repoforge` even when the server's PATH lacks the venv (Stage 8 bug)."""
    import shutil
    import sys
    from pathlib import Path

    from repoforge.ui import runner

    monkeypatch.setattr(shutil, "which", lambda _n: None)
    got = runner.resolve("repoforge")
    beside = Path(sys.executable).with_name("repoforge.exe" if sys.platform == "win32" else "repoforge")
    assert got == (str(beside) if beside.is_file() else "repoforge")
    assert runner.resolve("harbor") == "harbor"


def test_page_made_runs_see_the_committed_v19_tasks():
    """A page-made run (ui-) never re-creates an accepted v1.9 task (found by the real UI check: it re-made
    datafilename-config-key-config-section); counted runs keep their inputs, so earlier replays stay valid."""
    from repoforge.intent import setb, skip
    from repoforge.irloop import common as K

    v19 = skip.committed_v19(K.repo_conf("click"))
    assert v19, "examples/v19 has provenance files"
    page = {t["pid"] for t in setb.previous_tasks("ui-20990101T000000Z", "click")}
    assert {t["pid"] for t in v19} <= page
    assert any(t["rules"] == ["config-key", "config-section", "extensions"] for t in v19)


def test_factory_run_continues_an_existing_run_without_chooser_flags(monkeypatch, tmp_path):
    """Block 2 runs `factory run --repo click --run-id ui-...`: an existing factory run continues with its saved
    settings (found by the real UI check: it fell into the older intent path and crashed)."""
    from typer.testing import CliRunner

    from repoforge.cli import app
    from repoforge.intent import setb

    (tmp_path / "ui-x").mkdir()
    (tmp_path / "ui-x" / "run.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(setb, "run_dir", lambda rid, replay=False: tmp_path / rid)
    seen = {}

    def fake_run(repo, ideas, rid, **kw):
        seen.update(repo=repo, rid=rid, **kw)
        return {"complete": True}

    monkeypatch.setattr(setb, "run", fake_run)
    res = CliRunner().invoke(app, ["factory", "run", "--repo", "click", "--run-id", "ui-x"])
    assert res.exit_code == 0, res.output
    assert seen["rid"] == "ui-x" and seen["replay"] is False


def test_a_crashed_made_build_is_an_error_not_done(jobs, monkeypatch) -> None:
    """Found by the real UI check: a build that crashed before writing its record was shown as "done"."""
    runs, _ = jobs
    r = create.start({"repo": "click", "chooser": "code"})
    wait(create.Jobs.get(r["job"]))
    made = create.made_runs()[0]
    monkeypatch.setattr(runner, "FACTORY_PREFIX", [sys.executable, str(FAKE), str(runs), "crash"])
    monkeypatch.setattr(runner, "_watch", lambda run: None)
    run = runner.RunStore.get(runner.start({"id": made["id"], "kind": "quick"})["run"])
    end = time.monotonic() + 30
    while run.status in ("starting", "running") and time.monotonic() < end:
        time.sleep(0.05)
    assert run.status == "error" and run.view is None and run.exit == 1


def test_cheap_gate_stops_do_not_use_up_the_code_choosers_tries(monkeypatch) -> None:
    """Found by the real UI check: with v1.9's tasks committed, the 4 best-ranked choices were structural twins or dead
    rules, stopped before any test or Lean work, and the page's one idea ended with no candidate."""
    from repoforge.intent import chooser as CH
    from repoforge.intent import setb

    statuses = ["distinct", "valid", "distinct", "valid", "distinct", "lean", "ready", "ready"]
    choices = [{"gap": "g", "target": "t", "rules": [{"rule": f"r{i}"}]} for i in range(len(statuses))]
    monkeypatch.setattr(CH, "ranked", lambda *a: choices)
    fac = setb.Factory.__new__(setb.Factory)
    fac.taken, fac.menu, fac.gaps, fac.log = [], {}, [], lambda *a, **k: None
    fac.model = {"coverage": {"counted_cells": []}}
    seen = []

    def evaluate(pid, choice, who):
        i = choices.index(choice)
        seen.append(i)
        return {"status": statuses[i], "findings": []}

    fac.evaluate = evaluate
    trail: list = []
    rec = fac.heuristic_trials("p-01", trail, [])
    assert rec["status"] == "ready" and seen == [0, 1, 2, 3, 4, 5, 6]
    monkeypatch.setattr(setb, "HEURISTIC_TRIES", 1)
    rec = fac.heuristic_trials("p-02", [], [])
    assert rec is None  # the one expensive stop (lean) used the only try; the cheap ones did not count


def test_a_failed_run_shows_its_stop_reason_without_paths(jobs) -> None:
    _, mode = jobs
    mode("traceback")
    job = create.Jobs.get(create.start({"repo": "click", "chooser": "code"})["job"])
    wait(job)
    end = [e for e in job.events if e["type"] == "end"][-1]
    assert job.status == "error"
    assert end["message"] == "stopped: KeyError: 'config_lookup' (raised in brief.py) (exit code 1)"
    assert "/home/" not in end["message"] and "Users" not in end["message"]
    js = (ROOT / "src" / "repoforge" / "ui" / "static" / "create.js").read_text(encoding="utf-8")
    assert 'id: "create-error" }, `${e.status}: ${e.message || ""}`' in js


def test_a_failed_run_with_no_error_line_still_names_its_exit_code(jobs) -> None:
    _, mode = jobs
    mode("crash")  # prints a TypeError line: that is the reason
    job = create.Jobs.get(create.start({"repo": "click", "chooser": "code"})["job"])
    wait(job)
    assert [e for e in job.events if e["type"] == "end"][-1]["message"].startswith("stopped: TypeError: run() got")
    assert create.stop_reason(["  ui-x-01 heuristic 0: ready", "done"]) is None
