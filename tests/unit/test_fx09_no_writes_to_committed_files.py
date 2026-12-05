"""FX-9: a model run writes its logs and outputs under git-ignored folders; it never appends to or overwrites a
committed file."""

import runpy
import shutil
import subprocess
from pathlib import Path

import pytest

from repoforge import cli
from repoforge.world import paths as W

ROOT = Path(__file__).resolve().parents[2]


def _ignored(path):
    return subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", "--no-index", str(path)],
                          check=False).returncode == 0


def _snapshot(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A copy of the committed world data, so a failure cannot touch the real files."""
    copy = tmp_path / "world"
    shutil.copytree(W.WORLD, copy, ignore=shutil.ignore_patterns("cache"))
    monkeypatch.setattr(W, "WORLD", copy)
    monkeypatch.setattr(W, "GRAPH", copy / "graph")
    monkeypatch.setattr(W, "DECISIONS", copy / "decisions")
    monkeypatch.setattr(W, "LIVE", tmp_path / "runs", raising=False)
    return copy


def test_a_live_world_stage_leaves_the_committed_files_alone(world, tmp_path):
    from repoforge.world import stage5
    from repoforge.world.llm import Answer

    class Model:
        mode, used_live_log = "live", False

        def ask(self, **kw):
            return Answer(None, False, 1, 1, ["no"])

    before = _snapshot(world)
    stage5.run("zod", mode="live", model=Model(), scenarios=1)
    assert _snapshot(world) == before
    assert (tmp_path / "runs" / "gaps" / "zod.json").is_file()


def test_live_world_decisions_and_calls_go_to_the_runs_folder(world, tmp_path):
    from repoforge.world.llm import DecisionLog

    DecisionLog(world / "decisions").put("s5", "p", "committed", 1, "old")
    before = _snapshot(world)
    m = W.model("live")
    assert m.calls_log.is_relative_to(tmp_path / "runs")
    assert m.decisions.get("committed", 1) == "old" and not m.used_live_log
    m.decisions.put("s5", "p", "new", 1, "fresh")
    assert _snapshot(world) == before
    replay = W.model("replay")
    assert replay.decisions.get("new", 1) == "fresh" and replay.used_live_log  # a live run can be replayed


def test_default_run_folders_are_git_ignored():
    from repoforge.promote import paths as P
    from repoforge.specgen.run import RUNS_ROOT
    from repoforge.world.worldrun import WORLD_RUNS

    for path in (W.model("live").calls_log, P.model("live").calls_log, P.model("live").decisions.root / "x.jsonl",
                 RUNS_ROOT / "r" / "attempts.json", WORLD_RUNS / "r" / "x.json",
                 ROOT / "drafts" / "20990101T000000Z-generate-abc123" / "a01" / "spec-1.json"):
        assert _ignored(path), path


def test_factory_generate_defaults_are_git_ignored():
    import typer

    command = typer.main.get_command(cli.app).commands["factory"].commands["generate"]
    defaults = {p.name: p.default for p in command.params}
    for name in ("report_path", "progress", "evidence"):
        assert _ignored(ROOT / str(defaults[name]) / ("" if name != "evidence" else "x.json")), (name, defaults[name])


@pytest.mark.parametrize("flags", [["--advisor", "model"], ["--model"]])
def test_ladder_with_a_model_writes_under_runs(flags, monkeypatch):
    for k in ("RESEARCH_EVIDENCE_ROOT", "RESEARCH_CONTRACTS_ROOT", "ADVISOR_CALLS_LOG", "P4_STAGE"):
        monkeypatch.delenv(k, raising=False)
    pipeline = runpy.run_path(str(ROOT / "scripts" / "research" / "pipeline.py"), run_name="fx09")
    outputs = pipeline["output_roots"]({"argv": ["spec.yaml", *flags]})
    assert all(_ignored(p / "x.json") for p in outputs), outputs
    plain = pipeline["output_roots"]({"argv": ["spec.yaml"]})
    assert [p.relative_to(ROOT).as_posix() for p in plain] == ["docs/research/phase0/evidence", "contracts/research-ir"]


def test_research_model_scripts_log_under_runs():
    for name in ("p3_common", "p4_factory", "p4_mutants", "p4_run", "p5_run", "pipeline"):
        text = (ROOT / "scripts" / "research" / f"{name}.py").read_text(encoding="utf-8")
        assert 'EV / stage / "model-calls.jsonl"' not in text and 'EV / "model-calls.jsonl"' not in text, name
        assert 'ev / "model-calls.jsonl"' not in text, name


def test_paid_ledger_does_not_append_to_the_committed_one():
    from repoforge.drafting.chain import Budget

    b = Budget.from_ledger(10.0, 1.0, ROOT / "drafts", "r")
    assert _ignored(b.ledger), b.ledger
