"""FX-8: when specgen has no new candidate it says so, says no model was needed, and exits non-zero."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from repoforge import cli

ROOT = Path(__file__).resolve().parents[2]


def _run_class(summary):
    class Run:
        def __init__(self, **kw):
            pass

        def run(self):
            return summary

    return Run


def _summary(**kw):
    return {"attempts": 0, "model_calls": 0, "ranker": "model", "count": 3,
            "funnel": {"enumerated": 940, "filters": {"duplicate": 95, "interaction": 120}}, **kw}


def _generate(monkeypatch, summary, *extra):
    monkeypatch.setattr("repoforge.specgen.run.Run", _run_class(summary))
    return CliRunner().invoke(cli.app, ["factory", "generate", "--repo", "click", *extra])


def test_no_candidates_is_said_and_exits_5(monkeypatch):
    res = _generate(monkeypatch, _summary())
    assert res.exit_code == 5, res.output
    assert "No new candidates" in res.output and "940" in res.output and "duplicate 95" in res.output
    assert "--ranker model was not needed" in res.output
    assert json.loads(res.stdout)["attempts"] == 0  # the summary on stdout stays machine-readable


def test_heuristic_ranker_does_not_mention_the_model(monkeypatch):
    res = _generate(monkeypatch, _summary(ranker="heuristic"), "--ranker", "heuristic")
    assert res.exit_code == 5 and "No new candidates" in res.output and "--ranker model" not in res.output


@pytest.mark.parametrize("summary,extra", [(_summary(attempts=1, model_calls=11), []),
                                           (_summary(count=0), ["--count", "0"]),
                                           (_summary(), ["--call-budget", "0"])])
def test_other_outcomes_keep_exit_0(monkeypatch, summary, extra):
    res = _generate(monkeypatch, summary, *extra)
    assert res.exit_code == 0 and "No new candidates" not in res.output


def test_readme_says_so():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "No new candidates" in text and "exit 5" in text
