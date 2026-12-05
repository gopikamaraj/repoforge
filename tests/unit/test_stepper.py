"""The step debugger's core: codec, engine (batch and checkpointed), model gate, session controls, UI security."""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel

from repoforge.stepper import codec, gate
from repoforge.stepper.core import Ctx, Engine, Flow, Step, StepResult, StopFlow
from repoforge.stepper.store import SessionStore


# -- codec ----------------------------------------------------------------------------------------

class _M(BaseModel):
    name: str
    items: list[int] = []


@dataclass
class _D:
    a: int
    b: tuple[str, ...] = ()
    c: dict[str, Any] = field(default_factory=dict)
    m: _M | None = None


def test_codec_round_trips_every_kind_of_state_value(tmp_path: Path) -> None:
    from repoforge.generation.edits import Tree

    values = [None, 3, "x", b"patch\n", b"\xff\x00", Path("a/b.txt"), (1, "two"), {1, 2}, frozenset({"z"}),
              {("a", "b"): 1}, {"$weird": 1}, _M(name="n", items=[1]), _D(1, ("x",), {"k": [1, 2]}, _M(name="m")),
              Tree(tmp_path, {"src/x.py": "print(1)\n"}), [{"nested": (b"b", Path("p"))}]]
    for v in values:
        assert codec.roundtrips(v), v
        back = codec.decode(json.loads(codec.dumps(v)))
        if not isinstance(v, Tree):
            assert back == v
    assert codec.encode(b"text") == {"$bytes": "text"}  # readable in the debug view


def test_codec_refuses_what_it_cannot_store() -> None:
    with pytest.raises(codec.CodecError):
        codec.encode(threading.Lock())


# -- engine ---------------------------------------------------------------------------------------

class Boom(Exception):
    pass


def _flow(trace: list[str]) -> Flow:
    def mk(sid: str, *, fail: bool = False, stop: int | None = None, boom: bool = False):
        def run(ctx: Ctx) -> StepResult:
            trace.append(sid)
            ctx.state[f"out_{sid}"] = ctx.state.get("x", 0) + len(trace)
            if boom:
                raise Boom(sid)
            if stop is not None:
                raise StopFlow(stop, "stopped")
            return StepResult("fail" if fail else "pass", "public_case_fail" if fail else None)
        return run

    return Flow(id="toy", name="toy", steps=[
        Step("a", "A", "spec", ("x",), ("out_a",), mk("a")),
        Step("b", "B", "code", ("out_a", "x"), ("out_b",), mk("b", fail=True)),
        Step("c", "C", "tests", ("out_b", "x"), ("out_c",), mk("c")),
        Step("z", "Z", "validate", ("x",), ("out_z",), mk("z"), finally_=True),
    ], on_fail=lambda s, r, st: "c" if s.id == "b" else None)


def test_engine_routes_failures_and_runs_the_finally_step() -> None:
    trace: list[str] = []
    state = {"x": 10}
    assert Engine(_flow(trace), state).run_batch() == 0
    assert trace == ["a", "b", "c", "z"]
    assert state["out_z"] == 14


def test_batch_exceptions_propagate_after_the_finally_step() -> None:
    trace: list[str] = []
    f = _flow(trace)
    f.steps[1] = Step("b", "B", "code", (), (), lambda ctx: (_ for _ in ()).throw(Boom("b")))
    with pytest.raises(Boom):
        Engine(f, {"x": 0}).run_batch()
    assert trace == ["a", "z"]


def test_stopflow_sets_the_exit_code() -> None:
    f = Flow(id="t", name="t", steps=[Step("a", "A", "spec", (), (), lambda ctx: (_ for _ in ()).throw(StopFlow(1))),
                                      Step("b", "B", "code", (), (), lambda ctx: StepResult())])
    assert Engine(f, {}).run_batch() == 1


def test_sessions_enforce_declared_reads_and_writes(tmp_path: Path) -> None:
    f = Flow(id="t", name="t", steps=[Step("a", "A", "spec", (), ("y",), lambda ctx: ctx.state.__setitem__("z", 1))])
    eng = Engine(f, {}, store=SessionStore("s1", tmp_path))
    ex = eng.step()
    assert ex.status == "error" and "does not declare" in (ex.reason_text or "")
    assert eng.position == "a"  # an unhandled error keeps the session on the step


def test_checkpoints_restore_state_by_content_hash(tmp_path: Path) -> None:
    trace: list[str] = []
    store = SessionStore("s2", tmp_path)
    eng = Engine(_flow(trace), {"x": 5}, store=store)
    store.initial(eng.state, "a")
    eng.step()
    eng.step()
    cps = store.checkpoints()
    assert [c["name"] for c in cps] == ["000-start", "001-a", "002-b"]
    st = store.load_state("001-a")
    assert st == {"x": 5, "out_a": 6}
    assert cps[2]["next"] == "c" and cps[2]["result"]["status"] == "fail"


# -- gate -----------------------------------------------------------------------------------------

class _Backend:
    name, paid, timeout_s, model, num_ctx = "ollama", False, 1.0, "m", 4096

    def __init__(self) -> None:
        self.sent: list[Any] = []

    def complete(self, req: Any, *, seed: int) -> Any:
        from repoforge.drafting.base import Completion

        self.sent.append((req, seed))
        return Completion(text='{"ok": true}', backend="ollama", model_requested="m", model_reported="m",
                          tokens_in=1, tokens_out=1, seconds=0.0)


def _req(**kw: Any) -> Any:
    from repoforge.drafting.base import DraftRequest

    return DraftRequest(role="C1-api", system="sys", prompt="user", inputs={}, **kw)


def test_without_a_gate_the_backend_answers_directly() -> None:
    b = _Backend()
    assert gate.complete(b, _req(), seed=7).text == '{"ok": true}'
    assert b.sent[0][1] == 7


def _decide_when_pending(g: gate.Gate, action: str, **data: Any) -> threading.Thread:
    def run() -> None:
        for _ in range(200):
            p = g.pending
            if p is not None and p.state == "pending":
                g.decide(p.id, action, **data)
                return
            time.sleep(0.02)
    t = threading.Thread(target=run, daemon=True)
    t.start()
    return t


def test_gate_pauses_then_sends_live_edited_pasted_or_cancels(tmp_path: Path) -> None:
    b = _Backend()
    g = gate.Gate(tmp_path)
    tok = gate.install(g)
    try:
        t = _decide_when_pending(g, "live")
        assert gate.complete(b, _req(), seed=1, attempt_id="a01", n=1).text == '{"ok": true}'
        t.join()
        t = _decide_when_pending(g, "edit", prompt="edited", params={"temperature": "0.3", "seed": "99"})
        gate.complete(b, _req(candidate=2), seed=1, attempt_id="a01", n=2)
        t.join()
        req, seed = b.sent[-1]
        assert (req.prompt, req.temperature, seed, req.candidate) == ("edited", 0.3, 99, 0)
        t = _decide_when_pending(g, "paste", text='{"pasted": 1}')
        assert gate.complete(b, _req(), seed=1, attempt_id="a01", n=3).text == '{"pasted": 1}'
        t.join()
        t = _decide_when_pending(g, "cancel")
        with pytest.raises(gate.GateCancelled):
            gate.complete(b, _req(), seed=1, attempt_id="a01", n=4)
        t.join()
    finally:
        gate.uninstall(tok)
    assert len(b.sent) == 2  # pasted and cancelled calls were never sent
    recs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((tmp_path / "calls").glob("*.json"))]
    assert [r["action"] for r in recs] == ["live", "edit", "paste", "cancel"]
    assert recs[1]["sent"]["prompt"] == "edited"


def test_auto_mode_sends_without_pausing_and_records_the_call(tmp_path: Path) -> None:
    b = _Backend()
    g = gate.Gate(tmp_path, mode="auto")
    tok = gate.install(g)
    try:
        comp = gate.complete(b, _req(), seed=1, attempt_id="a01", n=1)
    finally:
        gate.uninstall(tok)
    assert comp.meta["gate"] == "live" and len(b.sent) == 1


def test_test_mode_replays_recorded_calls_and_stops_where_the_prompt_differs(tmp_path: Path) -> None:
    from repoforge.drafting import http

    sha = gate.prompt_sha("sys", "user")
    recs = [{"status": "infra_error", "prompt_sha256": sha, "error": "timeout", "role": "C1-api", "n": 1},
            {"status": "ok", "prompt_sha256": sha, "raw_response": '{"r": 1}', "tokens_in": 5, "role": "C1-api", "n": 2},
            {"status": "ok", "prompt_sha256": "0" * 64, "raw_response": "{}", "role": "C1-api", "n": 3}]
    it = iter(recs)
    b = _Backend()
    g = gate.Gate(tmp_path, mode="recorded", replay=lambda attempt, role, n, s: next(it, None))
    tok = gate.install(g)
    try:
        with pytest.raises(http.InfraError):
            gate.complete(b, _req(), seed=1, attempt_id="a01", n=1)
        assert gate.complete(b, _req(), seed=1, attempt_id="a01", n=2).text == '{"r": 1}'
        with pytest.raises(gate.NoRecordedResponse, match="diverged"):
            gate.complete(b, _req(), seed=1, attempt_id="a01", n=3)
        with pytest.raises(gate.NoRecordedResponse, match="no recorded"):
            gate.complete(b, _req(), seed=1, attempt_id="a01", n=4)
    finally:
        gate.uninstall(tok)
    assert b.sent == []  # test mode never sends


def test_drafter_records_are_unchanged_when_no_gate_is_installed(tmp_path: Path) -> None:
    from repoforge.drafting.chain import Budget, Drafter
    from repoforge.drafting.redact import Redactor

    out = []
    for i in range(2):
        d = Drafter([_Backend()], tmp_path / f"d{i}", "run", budget=Budget(0, 0), redactor=Redactor({}))
        r = d.call("a01", _req())
        rec = json.loads(r.record_path.read_text(encoding="utf-8"))
        rec.pop("started_at")
        out.append(rec)
    assert out[0] == out[1] and "gate" not in json.dumps(out[0]["meta"])


# -- the flows are the CLI's code path --------------------------------------------------------------

def test_the_cli_entry_points_run_through_the_stepper() -> None:
    from repoforge.drafting.local_flow.flow import LocalFlow
    from repoforge.stepper.flows import localflow, spec_compiled

    assert "run_attempt" in LocalFlow.attempt.__code__.co_names
    mod = spec_compiled.load_pipeline()
    assert "run_pipeline" in mod._main.__code__.co_names
    assert [s.id for s in localflow.STEPS][:4] == ["brief", "A", "B", "idea"]
    assert localflow.FLOW.final() == "verdict"
    for flow in (localflow.FLOW, spec_compiled.FLOW):
        from repoforge.trace.steps import STEPS

        assert all(s.canonical in STEPS for s in flow.steps)


# -- UI security ----------------------------------------------------------------------------------

@pytest.fixture()
def server(tmp_path: Path):
    from tests.unit._uiserver import running

    (tmp_path / "traces").mkdir()
    with running(tmp_path / "traces", rebuild=True, sessions_dir=tmp_path / "sessions",
                 data_dir=tmp_path / "data") as srv:
        yield f"http://127.0.0.1:{srv.server_address[1]}", srv.app.token  # type: ignore[attr-defined]


def _post(url: str, body: dict[str, Any], headers: dict[str, str]) -> int:
    from tests.unit._uiserver import status

    return status(urllib.request.Request(url, data=json.dumps(body).encode(), method="POST", headers=headers))


def test_posts_need_the_page_token_and_the_page_origin(server: tuple[str, str]) -> None:
    base, token = server
    with urllib.request.urlopen(base + "/", timeout=10) as r:
        html = r.read().decode()
    assert f'content="{token}"' in html
    url = base + "/api/debug/option"
    ok = {"Content-Type": "application/json", "X-RepoForge-Token": token, "Origin": base}
    assert _post(url, {}, {**ok, "X-RepoForge-Token": "nope"}) == 403
    assert _post(url, {}, {**ok, "Origin": "http://evil.example"}) == 403
    assert _post(url, {}, {k: v for k, v in ok.items() if k != "Origin"}) == 403
    assert _post(url, {}, {**ok, "Content-Type": "text/plain"}) == 415
    assert _post(url, {"sid": "../../x", "key": "k"}, ok) == 400
    from tests.unit._uiserver import status

    assert status(urllib.request.Request(base + "/api/debug/sessions", headers={"Host": "attacker.example"})) == 421
    with urllib.request.urlopen(base + "/api/debug/sessions", timeout=10) as r:
        assert json.loads(r.read()) == {"sessions": []}


def test_a_refused_post_with_a_large_body_still_gets_its_status(server: tuple[str, str]) -> None:
    """The server reads the body before refusing, so Windows does not reset the connection (WinError 10053)."""
    base, token = server
    url = base + "/api/debug/option"
    pad = {"pad": "x" * 256 * 1024}
    for _ in range(10):
        assert _post(url, pad, {"Content-Type": "application/json", "X-RepoForge-Token": "nope", "Origin": base}) == 403
        assert _post(url, pad, {"Content-Type": "text/plain", "X-RepoForge-Token": token, "Origin": base}) == 415


def test_a_reopened_ended_flow_stays_ended() -> None:
    trace: list[str] = []
    assert Engine(_flow(trace), {}, start=None).done  # a checkpoint whose next step is None: the flow has ended
    assert Engine(_flow(trace), {}).position == "a"


def test_run_page_steps_explain_themselves() -> None:
    """The run page's step tooltips: a flow step's own definition; an entry point's command help or docstring."""
    from repoforge.ui import debug_api

    h = debug_api.step_help("spec_compiled", "cases", {})
    assert h and h["canonical"] == "oracle" and "interpreter" in h["explain"] and h["passes"]
    assert debug_api.step_help("localflow", "C3", {})["model"] is True
    cli = debug_api.step_help("entry", "run", {"kind": "cli", "command": "task validate"})
    assert cli["name"] == "repoforge task validate" and "harbor run" in cli["what"]
    script = debug_api.step_help("entry", "run", {"kind": "script", "path": "scripts/research/replay.py"})
    assert "commit replay" in script["what"].lower()
    assert debug_api.step_help("no-such-flow", "x", {}) is None


def test_a_captured_script_session_opens_in_the_debugger(tmp_path, monkeypatch) -> None:
    """Phase 5 (P5-D18): a script run captured as a session records gate_mode "pass-through"; the debugger's Session
    must open it (it failed with "gate mode must be one of ...")."""
    import json as _json

    from repoforge.stepper import store as store_mod
    from repoforge.stepper.session import Session

    root = tmp_path / "sessions"
    monkeypatch.setenv("REPOFORGE_SESSIONS_DIR", str(root))
    sid = store_mod.new_sid("script-demo")
    st = store_mod.SessionStore(sid, root)
    st.write_meta({"flow": "entry", "kind": "run", "gate_mode": "pass-through", "argv": [], "breakpoints": [],
                   "entry": {"kind": "script", "path": "scripts/demo.py", "slug": "script-demo"}, "stale": []})
    s = Session.open(sid, {"root": root, "data_dir": tmp_path / "data", "trace_dir": None, "env_file": None})
    assert s.gate.mode == "pause" and s.sid == sid  # before P5-D18: ValueError while constructing the gate
    assert _json.loads(_json.dumps(s.meta))["gate_mode"] == "pass-through"  # the record itself is not rewritten


def test_run_env_is_kept_and_restored_for_a_rerun(monkeypatch) -> None:
    """Phase 5 (P5-D19): the run-setting variables are part of an entry session's state; the run step sets them (and
    unsets ones the original run lacked) while it runs, then restores the process's environment."""
    import os

    from repoforge.stepper import entry

    monkeypatch.setenv("RESEARCH_MUTANTS_EV", "docs/research/phase5/evidence")
    monkeypatch.setenv("ADVISOR_COMPILES", "40")
    monkeypatch.setenv("ADVISOR_API_KEY", "x")  # secret-like: never kept
    env = entry.run_env()
    assert env == {"ADVISOR_COMPILES": "40", "RESEARCH_MUTANTS_EV": "docs/research/phase5/evidence"}
    # a later process (the verifier) has other values and one variable the run did not have
    monkeypatch.setenv("RESEARCH_MUTANTS_EV", "elsewhere")
    monkeypatch.delenv("ADVISOR_COMPILES")
    monkeypatch.setenv("ADVISOR_STRICT", "1")
    with entry._with_env(env):
        assert os.environ["RESEARCH_MUTANTS_EV"] == "docs/research/phase5/evidence"
        assert os.environ["ADVISOR_COMPILES"] == "40" and "ADVISOR_STRICT" not in os.environ
    assert os.environ["RESEARCH_MUTANTS_EV"] == "elsewhere" and os.environ["ADVISOR_STRICT"] == "1"
    assert "ADVISOR_COMPILES" not in os.environ
    with entry._with_env(None):  # a session recorded before P5-D19: unchanged
        assert os.environ["RESEARCH_MUTANTS_EV"] == "elsewhere"
