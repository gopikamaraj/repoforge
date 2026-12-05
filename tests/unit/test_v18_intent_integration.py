"""v1.8: intent synthesis follows the fresh-clone rules: one settings file, loud endpoint failures, replay without a
model, and no writes into committed folders."""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from repoforge import cli
from repoforge.drafting import backends as B
from repoforge.drafting import settings as S
from repoforge.drafting.base import EndpointError
from repoforge.intent import factory as F
from repoforge.irloop import llm

ROOT = Path(__file__).resolve().parents[2]
URL = "http://127.0.0.1:1"


@pytest.fixture
def client(monkeypatch, tmp_path):
    """``llm.install`` patches the loader and the Ollama backend for the whole process: undo it after the test."""
    monkeypatch.setattr(S, "load_settings", S.load_settings)
    monkeypatch.setattr(B.OllamaBackend, "complete", B.OllamaBackend.complete)
    monkeypatch.setattr(B.OllamaBackend, "preflight", B.OllamaBackend.preflight)
    monkeypatch.setattr(llm, "_STATE", {})
    monkeypatch.setattr(llm.time, "sleep", lambda s: pytest.fail("waited for an endpoint that was down at the start"))
    for k in ("OLLAMA_BASE_URL", "OLLAMA_BASE_URL2", "REPOFORGE_ENV_FILE", "REPOFORGE_OLLAMA_MODEL"):
        monkeypatch.delenv(k, raising=False)
    return llm


def test_the_settings_file_is_the_one_every_model_path_reads(client, tmp_path, monkeypatch):
    assert client.env_file() == S.REPO_ROOT / ".env"
    monkeypatch.setenv("REPOFORGE_ENV_FILE", str(tmp_path / "x.env"))
    assert client.env_file() == tmp_path / "x.env"


def test_a_dead_endpoint_stops_the_first_request_with_the_one_message(client, tmp_path, monkeypatch):
    (tmp_path / "dead.env").write_text(f"OLLAMA_BASE_URL={URL}\n", encoding="utf-8")
    monkeypatch.setenv("REPOFORGE_ENV_FILE", str(tmp_path / "dead.env"))
    client.install(tmp_path / "log", "live")
    with pytest.raises(EndpointError) as exc:
        client.ask(role="ideas-1", system="s", prompt="p", schema={"type": "object"}, max_tokens=10)
    assert "OLLAMA_BASE_URL" in exc.value.message and "127.0.0.1" not in exc.value.message


def test_replay_needs_no_server_even_for_the_clients_preflight(client, tmp_path):
    client.install(tmp_path / "log", "replay")
    assert B.OllamaBackend(S.load_settings().settings).preflight() is None


def test_a_new_run_is_written_under_the_git_ignored_runs_folder():
    assert F.run_dir("a-new-run") == F.K.ROOT / "runs" / "factory" / "a-new-run"
    assert F.packages_dir("click", "a-new-run") == F.K.ROOT / "runs" / "factory" / "a-new-run" / "packages"
    assert F.run_dir("eval-intent") == F.M.OUT / "runs" / "eval-intent"
    assert F.packages_dir("click", "eval-intent") == F.K.ROOT / "examples" / "factory-run" / "click" / "eval-intent"


def test_a_committed_run_is_never_resumed_in_place(monkeypatch):
    def reached(repo):
        raise AssertionError("went past the guard")

    monkeypatch.setattr(F.M, "load", reached)
    with pytest.raises(SystemExit, match="committed run"):
        F.run("click", 30, "eval-intent")


def test_the_command_reports_an_endpoint_error_with_exit_6(monkeypatch):
    def down(*a, **k):
        raise EndpointError.because("is unreachable or unusable (primary server: unreachable)")

    monkeypatch.setattr(F, "run", down)
    r = CliRunner().invoke(cli.app, ["factory", "run", "--repo", "click", "--run-id", "x"])
    assert r.exit_code == 6, r.output
    assert "MODEL_ENDPOINT_UNAVAILABLE" in r.output
