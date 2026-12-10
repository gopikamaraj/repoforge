"""Set B: the model-free chooser makes no model call, and each gate rejects what it must (no Docker, no model)."""

from __future__ import annotations

import os

import pytest

from repoforge.intent import chooser as CH
from repoforge.intent import gates as G
from repoforge.intent import naming, setb, space, strength
from repoforge.irloop import common as K

PIN_PRESENT = (K.ROOT / "workspace" / "click-pin").is_dir()
pytestmark = pytest.mark.skipif(not PIN_PRESENT, reason="needs workspace/click-pin")


@pytest.fixture(scope="module")
def factory(tmp_path_factory):  # noqa: ANN001, ANN201
    return setb.Factory("click", "unit-test", {"taken": []}, False, log=lambda *a, **k: None)


def _choice(factory, gap_name: str, target: str, *rules: str) -> dict:
    gap = next(g for g in factory.gaps if g["name"] == gap_name)
    return {"gap": gap["gap_id"], "target": target, "rules": CH.rows([{"rule": r} for r in rules])}


COMBINE, ENUMS = "Combine multiple argument validation rules", "restrict values to custom enums"


def _feature(spec: dict):  # noqa: ANN202
    from repoforge.ir.models import Feature

    return Feature.model_validate(spec)


def test_no_model_chooser_makes_no_model_call(factory, monkeypatch):
    from repoforge.drafting import backends as B
    from repoforge.irloop import llm

    def refuse(*_a, **_k):
        raise AssertionError("a model was called")

    monkeypatch.delenv("REPOFORGE_ENV_FILE", raising=False)
    monkeypatch.setattr(llm, "ask", refuse)
    monkeypatch.setattr(llm, "install", refuse)
    monkeypatch.setattr(B.OllamaBackend, "complete", refuse)
    ranked = CH.ranked(factory.menu, factory.gaps, [], factory.cells(), [], factory.cell_of, {})
    assert ranked and all(not CH.problems(c, factory.menu, factory.gaps, []) for c in ranked[:5])
    again = CH.ranked(factory.menu, factory.gaps, [], factory.cells(), [], factory.cell_of, {})
    assert ranked == again
    factory.assemble(ranked[0])


def test_gap_must_fit_the_rules(factory):
    assert CH.problems(_choice(factory, ENUMS, "type-opt", "strip", "pattern"), factory.menu, factory.gaps, [])
    assert CH.problems(_choice(factory, COMBINE, "type-opt", "strip"), factory.menu, factory.gaps, [])
    assert not CH.problems(_choice(factory, COMBINE, "type-opt", "strip", "pattern"), factory.menu, factory.gaps, [])
    assert not CH.problems(_choice(factory, ENUMS, "type-opt", "one-of"), factory.menu, factory.gaps, [])
    assert G.fit_problem("Customize rendered command links", frozenset({"pattern", "strip"}))


def test_a_used_rule_set_is_refused(factory):
    choice = _choice(factory, COMBINE, "type-arg", "pattern", "strip")
    assert CH.problems(choice, factory.menu, factory.gaps, [frozenset({"strip", "pattern"})])


def test_instruction_text_comes_only_from_the_choice(factory):
    choice = _choice(factory, COMBINE, "type-opt", "strip", "pattern")
    spec, full = factory.assemble(choice)
    assert not G.pure_problems(spec, full, factory.pin)
    assert G.pure_problems({**spec, "summary": "Please do something nice."}, full, factory.pin)


def test_transform_rules_have_rule_lines(factory):
    from repoforge.adapters.click_bindings.instruction_style import STYLE
    from repoforge.synth.cases import derive_cases
    from repoforge.synth.instruction import render_instruction

    spec, _ = factory.assemble(_choice(factory, COMBINE, "type-opt", "strip", "lower", "pattern"))
    f = _feature(spec)
    text = render_instruction(f, derive_cases(f), STYLE)
    assert "**Whitespace (" in text and "**Lower case (" in text
    assert text.index("**Whitespace (") < text.index("**Lower case (") < text.index("**Pattern (")
    assert not G.instruction_problems(f, text)
    assert G.instruction_problems(f, text.replace("text_strip)", "x)"))


def test_names_spell_the_behaviour(factory):
    choice = _choice(factory, COMBINE, "type-opt", "strip", "pattern")
    spec, full = factory.assemble(choice)
    assert full["type_name"] == "TrimmedLettersText"
    assert not G.name_problems(_feature(spec), full, factory.is_new)
    lying = {**full, "param_name": "port"}
    assert G.name_problems(_feature(spec), lying, factory.is_new)
    assert naming.type_name(full, lambda n: n != "TrimmedLettersText") == "TrimmedLettersTextType"


def test_every_wrong_solution_gets_distinguishing_cases(factory):
    from repoforge.ir.interpreter import Interpreter
    from repoforge.synth.cases import derive_cases

    spec, _ = factory.assemble(_choice(factory, COMBINE, "type-opt", "strip", "pattern"))
    f = _feature(spec)
    cases = derive_cases(f)
    cases += strength.boundary_cases(f, cases)
    for m in strength.wrong_candidates(f):
        other = Interpreter(m.feature)
        differ = sum(1 for c in cases if not c.plain
                     and strength._run(other, c.inv) not in (None, strength._run(Interpreter(f), c.inv)))
        assert differ >= strength.MIN_FAILING, m.id
    assert not any(m.kind == "flip-precedence" for m in strength.wrong_candidates(f))


@pytest.mark.parametrize("line", ["import subprocess", "from urllib import request", "x = eval(value)",
                                  "os.system('rm')", "open('/etc/passwd')"])
def test_guardrail_rejects_dangerous_code(line):
    assert G.code_problems({"solution": f"+++ b/x.py\n+{line}\n"}, "")
    assert not G.code_problems({"solution": "+++ b/x.py\n+import re\n+x = re.compile('a')\n"}, "import click\n")


def test_every_choice_in_the_space_has_a_name(factory):
    for choice in space.choices(factory.menu, factory.is_new):
        assert choice["type_name"] != "" and choice["param_name"]


@pytest.mark.parametrize("extra", [["--no-model", "--chooser", "model"], ["--no-model", "--allow-cloud"],
                                   ["--no-model", "--source", "enumerator"]])
def test_no_model_is_the_deterministic_chooser_alone(extra, monkeypatch):
    from typer.testing import CliRunner

    from repoforge.cli import app

    def refuse(*_a, **_k):
        raise AssertionError("a run was started")

    monkeypatch.setattr(setb, "run", refuse)
    done = CliRunner().invoke(app, ["factory", "run", "--repo", "click", "--run-id", "never", *extra])
    assert done.exit_code == 2, done.output


def test_no_model_runs_the_deterministic_chooser_with_no_endpoint(monkeypatch):
    from typer.testing import CliRunner

    from repoforge.cli import app

    seen = {}

    def record(repo, ideas, run_id, **kw):
        seen.update(kw, endpoint=os.environ.get("REPOFORGE_ENV_FILE"))
        return {"complete": True}

    monkeypatch.setenv("REPOFORGE_ENV_FILE", "some.env")
    monkeypatch.setattr(setb, "run", record)
    done = CliRunner().invoke(app, ["factory", "run", "--repo", "click", "--no-model", "--through", "portfolio"])
    assert done.exit_code == 0, done.output
    assert seen == {"chooser": "heuristic", "allow_cloud": False, "replay": False, "through": "verify",
                    "minutes": None, "provider": None, "validate": "full", "endpoint": None, "gap": None}
