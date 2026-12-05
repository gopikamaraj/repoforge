"""Every pipeline is debuggable: run a minimal input end to end through its real entry point (a subprocess, capture
on, as a person runs it), then `repoforge sessions verify` the session: every step captured, re-runnable from its
checkpoint, reproducible (code steps: same bytes; model and Docker steps: same verdict).

Model calls come from recorded responses through the gate in test mode (``REPOFORGE_GATE=recorded:<drafts run>``),
so no GPU is needed. Fixtures that need the target checkout (``workspace/``) skip without it; Docker-marked ones run
only when Docker is free (``-m docker``). docs/debugger/COVERAGE.md lists the pipelines without a fixture here.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from repoforge.stepper import verify as V
from repoforge.stepper.store import SessionStore, list_sessions

ROOT = Path(__file__).resolve().parents[2]
WS = ROOT / "workspace"
PY = sys.executable
needs_ws = pytest.mark.skipif(not (WS / "click-pin").is_dir() or not (WS / "click-full").is_dir(),
                              reason="needs the target checkouts in workspace/")


def _run(args: list[str], sessions: Path, tmp: Path, env: dict[str, str] | None = None, timeout: int = 1800) -> str:
    e = {**os.environ, "REPOFORGE_SESSIONS_DIR": str(sessions), "PYTHONIOENCODING": "utf-8", **(env or {})}
    e.pop("REPOFORGE_CAPTURE", None)
    p = subprocess.run([PY, *args], cwd=ROOT, env=e, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout)
    assert p.returncode == 0, p.stdout[-2000:] + p.stderr[-3000:]
    metas = list_sessions(sessions)
    assert metas, "no session was written"
    return metas[0]["sid"]


def _verify(sessions: Path, tmp: Path, sid: str, *, docker: str = "no") -> dict:
    rep = V.verify({"root": sessions, "data_dir": tmp / "data", "trace_dir": None, "env_file": None}, sid,
                   docker=docker)
    s = rep["summary"]
    assert s["steps"] >= 1
    assert s["captured"] == s["steps"], [(r["checkpoint"], r["missing"]) for r in rep["steps"] if r["missing"]]
    for r in rep["steps"]:
        if str(r["rerunnable"]).startswith("not checked"):
            continue
        assert r["rerunnable"] == "yes", (r["checkpoint"], r.get("why"))
        if r["kind"] == "code":
            assert str(r["reproducible"]).startswith("yes"), (r["checkpoint"], r.get("comparison"))
        else:
            assert str(r["reproducible"]).startswith("same verdict"), (r["checkpoint"], r.get("comparison"))
    return rep


@pytest.fixture()
def sessions(tmp_path: Path) -> Path:
    return tmp_path / "sessions"


def test_report_script(sessions: Path, tmp_path: Path) -> None:
    """Phase 0 report (stage3_table): reads evidence, prints a table; the printed table is the output."""
    sid = _run(["scripts/research/stage3_table.py"], sessions, tmp_path)
    rep = _verify(sessions, tmp_path, sid)
    row = rep["steps"][0]
    assert row["counts"]["reads"] >= 2 and row["comparison"]["state"]["output:stdout"] == "same"


def test_repo_snapshot(sessions: Path, tmp_path: Path, sample_repo) -> None:  # noqa: ANN001
    """Step 1: repo snapshot (git commands captured)."""
    sid = _run(["-m", "repoforge.cli", "--data-dir", str(tmp_path / "data"), "repo", "snapshot", "--path",
                str(sample_repo.root)], sessions, tmp_path)
    rep = _verify(sessions, tmp_path, sid)
    assert rep["steps"][0]["counts"]["commands"] >= 1


def test_planner(sessions: Path, tmp_path: Path) -> None:
    """The planner alone (factory plan): every cell's score, the tie-break and the choice are a decision."""
    out = tmp_path / "plan.json"
    sid = _run(["-m", "repoforge.cli", "factory", "plan", "--adapter", "click", "--count", "3", "--seed", "7",
                "--out", str(out)], sessions, tmp_path)
    tree = SessionStore(sid, sessions).capture("001-run")
    kinds = [e.get("kind") for e in V.events(tree, "decision")]
    assert kinds.count("plan.cell") == 3
    _verify(sessions, tmp_path, sid)


@needs_ws
def test_study(sessions: Path, tmp_path: Path) -> None:
    """Study: API extraction, test-to-module map and areas, from git show at the pin."""
    sid = _run(["-m", "repoforge.cli", "repo", "study", "--clone", str(WS / "click-full"), "--adapter", "click",
                "--out", str(tmp_path / "study.json")], sessions, tmp_path)
    tree = SessionStore(sid, sessions).capture("001-run")
    assert {"study.api", "study.test_map", "study.areas"} <= {e.get("type") for e in tree["events"]}
    _verify(sessions, tmp_path, sid)


@needs_ws
def test_variation_duplicate_check(sessions: Path, tmp_path: Path) -> None:
    """Variety / duplicate check: every pair's overlap per measure."""
    sid = _run(["-m", "repoforge.cli", "variation", "report", "--contracts", "contracts/click", "--clone",
                str(WS / "click-full"), "--out", str(tmp_path / "variation.md")], sessions, tmp_path)
    tree = SessionStore(sid, sessions).capture("001-run")
    assert [e for e in V.events(tree, "decision") if e["kind"] == "variety.overlap"]
    _verify(sessions, tmp_path, sid)


@needs_ws
def test_synthesis_hole_search(sessions: Path, tmp_path: Path) -> None:
    """Phase 0 synthesis (synth_one): binding lookup, every search try with its oracle result, the holes."""
    sid = _run(["scripts/research/synth_one.py", "specs/click/new-p1/env-presence.ir.yaml", str(tmp_path / "out")],
               sessions, tmp_path)
    tree = SessionStore(sid, sessions).capture("001-run")
    kinds = {e.get("kind") for e in V.events(tree, "decision")}
    assert {"code.bindings", "code.holes"} <= kinds
    _verify(sessions, tmp_path, sid)


@pytest.mark.docker
@needs_ws
def test_spec_compiled_pipeline(sessions: Path, tmp_path: Path) -> None:
    """Phase 0-3 spec-compiled pipeline (its own flow): spec .. contract, each step re-run from its checkpoint."""
    sid = _run(["scripts/research/pipeline.py", "specs/click/new-p1/env-presence.ir.yaml", "--no-contract"], sessions,
               tmp_path, env={"RESEARCH_EVIDENCE_ROOT": str(tmp_path / "ev")}, timeout=3600)
    rep = _verify(sessions, tmp_path, sid, docker="yes")
    assert {r["step"] for r in rep["steps"]} >= {"spec", "reference", "cases", "tests", "sanity", "mutants"}


@pytest.mark.docker
@needs_ws
def test_commit_replay(sessions: Path, tmp_path: Path) -> None:
    """Phase 1 commit replay: faithful, fail-to-pass and complete sections, each with per-test results."""
    spec = sorted((ROOT / "specs" / "click" / "replay").glob("*.ir.yaml"))[0]
    sid = _run(["scripts/research/replay.py", str(spec), "--out", str(tmp_path / "replay")], sessions, tmp_path,
               timeout=3600)
    _verify(sessions, tmp_path, sid, docker="yes")


P3_FIXTURE = ROOT / "tests" / "fixtures" / "capture" / "p3-drafts"


@pytest.mark.skipif(not P3_FIXTURE.is_dir(), reason="needs the recorded Phase 3 calls (tests/fixtures/capture)")
@needs_ws
def test_phase3_model_written_reference(sessions: Path, tmp_path: Path) -> None:
    """Phase 3 model rung (p3_repro), every call answered from recorded responses through the gate in test mode."""
    meta = json.loads((P3_FIXTURE / "fixture.json").read_text(encoding="utf-8"))
    env = {"REPOFORGE_GATE": "recorded:" + str(P3_FIXTURE / meta["run"]),
           "RESEARCH_P3_EVIDENCE": str(tmp_path / "p3ev"), "RESEARCH_P3_DRAFTS": str(tmp_path / "p3drafts")}
    sid = _run(["scripts/research/p3_repro.py", str(tmp_path / "repro.json"), meta["spec"]], sessions, tmp_path,
               env=env)
    tree = SessionStore(sid, sessions).capture("001-run")
    calls = V.events(tree, "model_call")
    assert calls and all(c["status"] == "ok" for c in calls)
    assert all(c["sent"] is False and "recorded" in c["cost_basis"] for c in calls)  # answered by the gate
    rounds = [e for n in V.walk(tree) for e in n["events"] if e.get("type") == "model.round"]
    assert rounds
    _verify(sessions, tmp_path, sid)


LF = ROOT.parent / "repoforge-localflow"
LF_RUN = LF / "drafts" / "20261126T132954Z-generate-079ead"


@pytest.mark.skipif(not (LF_RUN / "a11" / "attempt.json").is_file() or not (LF / "workspace" / "click").is_dir(),
                    reason="needs Step 3c's recorded run in ../repoforge-localflow (read only)")
def test_local_flow_attempt(tmp_path: Path) -> None:
    """Step 3b/3c local flow, one attempt (a11 of Step 3c's counted run: every idea stops at C1, no Docker), in test
    mode from its recorded calls; then every step re-run from its checkpoint from the session's own capture."""
    import shutil

    from repoforge.stepper.session import Session

    sessions = tmp_path / "sessions"
    roots = tmp_path / "contracts"
    shutil.copytree(LF / "workspace" / "measure-contracts", roots)  # the contracts as they were when a11 ran
    earlier = []
    for a in sorted(LF_RUN.glob("a[0-9]*")):
        if a.name >= "a11":
            break
        tid = json.loads((a / "attempt.json").read_text(encoding="utf-8")).get("task_id")
        if tid:
            earlier.append(tid)
    app = {"root": sessions, "data_dir": tmp_path / "data", "trace_dir": None, "env_file": None}
    opts = {"gate_mode": "recorded", "recorded_attempt": {"run_dir": LF_RUN.as_posix(), "attempt": "a11"},
            "seed": 5, "tuning": "all", "idea_candidates": 8, "extra_existing_ids": earlier,
            "clone": (LF / "workspace" / "click").as_posix(), "contract_roots": [roots.as_posix()],
            "examples_root": (LF / "drafts").as_posix()}
    brief = json.loads((LF_RUN / "a11" / "brief.json").read_text(encoding="utf-8"))
    s = Session.create(app, "localflow", {"kind": "trace", "brief": brief, "attempt_id": "a11"}, options=opts)
    s.start("breakpoint")
    s.wait(3600)
    v = s.view()
    assert v["status"] == "ended", v["message"]
    rec = json.loads((LF_RUN / "a11" / "attempt.json").read_text(encoding="utf-8"))
    verdict = [t for t in v["timeline"] if t["step"] == "verdict"][-1]
    assert verdict["status"] == "fail" and rec["verdict"] == "REJECTED"
    assert [c for c in s.gate.history] and all((s.gate.load(c) or {}).get("state") == "done" for c in s.gate.history)
    rep = _verify(sessions, tmp_path, s.sid)
    kinds = {r["kind"] for r in rep["steps"]}
    assert "model" in kinds and rep["summary"]["rerunnable"] == rep["summary"]["steps"]
