"""FX-2: ``--replay-from`` selects the replay drafter by itself, so a replay never builds or calls a model backend,
whatever the configured chain says and even when the endpoint is unreachable."""

import json
import runpy
from pathlib import Path

import pytest
from typer.testing import CliRunner

from repoforge import cli
from repoforge.drafting import backends as B
from repoforge.drafting.base import Completion, DraftRequest
from repoforge.drafting.chain import Budget, Drafter
from repoforge.drafting.redact import Redactor

ROOT = Path(__file__).resolve().parents[2]
REQ = DraftRequest(role="spec", system="s", prompt="p", inputs={}, max_output_tokens=8, temperature=0.0)


class _Fake:
    name, paid, local, timeout_s, model = "ollama", False, True, 1.0, "m"

    def max_cost_usd(self, req):
        return 0.0

    def complete(self, req, *, seed):
        return Completion(text="answer", backend="ollama", model_requested="m", model_reported="m", model_digest=None, tokens_in=1,
                          tokens_out=1, cost_usd=0.0, cost_basis="free", seconds=0.1, options={}, meta={})


def _recorded(tmp_path):
    d = Drafter([_Fake()], tmp_path / "drafts", "recorded", budget=Budget(total_usd=0.0, per_attempt_usd=0.0),
                redactor=Redactor({}))
    d.call("a01", REQ)
    return d.run_dir


@pytest.fixture
def offline(monkeypatch, tmp_path):
    """A configured but unreachable endpoint, as in a user's .env, and the factory's repo work stubbed out."""
    for k, v in {"REPOFORGE_DRAFTER": "ollama", "REPOFORGE_DRAFTER_TESTS": "claude-cli",
                 "OLLAMA_BASE_URL": "http://127.0.0.1:1", "REPOFORGE_OLLAMA_MODEL": "m"}.items():
        monkeypatch.setenv(k, v)

    def no_model(*a, **k):
        raise AssertionError("a model backend was built during a replay")

    monkeypatch.setattr(B.OllamaBackend, "__init__", no_model)
    monkeypatch.setattr(B.ClaudeCliBackend, "__init__", no_model)
    pin = type("Pin", (), {"commit": "0" * 40, "tag": "t"})()
    monkeypatch.setattr(cli, "_pin_from", lambda *a: pin)
    monkeypatch.setattr("repoforge.generation.study.study", lambda *a: {})
    monkeypatch.setattr("repoforge.generation.study.write_study", lambda *a: None)
    seen = {}

    def run_generate(*, drafter, report_path, **kw):
        seen["drafter"] = drafter
        seen["text"] = drafter.call("a01", REQ).completion.text
        report_path.write_text("report\n", encoding="utf-8")
        return []

    monkeypatch.setattr("repoforge.generation.generate.run_generate", run_generate)
    return seen


def _generate(tmp_path, *extra):
    return CliRunner().invoke(cli.app, [
        "factory", "generate", "--adapter", "click", "--clone", str(tmp_path), "--count", "0",
        "--drafts", str(tmp_path / "out"), "--report", str(tmp_path / "report.md"),
        "--env-file", str(tmp_path / "none.env"), *extra])


def test_replay_from_alone_replays_byte_identically(tmp_path, offline):
    src = _recorded(tmp_path)
    res = _generate(tmp_path, "--replay-from", str(src))
    assert res.exit_code == 0, (res.output, res.exception)
    assert offline["text"] == "answer"
    assert [b.name for b in offline["drafter"].backends] == ["replay"]
    for name in ("spec-1.json", "spec-1.prompt.txt"):
        assert (offline["drafter"].run_dir / "a01" / name).read_bytes() == (src / "a01" / name).read_bytes()


def test_replay_from_with_another_drafter_is_refused(tmp_path, offline):
    res = _generate(tmp_path, "--replay-from", str(_recorded(tmp_path)), "--drafter", "ollama")
    assert res.exit_code != 0 and "text" not in offline


def test_specgen_has_no_replay_from_and_says_so(tmp_path, monkeypatch):
    def run(self):
        raise AssertionError("specgen ran (it would call the model)")

    monkeypatch.setattr("repoforge.specgen.run.Run.__init__", run)
    res = CliRunner().invoke(cli.app, ["factory", "generate", "--repo", "click", "--replay-from", str(tmp_path)])
    assert res.exit_code != 0 and "specgen replay" in res.output


def test_ladder_log_replay_refuses_the_model_rung():
    pipeline = runpy.run_path(str(ROOT / "scripts" / "research" / "pipeline.py"), run_name="fx02")
    with pytest.raises(SystemExit, match="--model"):
        pipeline["refuse_model_with_replay"](["spec.yaml", "--advisor", "log:run.json", "--model"])
    pipeline["refuse_model_with_replay"](["spec.yaml", "--advisor", "log:run.json"])
