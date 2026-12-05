"""Live tracing hooks: the drafter traces every call with its full prompt and response, round verdicts attach to
their calls, and nothing the instrumented code writes changes when tracing is on."""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

from repoforge import trace
from repoforge.drafting.base import Completion, DraftRequest
from repoforge.drafting.chain import Budget, Drafter
from repoforge.drafting.redact import Redactor
from repoforge.trace import index, live
from repoforge.trace.store import read_events


class Fake:
    name, paid, timeout_s = "ollama", False, 1.0

    def __init__(self, texts: list[str]) -> None:
        self.texts = list(texts)

    def max_cost_usd(self, req: DraftRequest) -> float:
        return 0.0

    def complete(self, req: DraftRequest, *, seed: int) -> Completion:
        return Completion(text=self.texts.pop(0), backend="ollama", model_requested="m", model_reported="m",
                          tokens_in=12, tokens_out=6000, seconds=0.5, options={"num_predict": 6000, "seed": seed},
                          meta={"done_reason": "length"})


def _run_drafter(tmp: Path) -> Path:
    d = Drafter([Fake(["FILE: a.py\n<<<<<<< SEARCH", "ok"])], tmp / "drafts", "r1", budget=Budget(0, 0),
                redactor=Redactor({}), seed=7)
    for i in range(2):
        d.call("a01", DraftRequest(role="patch", system="SYS", prompt=f"round {i} https://x.trycloudflare.com/v1",
                                   inputs={"stage": "1"}))
    return tmp / "drafts" / "r1"


def _tree(d: Path) -> dict[str, str]:
    """File hashes, with the wall-clock ``started_at`` stamp (different on every run, traced or not) blanked."""
    import re

    return {p.relative_to(d).as_posix(): hashlib.sha256(
        re.sub(rb'"started_at": "[^"]*"', b'"started_at": ""', p.read_bytes())).hexdigest()
        for p in sorted(d.rglob("*")) if p.is_file()}


def test_drafter_output_identical_with_and_without_tracing(tmp_path, monkeypatch):
    monkeypatch.setenv("REPOFORGE_TRACE_DIR", str(tmp_path / "traces"))
    monkeypatch.delenv("REPOFORGE_TRACE", raising=False)
    off = _tree(_run_drafter(tmp_path / "off"))
    monkeypatch.setenv("REPOFORGE_TRACE", "1")
    with trace.run(flow="phase3", run_id="live1"):
        on = _tree(_run_drafter(tmp_path / "on"))
    assert off == on  # the drafter's own records are byte-identical

    evs = read_events(tmp_path / "traces" / "live1" / "events.jsonl")
    calls = [e for e in evs if e["type"] == "model_call"]
    assert len(calls) == 2 and all(c["prompt"] and c["response"] and c["system"] for c in calls)
    assert all(c["hit_output_cap"] for c in calls) and calls[0]["params"]["num_predict"] == 6000
    text = (tmp_path / "traces" / "_artifacts" / calls[0]["prompt"]["sha256"]).read_text()
    assert "trycloudflare" not in text  # redacted on the way in


def test_round_verdicts_attach_to_calls(tmp_path, monkeypatch):
    monkeypatch.setenv("REPOFORGE_TRACE", "1")
    monkeypatch.setenv("REPOFORGE_TRACE_DIR", str(tmp_path / "traces"))
    with trace.run(flow="phase3", run_id="live2"):
        trace.unit("commit", "abc")
        _run_drafter(tmp_path)
        shas = [hashlib.sha256(f"[system]\nSYS\n\n[user]\nround {i} https://x.trycloudflare.com/v1\n".encode())
                .hexdigest() for i in range(2)]
        live.rounds(shas, [{"round": 1, "outcome": "malformed", "why": "no SEARCH/REPLACE block"},
                           {"round": 2, "outcome": "accepted"},
                           {"round": 3, "outcome": "not sent: repeated prompt"}])
    db = index.rebuild(tmp_path / "traces")
    con = sqlite3.connect(db)
    rows = con.execute("SELECT round, accepted, reason_code FROM model_calls ORDER BY seq").fetchall()
    assert rows == [(1, 0, "parse_error"), (2, 1, None)]
    steps = con.execute("SELECT substep, status, reason_code FROM steps ORDER BY seq").fetchall()
    assert steps == [("model round 1", "fail", "parse_error"), ("model round 2", "pass", None),
                     ("model round 3", "skip", "repeated_prompt")]
    con.close()


def test_hooks_do_nothing_when_off(tmp_path, monkeypatch):
    monkeypatch.delenv("REPOFORGE_TRACE", raising=False)
    monkeypatch.setenv("REPOFORGE_TRACE_DIR", str(tmp_path / "traces"))
    _run_drafter(tmp_path)
    live.rounds(["x"], [{"round": 1, "outcome": "accepted"}])
    assert live.research(tmp_path, "phase3") is None
    assert not (tmp_path / "traces").exists()
