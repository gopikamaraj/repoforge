"""FX-3: every model path reads the endpoint through the settings loader: ``--env-file``, then
``REPOFORGE_ENV_FILE``, then ``.env`` in the repository root. Nothing names another folder's ``.env``, and the
offline model label comes from one setting."""

import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from repoforge import cli
from repoforge.drafting import settings as S

ROOT = Path(__file__).resolve().parents[2]
URL = "http://127.0.0.1:1"


@pytest.fixture
def env_file(tmp_path, monkeypatch):
    for k in ("OLLAMA_BASE_URL", "REPOFORGE_OLLAMA_MODEL", "REPOFORGE_DRAFTER", "REPOFORGE_WORLD_ENV_FILE",
              "REPOFORGE_DEFAULT_MODEL"):
        monkeypatch.delenv(k, raising=False)
    f = tmp_path / "settings.env"
    f.write_text(f"OLLAMA_BASE_URL={URL}\nREPOFORGE_OLLAMA_MODEL=from-the-variable\n", encoding="utf-8")
    monkeypatch.setenv("REPOFORGE_ENV_FILE", str(f))
    monkeypatch.setattr("repoforge.drafting.backends.OllamaBackend.preflight", lambda self: None)  # no server here
    monkeypatch.chdir(tmp_path)
    return f


def test_precedence_explicit_then_variable_then_repository_root(env_file, tmp_path, monkeypatch):
    assert S.env_file_path(tmp_path / "x.env") == tmp_path / "x.env"
    assert S.env_file_path() == env_file
    assert S.load_settings().settings.repoforge_ollama_model == "from-the-variable"
    monkeypatch.delenv("REPOFORGE_ENV_FILE")
    assert S.env_file_path() == ROOT / ".env"


def test_no_code_names_another_folders_env_file():
    bad = [p.relative_to(ROOT).as_posix() for d in ("src", "scripts") for p in (ROOT / d).rglob("*.py")
           if re.search(r"""repo-forge["']?\s*/\s*["']?\.env""", p.read_text(encoding="utf-8"))]
    assert bad == []


def _client_model(tmp_path):
    from repoforge.synth.model import LocalModel

    return LocalModel.from_env_file(None, tmp_path / "d", tmp_path / "log.jsonl", budget=1, lock=tmp_path / "l").model


def test_ladder_and_specgen_client_reads_the_variable(env_file, tmp_path):
    assert _client_model(tmp_path) == "from-the-variable"


def test_world_reads_the_variable(env_file, tmp_path, monkeypatch):
    from repoforge.world import paths as P

    monkeypatch.setattr(P, "DRAFTS", tmp_path / "d")
    monkeypatch.setattr(P, "LOCK", tmp_path / "l")
    assert P.model()._client().model == "from-the-variable"


def test_stepper_reads_the_variable(env_file):
    from repoforge.stepper.session import _local_backend

    backend, _ = _local_backend(SimpleNamespace(meta={}, app={"env_file": None}))
    assert backend.model == "from-the-variable"


def test_cli_env_file_wins_over_the_variable(env_file, tmp_path, monkeypatch):
    other = tmp_path / "flag.env"
    other.write_text(f"OLLAMA_BASE_URL={URL}\nREPOFORGE_OLLAMA_MODEL=from-the-flag\n", encoding="utf-8")
    seen = {}

    class Run:
        def __init__(self, **kw):
            pass

        def run(self):
            seen["model"] = _client_model(tmp_path)  # what specgen's ranker builds
            return {}

    monkeypatch.setattr("repoforge.specgen.run.Run", Run)
    res = CliRunner().invoke(cli.app, ["factory", "generate", "--repo", "click", "--env-file", str(other)])
    assert res.exit_code == 0, (res.output, res.exception)
    assert seen["model"] == "from-the-flag"


def test_offline_model_label_comes_from_one_setting(env_file, tmp_path, monkeypatch):
    from repoforge.synth.model import LocalModel
    from repoforge.world.llm import WorldModel

    monkeypatch.setenv("REPOFORGE_DEFAULT_MODEL", "my-default")
    offline = LocalModel.offline(tmp_path / "d", tmp_path / "log.jsonl", budget=1, lock=tmp_path / "l", why="t")
    world = WorldModel(mode="replay", log_dir=tmp_path / "w", calls_log=tmp_path / "c.jsonl")
    assert (offline.model, world.model_name) == ("my-default", "my-default")
    code = "".join((ROOT / "src/repoforge" / p).read_text(encoding="utf-8")
                   for p in ("world/llm.py", "synth/model.py", "stepper/session.py"))
    assert "gemma4" not in code
