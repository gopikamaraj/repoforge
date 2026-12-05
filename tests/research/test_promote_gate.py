"""Tier promotion: Stage 1's scorer, the Gate A runner and the two CLI commands, from committed files only (no
model, no network). The recorded verdict must be reproducible."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from repoforge.cli import app
from repoforge.promote import demand as D
from repoforge.promote import gate
from repoforge.promote.calibrate import Unparsed, parse_case

ROOT = Path(__file__).resolve().parents[2]
GROUP = "g:text-layout:call"


def test_gate_a_reproduces_the_recorded_verdict() -> None:
    r = gate.run(GROUP)
    rec = json.loads((ROOT / "docs" / "research" / "promote" / "evidence" / "03-gate-a.json").read_text("utf-8"))
    assert r["op_unchanged_since_freeze"] is True
    assert (r["calibration"], r["held_out"], r["verdict"]) == (rec["calibration"], rec["held_out"], rec["verdict"])
    assert [(i["id"], i.get("agree"), i.get("cases")) for i in r["items"]] == \
           [(i["id"], i.get("agree"), i.get("cases")) for i in rec["items"]]


def test_digest_changes_when_the_code_changes(tmp_path, monkeypatch) -> None:
    import shutil

    src = gate.OPS_ROOT / "wrap_bulleted_list"
    dst = tmp_path / "src" / "repoforge" / "ir" / "extensions" / "wrap_bulleted_list"
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
    (tmp_path / "src" / "repoforge" / "ir" / "function.py").write_bytes(gate.SURFACE.read_bytes())
    monkeypatch.setattr(gate.P, "ROOT", tmp_path)
    monkeypatch.setattr(gate, "OPS_ROOT", tmp_path / "src" / "repoforge" / "ir" / "extensions")
    monkeypatch.setattr(gate, "SURFACE", tmp_path / "src" / "repoforge" / "ir" / "function.py")
    before = gate.op_digest("wrap_bulleted_list")
    (dst / "PROPOSAL.md").write_text("changed", encoding="utf-8")
    assert gate.op_digest("wrap_bulleted_list") == before  # documents are not the operation (PR-D9)
    (dst / "semantics.py").write_text((dst / "semantics.py").read_text("utf-8") + "\n# x\n", encoding="utf-8")
    assert gate.op_digest("wrap_bulleted_list") != before


def test_parse_case_accepts_literal_setups_only() -> None:
    args, kw, exp = parse_case({"id": "c", "setup": "xs = ['a']\nw = 3", "expr": "m.f(xs, width=w)",
                                "expect": {"value": "'a'"}}, "f")
    assert args == (["a"],) and kw == {"width": 3} and exp == "a"
    for bad in ({"setup": "import os", "expr": "f()"}, {"setup": "", "expr": "g()"},
                {"setup": "", "expr": "f(open('x'))"}):
        try:
            parse_case({"id": "c", "expect": {"value": "1"}, **bad}, "f")
        except (Unparsed, ValueError):
            continue
        raise AssertionError(bad)


def test_demand_score_and_held_out_are_deterministic() -> None:
    lex = json.loads((ROOT / "promote" / "lexicon.json").read_text("utf-8"))
    items = json.loads((ROOT / "promote" / "demand" / "items.json").read_text("utf-8"))
    by_id = {i["id"]: i for i in items}
    groups = D.propose_groups([dict(i) for i in items], lex)
    for g in groups:
        g["score"] = D.score(g, by_id, lex)
    chosen, single = D.choose(groups)
    rec = json.loads((ROOT / "promote" / "demand" / "choice.json").read_text("utf-8"))
    assert (chosen["id"], single, D.held_out(chosen)) == (rec["group"], rec["single_item_exception"], rec["held_out"])


def test_cli_status_and_calibrate_run_without_a_model(monkeypatch) -> None:
    for k in ("OLLAMA_BASE_URL", "OLLAMA_BASE_URL2", "REPOFORGE_OLLAMA_MODEL"):
        monkeypatch.delenv(k, raising=False)
    r = CliRunner().invoke(app, ["promote", "status", "--group", GROUP])
    assert r.exit_code == 0, r.output
    assert "Gate A (model-led -> hybrid): FAIL" in r.output and len(r.output.splitlines()) <= 20
    assert max(len(x) for x in r.output.splitlines()) <= 80
    r = CliRunner().invoke(app, ["promote", "calibrate", "--group", GROUP])
    assert r.exit_code == 1 and "VERDICT FAIL" in r.output and "R2-interaction-1" in r.output
