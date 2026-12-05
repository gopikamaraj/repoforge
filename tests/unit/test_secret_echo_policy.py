"""Secret-echo policy (final merge, FM-D2): a secret-named parameter's value is never rendered in an error message,
help text or example output. The spec lint, the specgen message-template filter and the instruction renderer."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from repoforge.ir import policy
from repoforge.ir.models import Feature
from repoforge.specgen import choose as C
from repoforge.specgen import enumerate as E

ROOT = Path(__file__).resolve().parents[2]


def _spec(param: str = "token", template: str = "{value} does not match the required pattern.",
          fields: dict | None = None) -> dict:
    return {
        "schema_version": "repoforge-ir/1", "id": "secret-echo-demo", "kind": "feature", "title": "t", "summary": "s",
        "provenance": "deterministic", "repo": dict(E.PIN), "api": [],
        "command": {"name": "cli", "params": [{"name": param, "decls": [f"--{param.replace('_', '-')}"]}]},
        "ops": [{"id": f"{param}_cli", "op": "read_source", "param": param, "source": "cli"},
                {"id": f"{param}_cfg", "op": "read_source", "param": param, "source": "config"},
                {"id": f"{param}_def", "op": "read_source", "param": param, "source": "default"},
                {"id": "v", "op": "validate", "param": param, "after": [f"{param}_cli"], "on_error": "m",
                 "predicate": {"kind": "regex", "pattern": "[a-z]+"}},
                {"id": "m", "op": "format_error", "error_class": "bad_parameter", "template": template,
                 "fields": {"value": "raw.repr"} if fields is None else fields}],
        "unexpressed": []}


@pytest.mark.parametrize("name", ["token", "api_key", "apiKey", "password", "db_passwd", "client_secret", "auth",
                                  "AUTH_TOKEN", "credentials", "max-tokens", "key"])
def test_secret_names(name: str) -> None:
    assert policy.secret_name(name)


@pytest.mark.parametrize("name", ["label", "keyword", "monkey", "author", "authority", "region", "path", "code",
                                  "secretary", ""])
def test_ordinary_names(name: str) -> None:
    assert not policy.secret_name(name)


def test_lint_flags_a_value_echo_for_a_secret_param_only() -> None:
    assert policy.secret_echo(Feature.model_validate(_spec("token")))
    assert not policy.secret_echo(Feature.model_validate(_spec("label")))
    ok = _spec("token", "the value does not match the required pattern.", {})
    assert not policy.secret_echo(Feature.model_validate(ok))
    for key in ("raw.str", "value.str"):
        assert policy.secret_echo(Feature.model_validate(_spec("token", "{v} is bad.", {"v": key})))


def test_instruction_renderer_refuses_a_secret_echo() -> None:
    from repoforge.adapters.click_bindings.instruction_style import STYLE
    from repoforge.synth.instruction import render_instruction

    with pytest.raises(policy.SecretEcho):
        render_instruction(Feature.model_validate(_spec("token")), [], STYLE)
    text = render_instruction(Feature.model_validate(_spec("label")), [], STYLE)
    assert "{value} does not match" in text


def _pattern_slot() -> E.Slot:
    return E.Slot("template2", "template", [{"id": tid, "text": tx, "value": [tx, fl]}
                                            for tid, tx, fl in E.TEMPLATES["pattern"]])


def test_template_filter_replaces_echoing_templates_for_secret_names_only() -> None:
    slot = _pattern_slot()
    assert E.slot_options(slot, {"param_name": "label"}) == slot.options  # unchanged: old logs still replay
    safe = E.slot_options(slot, {"param_name": "token"})
    assert [o["id"] for o in safe] == ["no-match-redacted", "bad-format-redacted"]
    assert all(not policy.template_echoes(o["value"][1]) and "{value}" not in o["value"][0] for o in safe)
    for rule, temps in E.TEMPLATES.items():  # every rule keeps at least one option for a secret name
        s = E.Slot("template0", "template", [{"id": t, "text": x, "value": [x, f]} for t, x, f in temps])
        opts = E.slot_options(s, {"param_name": "password"})
        assert opts and not any(policy.template_echoes(o["value"][1]) for o in opts), rule


def test_generated_spec_for_a_secret_name_does_not_echo_and_replays() -> None:
    from repoforge.generation.planner import Cell

    cell = Cell("feature", "core-parsing", "parsing", "new-parameter", 3)
    cand = next(c for c in E.enumerate_cell(cell) if c.shape.id == "opt-path/Path/strip+length-min+pattern")
    ch = C.choose(cell, [cand], _Pick("token"))
    spec = Feature.model_validate(ch.spec)
    assert spec.command.params[0].name == "token"
    assert not policy.secret_echo(spec)
    log = C.log_record(cell, [cand], ch, E.spec_yaml(ch.spec, "h"))
    again = C.replay(copy.deepcopy(log), [cand])
    assert again == ch.spec
    log["decisions"][-2]["ids"] = ["no-match", "bad-format"]  # a log recorded before the filter no longer replays
    with pytest.raises(ValueError):
        C.replay(log, [cand])


class _Pick(C.Heuristic):
    """The heuristic, except that the parameter name is fixed."""

    def __init__(self, name: str) -> None:
        super().__init__()
        self.fixed = name

    def pick(self, slot: E.Slot) -> str:
        if slot.id == "param_name":
            return self.fixed
        return super().pick(slot)


def test_shipped_path_task_complies() -> None:
    from repoforge.ir.validation import load_feature

    spec = ROOT / "specs" / "click" / "specgen" / "trim-value-min-size-value-regex.ir.yaml"
    assert not policy.secret_echo(load_feature(spec))
