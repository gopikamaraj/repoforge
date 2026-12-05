"""FX-5: a missing or unreachable model endpoint stops every model path with a non-zero exit and one message that
names the setting to check. Nothing counts it as an invalid answer or a rejected idea."""

import runpy
from pathlib import Path

import pytest
from pydantic import BaseModel
from typer.testing import CliRunner

from repoforge import cli
from repoforge.drafting import base as BASE
from repoforge.drafting import http
from repoforge.drafting.chain import Budget, Drafter
from repoforge.drafting.redact import Redactor

ROOT = Path(__file__).resolve().parents[2]
URL = "http://127.0.0.1:1"


def _endpoint_error():
    return BASE.EndpointError


@pytest.fixture
def dead(tmp_path, monkeypatch):
    for k in ("OLLAMA_BASE_URL2", "REPOFORGE_WORLD_ENV_FILE", "REPOFORGE_DRAFTER_TESTS"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("REPOFORGE_ENV_FILE", str(tmp_path / "none.env"))
    monkeypatch.setenv("REPOFORGE_DRAFTER", "ollama")
    monkeypatch.setenv("OLLAMA_BASE_URL", URL)
    monkeypatch.setenv("REPOFORGE_OLLAMA_MODEL", "m")


def _loud(message):
    assert "OLLAMA_BASE_URL" in message and "REPOFORGE_OLLAMA_MODEL" in message, message
    assert URL not in message and "127.0.0.1" not in message, message


def _client(tmp_path):
    from repoforge.synth.model import LocalModel

    return LocalModel.from_env_file(None, tmp_path / "d", tmp_path / "log.jsonl", budget=9, lock=tmp_path / "l")


def test_unreachable_endpoint_stops_the_client_before_any_call(dead, tmp_path):
    with pytest.raises(_endpoint_error()) as exc:
        _client(tmp_path)
    _loud(exc.value.message)


def test_missing_endpoint_gives_the_same_message(dead, tmp_path, monkeypatch):
    monkeypatch.delenv("OLLAMA_BASE_URL")
    with pytest.raises(_endpoint_error()) as exc:
        _client(tmp_path)
    _loud(exc.value.message)


class _Down:
    name, paid, local, timeout_s, model, url2 = "ollama", False, True, 1.0, "m", None

    def max_cost_usd(self, req):
        return 0.0

    def complete(self, req, *, seed):
        raise http.InfraError("unreachable: refused")


def _down_drafter(tmp_path, tries=1):
    return Drafter([_Down()], tmp_path / "d", "run", budget=Budget(0.0, 0.0), redactor=Redactor({}),
                   tries_per_backend=tries)


def _down_local_model(tmp_path):
    from repoforge.synth.model import LocalModel

    return LocalModel(_down_drafter(tmp_path), "m", "-", tmp_path / "log.jsonl", budget=9, lock=tmp_path / "l")


def test_ranker_does_not_count_an_outage_as_an_invalid_answer(tmp_path):
    from repoforge.advisor.rankers import AdvisorClient, ModelRanker

    client = AdvisorClient.__new__(AdvisorClient)
    client.lm, client.model = _down_local_model(tmp_path), None
    with pytest.raises(_endpoint_error()):
        ModelRanker(client).locate("op", [{"id": "s1", "where": "a.py f (line 1)", "snippet": "x"}])


def test_model_rung_and_world_raise(tmp_path):
    from repoforge.world.llm import WorldModel

    with pytest.raises(_endpoint_error()):
        _down_local_model(tmp_path).complete("s", "p", stage="x", purpose="patch", attempt="a")
    world = WorldModel(mode="live", log_dir=tmp_path / "w", calls_log=tmp_path / "c.jsonl", lock=tmp_path / "l2",
                       drafts_root=tmp_path / "wd")
    world._lm = _down_local_model(tmp_path)
    with pytest.raises(_endpoint_error()):
        world.ask(stage="s", purpose="p", system="s", prompt="p", schema={}, check=lambda d: None)


class _Out(BaseModel):
    x: int


def test_local_flow_step_raises_after_its_retries(tmp_path, monkeypatch):
    from repoforge.drafting.local_flow import step as STEP
    from repoforge.stepper.flows import localflow

    monkeypatch.setattr(STEP, "load_prompt", lambda *a, **k: "system")
    monkeypatch.setattr(STEP, "render_fields", lambda *a, **k: "prompt")
    waits = []
    runner = STEP.StepRunner(_down_drafter(tmp_path), "a01", tmp_path / "steps.jsonl")
    runner.sleep = waits.append
    with pytest.raises(_endpoint_error()) as exc:
        runner.call("B-idea", {}, _Out)
    assert waits == list(STEP.INFRA_WAITS_S)
    # the flow must not turn it into a REJECTED attempt
    step = type("S", (), {"id": "idea"})()
    assert localflow._catch(step, exc.value, {}) is None


def test_direct_flow_stops_before_drafting(dead, tmp_path, monkeypatch):
    pin = type("Pin", (), {"commit": "0" * 40, "tag": "t"})()
    monkeypatch.setattr(cli, "_pin_from", lambda *a: pin)
    monkeypatch.setattr("repoforge.generation.study.study", lambda *a: pytest.fail("study ran"))
    for flow in ("direct", "local"):
        res = CliRunner().invoke(cli.app, ["factory", "generate", "--flow", flow, "--adapter", "click", "--clone",
                                           str(tmp_path), "--drafts", str(tmp_path / "drafts")])
        assert res.exit_code == 6, (flow, res.output, res.exception)
        _loud(res.output)


@pytest.mark.parametrize("args,target", [
    (["factory", "generate", "--repo", "click"], "repoforge.specgen.run.Run.__init__"),
    (["world", "gaps", "--target", "click"], "repoforge.world.stage5.run"),
])
def test_specgen_and_world_commands_exit_with_the_message(args, target, monkeypatch):
    def down(*a, **k):
        raise BASE.EndpointError.because("is unreachable")

    monkeypatch.setattr(target, down)
    res = CliRunner().invoke(cli.app, args)
    assert res.exit_code == 6, (res.output, res.exception)
    _loud(res.output)


def test_ladder_script_exits_with_the_message(monkeypatch, capsys):
    pipeline = runpy.run_path(str(ROOT / "scripts" / "research" / "pipeline.py"), run_name="fx05")

    def down(argv):
        raise BASE.EndpointError.because("is unreachable")

    pipeline["main"].__globals__["_main"] = down
    assert pipeline["main"](["spec.yaml"]) == 6
    _loud(capsys.readouterr().err)


@pytest.mark.parametrize("flow", ["direct", "local"])
def test_an_unconfigured_endpoint_gives_the_drafting_flows_the_same_error(dead, tmp_path, monkeypatch, flow):
    monkeypatch.delenv("OLLAMA_BASE_URL")
    pin = type("Pin", (), {"commit": "0" * 40, "tag": "t"})()
    monkeypatch.setattr(cli, "_pin_from", lambda *a: pin)
    res = CliRunner().invoke(cli.app, ["factory", "generate", "--flow", flow, "--adapter", "click", "--clone",
                                       str(tmp_path), "--drafts", str(tmp_path / "drafts")])
    assert res.exit_code == 6, (res.output, res.exception)
    _loud(res.output)
