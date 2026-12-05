"""Backfill importers on trimmed copies of real artefacts, and every endpoint of the trace UI's API."""

from __future__ import annotations

import json
import shutil
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from repoforge.trace import importers, index
from repoforge.trace.store import read_events

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "trace"


@pytest.fixture(scope="module")
def traced(tmp_path_factory):
    """Both fixture worktrees imported into one trace root, plus its index."""
    base = tmp_path_factory.mktemp("wt")
    shutil.copytree(FIX / "localflow", base / "lf")
    shutil.copytree(FIX / "research", base / "rs")
    root = base / "traces"
    res = importers.import_flow("localflow", base / "lf", root, base=base, log=lambda _m: None)
    res += importers.import_flow("phase3", base / "rs", root, base=base, log=lambda _m: None)
    res += importers.import_flow("phase0", base / "rs", root, base=base, log=lambda _m: None)
    db = index.rebuild(root)
    return root, db, {r["run_id"]: r for r in res}


def _events(root: Path, run_id: str) -> list[dict]:
    return read_events(root / run_id / "events.jsonl")


def test_localflow_import(traced):
    root, _db, res = traced
    r = res["localflow-20261125T153113Z-generate-0bb11d"]
    assert r["source"] == "backfill" and r["flow"] == "localflow"
    evs = _events(root, r["run_id"])
    units = {e["unit_id"]: e for e in evs if e["type"] == "unit"}
    assert any(u["kind"] == "attempt" for u in units.values())
    ideas = [u for u in units.values() if u["kind"] == "idea"]
    assert ideas and all(u["parent_id"] for u in ideas)
    calls = [e for e in evs if e["type"] == "model_call"]
    records = list((FIX / "localflow").rglob("*-[0-9].json"))
    assert len(calls) == len(records) == 7  # one per drafter record in the fixture
    assert all(c["prompt"] and c["response"] for c in calls)  # full prompt and response linked by hash
    assert {c["step"] for c in calls} >= {"idea", "spec", "oracle", "code", "mutants"}
    val = [e for e in evs if e["type"] == "step" and e["step"] == "validate" and e["substep"] == "verdict"]
    assert val and val[-1]["status"] == "pass"
    # nothing invented: every step carries a known status and, if not passing, a reason code
    for e in evs:
        if e["type"] == "step" and e["status"] in ("fail", "error"):
            assert e["reason_code"]


def test_research_import_links_calls_by_prompt_hash(traced):
    root, _db, res = traced
    rr = res["phase3-02-replay"]
    evs = _events(root, rr["run_id"])
    unit = [e for e in evs if e["type"] == "unit"][0]
    assert unit["kind"] == "commit" and unit["label"].startswith("00393594")
    calls = [e for e in evs if e["type"] == "model_call"]
    assert len(calls) == 4 and {c["unit_id"] for c in calls} == {unit["unit_id"]}
    assert all(c["accepted"] is False and c["reason_code"] == "public_case_fail" for c in calls)
    assert [c["round"] for c in calls] == [1, 2, 3, 4]
    facts = [e for e in evs if e["type"] == "fact" and e["kind"] == "replay"]
    assert facts and facts[0]["data"]["verdict"] == "faithful-only"
    # the call that matches no unit goes to the phase's unlinked-calls run
    orphan = res["phase3-model-calls"]
    assert orphan["counts"]["model_calls"] == 1


def test_pipeline_import_and_harbor(traced):
    root, _db, res = traced
    r = res["phase0-06"]
    evs = _events(root, r["run_id"])
    steps = [e for e in evs if e["type"] == "step"]
    by = {e["step"] for e in steps}
    assert {"spec", "code", "oracle", "tests", "mutants", "instruction", "validate"} <= by
    verdict = [e for e in steps if e["step"] == "validate" and e["substep"] == "verdict"]
    assert verdict and verdict[0]["status"] == "pass"
    mutants = [e for e in evs if e["type"] == "unit" and e["kind"] == "mutant"]
    assert len(mutants) == 9


def test_missing_steps_are_skip_not_recorded(tmp_path):
    wt = tmp_path / "wt"
    shutil.copytree(FIX / "research", wt)
    (wt / "specs").rename(wt / "specs-moved")  # the spec file is gone: must not be invented
    res = importers.import_flow("phase3", wt, tmp_path / "t", base=tmp_path, log=lambda _m: None)
    r = {x["run_id"]: x for x in res}["phase3-02-replay"]
    evs = read_events(tmp_path / "t" / r["run_id"] / "events.jsonl")
    spec = [e for e in evs if e["type"] == "step" and e["step"] == "spec"]
    assert spec[0]["status"] == "skip" and spec[0]["reason_code"] == "not_recorded"
    assert r["completeness"] < 1.0 and r["missing"]


def test_reimport_is_identical(traced, tmp_path):
    _root, db, _res = traced
    base = Path(db).parent.parent
    root2 = tmp_path / "t2"
    importers.import_flow("phase3", base / "rs", root2, base=base, log=lambda _m: None)
    importers.import_flow("phase3", base / "rs", root2, base=base, log=lambda _m: None)  # again: replaces, no dupes
    evs = read_events(root2 / "phase3-02-replay" / "events.jsonl")
    assert sum(1 for e in evs if e["type"] == "model_call") == 4


# -- API ----------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def server(traced):
    from tests.unit._uiserver import running

    root, _db, _res = traced
    with running(root, rebuild=False) as srv:
        yield f"http://127.0.0.1:{srv.server_address[1]}"


def get(url: str) -> tuple[int, dict | str, dict]:
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            body = r.read().decode("utf-8")
            return r.status, (json.loads(body) if "json" in r.headers["Content-Type"] else body), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8"), dict(e.headers)


def test_every_endpoint(server, traced):
    _root, _db, res = traced
    run = "localflow-20261125T153113Z-generate-0bb11d"
    st, meta, hdr = get(server + "/api/meta")
    assert st == 200 and len(meta["steps"]) == 15 and meta["help"]["oracle"]["plain"]
    assert "default-src 'self'" in hdr["Content-Security-Policy"]
    st, runs, _ = get(server + "/api/runs")
    assert st == 200 and {r["run_id"] for r in runs["runs"]} >= {run, "phase3-02-replay", "phase0-06"}
    assert next(r for r in runs["runs"] if r["run_id"] == run)["accepted"] == 1
    st, tr, _ = get(server + f"/api/trace?run={run}")
    assert st == 200 and tr["units"] and tr["units"][0]["cells"]
    unit = next(u for u in tr["units"] if "code" in u["cells"])
    status = unit["cells"]["code"]["status"]
    st, tr2, _ = get(server + f"/api/trace?run={run}&step=code&status={status}")
    assert st == 200 and unit["unit_id"] in {u["unit_id"] for u in tr2["units"]}
    st, tr3, _ = get(server + f"/api/trace?run={run}&step=code&status=skip&reason=leak")
    assert st == 200 and tr3["total"] == 0
    st, cell, _ = get(server + f"/api/cell?unit={unit['unit_id']}&step=code")
    assert st == 200 and cell["events"] and cell["timeline"] and cell["rerun"] and "calls" in cell
    art = None
    for u in tr["units"]:  # the first cell that carries an artefact
        for step in u["cells"]:
            _st, c2, _ = get(server + f"/api/cell?unit={u['unit_id']}&step={step}")
            art = next((a for e in c2["events"] for a in e["artifacts"]), None)
            if art:
                break
        if art:
            break
    assert art is not None
    st, a, _ = get(server + f"/api/artifact?sha={art['sha256']}")
    assert st == 200 and a["text"]
    st, calls, _ = get(server + f"/api/calls?run={run}")
    assert st == 200 and calls["total"] == 7
    st, c, _ = get(server + f"/api/call?id={calls['calls'][0]['call_id']}")
    assert st == 200 and c["prompt"] and c["response"]
    st, tpl, _ = get(server + "/api/templates")
    assert st == 200 and tpl["templates"]
    st, br, _ = get(server + "/api/breaks")
    assert st == 200 and br["funnel"]
    failing = next(f for f in br["funnel"] if f["reasons"])
    st, bu, _ = get(server + f"/api/break_units?step={failing['step']}&reason={failing['reasons'][0][0]}")
    assert st == 200 and bu["units"] and bu["units"][0]["step_id"]
    st, cov, _ = get(server + "/api/coverage")
    assert st == 200 and cov["matrix"] and cov["replays"] and cov["unlock"] is not None
    st, page, _ = get(server + "/")
    assert st == 200 and "<title>RepoForge</title>" in page and "Code Factory" in page
    st, _js, hdr = get(server + "/static/app.js")
    assert st == 200 and hdr["Content-Type"].startswith("text/javascript")


def test_read_only_and_safe_paths(server):
    # trace routes are read-only: a POST without the page's token is refused, PUT is not allowed at all
    from tests.unit._uiserver import status

    assert status(urllib.request.Request(server + "/api/runs", method="POST", data=b"x")) == 403
    assert status(urllib.request.Request(server + "/api/runs", method="PUT", data=b"x")) == 405
    for bad in ("/static/../server.py", "/static/%2e%2e/server.py", "/api/nope", "/api/artifact?sha=../../x"):
        st, _b, _h = get(server + bad)
        assert st in (400, 404) or (st == 200 and "error" in _b)


def test_ui_escapes_data():
    import re

    for name in ("app.js", "debug.js", "product.js", "factory.js", "research.js", "svg.js"):
        js = (Path(__file__).resolve().parents[2] / "src" / "repoforge" / "ui" / "static" / name).read_text(encoding="utf-8")
        code = re.sub(r"^\s*//.*$", "", js, flags=re.M)  # comments may name what the code avoids
        assert not re.search(r"\.innerHTML|\.outerHTML|insertAdjacentHTML|document\.write|\beval\(|new Function", code), name
