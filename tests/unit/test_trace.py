"""The trace library: JSONL round-trip, redaction, content-hash dedupe, the no-op default, identical rebuilds."""

from __future__ import annotations

import sqlite3

import pytest

from repoforge import trace
from repoforge.trace import index, reasons, redact, steps
from repoforge.trace.store import Writer, read_events, run_dirs


@pytest.fixture
def on(tmp_path, monkeypatch):
    monkeypatch.setenv("REPOFORGE_TRACE", "1")
    monkeypatch.setenv("REPOFORGE_TRACE_DIR", str(tmp_path / "traces"))
    return tmp_path / "traces"


def _exercise() -> str:
    with trace.run(flow="phase3", run_id="r1", prompt_doc="P.md", models=["m"]) as r:
        uid = trace.unit("spec", "alpha", grid_cell="feature/x")
        with trace.step("code", unit_id=uid, substep="compile", rung="search") as s:
            s.input("spec: 1\n", kind="ir", name="alpha.ir.yaml")
            s.output("--- a\n+++ b\n", kind="patch", name="reference.diff")
            s.metrics["tries"] = 3
        with trace.step("mutants", unit_id=uid, rung="model") as s:
            s.fail(reason_text="mutant m1 survived")
        trace.model_call(role="patch", model="m", system="sys", prompt="p", response="r", tokens_in=5,
                         tokens_out=2, accepted=False, reason_text="tests failed", round=1)
        trace.fact("replay", "abc", verdict="encodable")
        return r.run_id


def test_noop_by_default(tmp_path, monkeypatch):
    monkeypatch.delenv("REPOFORGE_TRACE", raising=False)
    monkeypatch.setenv("REPOFORGE_TRACE_DIR", str(tmp_path / "traces"))
    assert not trace.enabled()
    with trace.run(flow="phase3") as r:
        assert trace.unit("spec", "x") is None
        with trace.step("code") as s:
            s.input("x")
            s.fail("binding_missing", "y")
        assert trace.model_call(role="r", model=None, system=None, prompt="p", response="q") is None
        assert trace.artifact(b"abc") is None
        assert r.run_id is None
    assert not (tmp_path / "traces").exists()


def test_jsonl_round_trip(on):
    rid = _exercise()
    evs = read_events(on / rid / "events.jsonl")
    types = [e["type"] for e in evs]
    assert types[0] == "run" and types[-1] == "run"
    st = [e for e in evs if e["type"] == "step"]
    assert [s["step"] for s in st] == ["code", "mutants"]
    assert st[0]["status"] == "pass" and st[0]["metrics"] == {"tries": 3}
    assert st[1]["status"] == "fail" and st[1]["reason_code"] == "mutant_survived"
    mc = [e for e in evs if e["type"] == "model_call"][0]
    assert mc["reason_code"] == "public_case_fail"
    for ref in (mc["prompt"], mc["response"], st[0]["outputs"][0]):
        assert (on / "_artifacts" / ref["sha256"]).is_file()


def test_error_inside_step_is_recorded_and_reraised(on):
    with trace.run(flow="phase3", run_id="r2"):
        with pytest.raises(RuntimeError):
            with trace.step("tests"):
                raise RuntimeError("the test module does not collect")
    st = [e for e in read_events(on / "r2" / "events.jsonl") if e["type"] == "step"][0]
    assert st["status"] == "error" and st["reason_code"] == "collection_error"


def test_redaction_on_write(on):
    secret = "see https://abc-def.trycloudflare.com/api and Bearer abcdefghij1234 and api_key=Zx9Zx9Zx9Zx9"
    with trace.run(flow="phase3", run_id="r3") as r:
        ref = trace.artifact(secret, "text")
        trace.unit("spec", "x", note=secret)
        r.update(notes="password: hunter22x")
    text = (on / "_artifacts" / ref["sha256"]).read_text()
    assert "trycloudflare" not in text and "abcdefghij1234" not in text and "Zx9Zx9" not in text
    raw = (on / "r3" / "events.jsonl").read_text()
    assert "trycloudflare" not in raw and "hunter22x" not in raw
    last = read_events(on / "r3" / "events.jsonl")[-1]
    assert last["redactions"] >= 6


def test_redaction_leaves_counters_and_code():
    for s in ('"tokens_in": 9395', "token = ctx.token_normalize_func(token)", "max_tokens: 6000"):
        assert redact.redact_text(s) == (s, 0)


def test_secret_named_files_are_refused(tmp_path):
    w = Writer("r", tmp_path)
    p = tmp_path / ".env"
    p.write_text("X=1")
    with pytest.raises(ValueError):
        w.artifact(p)
    assert redact.secret_named("a/.env.local") and redact.secret_named("creds/credentials.json")
    assert not redact.secret_named("attempt.json")


def test_content_hash_dedupe(tmp_path):
    w = Writer("r", tmp_path)
    a = w.artifact("same bytes", "text")
    b = w.artifact(b"same bytes", "patch")
    assert a["sha256"] == b["sha256"]
    assert len(list((tmp_path / "_artifacts").iterdir())) == 1
    assert sum(1 for e in read_events(w.path) if e["type"] == "artifact") == 1


def test_index_rebuilds_identically(on):
    _exercise()
    db1 = index.rebuild(on, on / "a.sqlite")
    db2 = index.rebuild(on, on / "b.sqlite")
    assert index.dump(db1) == index.dump(db2)
    con = sqlite3.connect(db1)
    assert con.execute("select count(*) from steps").fetchone()[0] == 2
    assert con.execute("select status, ended is not null from runs").fetchone() == ("complete", 1)
    assert con.execute("select count(*) from step_artifacts").fetchone()[0] == 2
    assert con.execute("select kind, key from facts").fetchone() == ("replay", "abc")
    con.close()
    assert [d.name for d in run_dirs(on)] == ["r1"]


def test_vocabulary_and_steps():
    assert reasons.classify("case R1-normal-1: expect.value must be a Python literal") == "non_literal_expectation"
    assert reasons.classify("xyz nothing known") == "unclassified"
    with pytest.raises(ValueError):
        reasons.check("not_a_code")
    assert len(steps.STEPS) == 15
    assert steps.canonical("C3b-values") == "oracle" and steps.canonical("E3-arbitrate") == "tests"
    assert steps.canonical("implement", "step3") == "code"
    with pytest.raises(KeyError):
        steps.canonical("Z9-unknown")
