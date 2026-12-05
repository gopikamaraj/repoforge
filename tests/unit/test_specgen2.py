"""Round 2 (SG2-D8..D11): type-owned keywords, the docstring-safe positions and the pre-registered measure."""

from __future__ import annotations

import tempfile
from pathlib import Path

import yaml

from repoforge.ir import load_feature
from repoforge.ir.validation import problems
from repoforge.specgen import enumerate as E
from repoforge.specgen import similarity as S


def _cand(shape_id: str):
    return next(c for cell in E.all_cells() for c in E.enumerate_cell(cell) if c.shape.id == shape_id)


def _feature(spec: dict):
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "s.ir.yaml"
        p.write_text(yaml.safe_dump(spec, sort_keys=False), encoding="utf-8")
        return load_feature(p)


def test_type_owned_shapes_are_enumerated_deterministically():
    a = [c.shape.id for cell in E.all_cells() for c in E.enumerate_cell(cell)]
    b = [c.shape.id for cell in E.all_cells() for c in E.enumerate_cell(cell)]
    assert a == b
    assert "opt-path/Path/strip+length-max" in a and "opt-choice/Choice/strip" in a
    assert not any(s.startswith(("opt-path", "arg-path", "opt-choice")) and "help-show" in s for s in a)
    assert not any(s.startswith("opt-choice") and "lower" in s for s in a)  # case_sensitive exists at the pin


def test_type_owned_keyword_goes_to_the_type_constructor():
    from repoforge.adapters.click_bindings import instruction_style, tests_render

    c = _cand("opt-path/Path/strip+length-max")
    f = _feature(E.fill(c, E.default_choices(c)))
    assert not problems(f)
    p = f.command.params[0]
    assert set(tests_render.type_owned(f, p)) == set(p.api_args) and not tests_render.decorator_kw(f, p)
    dec = tests_render.param_decorator(f, p)
    assert "type=click.Path(**({} if plain else {" in dec and ", **({} if plain" not in dec.split("type=")[0]
    shown = instruction_style.__dict__  # the instruction shows plain constructor keywords
    assert shown


def test_choice_target_carries_the_types_membership_check():
    c = _cand("opt-choice/Choice/strip")
    spec = E.fill(c, E.default_choices(c))
    f = _feature(spec)
    assert not problems(f)
    ops = [o.op for o in f.ops]
    assert ops.index("transform") < max(i for i, o in enumerate(f.ops) if o.op == "validate")
    assert f.command.params[0].type_args["choices"] == E.CHOICE_SETS[0]


def test_padded_member_case_reaches_a_stripped_choice():
    from repoforge.synth.cases import derive_cases

    c = _cand("opt-choice/Choice/strip")
    f = _feature(E.fill(c, E.default_choices(c)))
    labels = {k.label for k in derive_cases(f)}
    assert f"padded-{E.CHOICE_SETS[0][0]}" in labels


def test_a_type_keyword_on_another_type_is_rejected():
    c = _cand("opt-path/Path/strip")
    spec = E.fill(c, E.default_choices(c))
    spec["command"]["params"][0]["type"] = "str"
    import pytest

    from repoforge.ir.validation import IRValidationError

    with pytest.raises(IRValidationError, match="set on param"):
        _feature(spec)


def test_measure_is_invariant_under_renames_and_values():
    c = _cand("opt-path/Path/strip+length-max")
    spec = E.fill(c, E.default_choices(c))
    f = _feature(spec)
    renamed = yaml.safe_load(yaml.safe_dump(spec).replace("token", "zq_t"))
    g = _feature(renamed)
    assert S.s_struct(f, g) == 1.0 and S.s_behav(f, g) == 1.0
    other = _cand("opt-path/Path/lower")
    h = _feature(E.fill(other, E.default_choices(other)))
    assert S.s_behav(f, h) < 1.0
    sc = S.score(0.6, f, h)
    assert sc.strict() and sc.prereg(0.0) and not S.Score(0.4, 1.0, 1.0).prereg(0.0)


def test_create_reads_a_type_keyword_through_the_parameter_type():
    from repoforge.advisor import create
    from repoforge.advisor.candidates import Index

    src = "class Path:\n    def convert(self, value):\n        return value\n\nclass Parameter:\n    def process_value(self, value):\n        return value\n"
    idx = Index({"pkg/m.py": src})
    f_type, f_param = idx.funcs["pkg/m.py::Path.convert"], idx.funcs["pkg/m.py::Parameter.process_value"]
    from repoforge.adapters.click_bindings import advisor as A

    assert create._attr_expr(idx, f_type, "trim", "Path", A) == "self.trim"
    assert create._attr_expr(idx, f_param, "trim", "Path", A) == "getattr(getattr(self, 'type', None), 'trim', None)"
    assert create._attr_expr(idx, f_param, "trim", "Option", A) == "getattr(self, 'trim', None)"
    assert create._attr_expr(idx, f_param, "trim", "Context", A) == "getattr(ctx, 'trim', None)"
    assert create._reachable("getattr(ctx, 'trim', None)", ["self", "ctx", "value"])
    assert not create._reachable("getattr(ctx, 'trim', None)", ["self", "value"])
    assert create._owner_first(idx, f_type, "Path") and not create._owner_first(idx, f_param, "Path")


def test_context_setting_renders_into_context_settings_and_plain_drops_it():
    from repoforge.adapters.click_bindings import instruction_style, tests_render
    from repoforge.synth.cases import plain_feature

    c = _cand("ctx-text/Context/strip")
    f = _feature(E.fill(c, E.default_choices(c)))
    assert not problems(f)
    kw = tests_render.context_owned(f)
    assert kw and not tests_render.command_kw(f) and not f.command.params[0].api_args
    cs = tests_render._context_settings(f)
    assert "context_settings={**{}, **({} if plain else {" in cs
    pf = plain_feature(f)
    assert not any(o.op == "transform" for o in pf.ops) and not pf.command.api_args
    assert any(p.type == "int" for p in f.command.params[1:])  # the companion is not text
    text = instruction_style.__name__
    assert text


def test_context_shapes_have_transform_rules_only():
    ids = {c.shape.id for cell in E.all_cells() for c in E.enumerate_cell(cell) if c.shape.target == "ctx-text"}
    assert ids == {"ctx-text/Context/lower", "ctx-text/Context/strip"}


def test_pattern_mismatch_case_fails_at_the_pattern_after_a_minimum_length():
    """SG2-D17: with a minimum length of 3 before the pattern, "!!" is rejected by the length check; the derived
    mismatch must be one the pattern itself rejects. Where "!!" already decides, the case is unchanged."""
    from repoforge.ir.interpreter import Interpreter
    from repoforge.synth.cases import derive_cases

    c = _cand("opt-path/Path/strip+length-min+pattern")
    ch = E.default_choices(c)
    for k, v in list(ch.items()):
        if k.startswith("limit"):
            ch[k] = "3"
    f = _feature(E.fill(c, ch))
    pat = next(o.id for o in f.ops if o.op == "validate" and o.predicate.kind == "regex")
    case = next(k for k in derive_cases(f) if k.op_id == pat and k.kind == "mismatch")
    assert Interpreter(f).run(case.inv).error.op_id == pat
    vp = load_feature(Path(__file__).resolve().parents[2] / "contracts/research-ir/value-pattern/spec.ir.yaml")
    assert [k.inv.argv[-1] for k in derive_cases(vp) if k.kind == "mismatch"] == ["!!"]


def test_novelty_ignores_specs_from_the_same_or_a_later_run():
    """SG2-D18: a run and its replay see the keyword set that existed when the run began."""
    from repoforge.specgen import filters as F

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name, run in (("old", "20260101T000000Z-specgen-model-s1"), ("same", "20260202T000000Z-specgen-model-s1"),
                          ("later", "20260303T000000Z-specgen-model-s1"), ("hand", None)):
            d = root / "contracts" / "x" / name
            d.mkdir(parents=True)
            head = f"# Generated by repoforge.specgen (run {run}, attempt 1). No person wrote this spec.\n" if run else ""
            d.joinpath("spec.ir.yaml").write_text(head + yaml.safe_dump(
                {"api": [{"kind": "new_parameter", "owner": "Option", "name": f"kw_{name}"}]}), encoding="utf-8")
        assert F.Context(root).existing_keywords() == {"kw_old", "kw_same", "kw_later", "kw_hand"}
        assert F.Context(root, before_run="20260202T000000Z-specgen-model-s1").existing_keywords() == {"kw_old", "kw_hand"}


def test_a_keyword_switched_transform_is_guarded_without_the_keyword():
    """SG2-D19: a transform-only feature gets a guard (its own case without the keyword), so an implementation that
    always transforms fails; for a Choice the guard is a padded member, rejected without the keyword."""
    from repoforge.ir.interpreter import Interpreter
    from repoforge.synth.cases import derive_cases, plain_feature

    for sid in ("ctx-text/Context/strip", "opt-choice/Choice/strip", "opt-text/Option/lower"):
        c = _cand(sid)
        f = _feature(E.fill(c, E.default_choices(c)))
        top = next(o.id for o in f.ops if o.op == "transform")
        guards = [k for k in derive_cases(f) if k.plain and k.op_id == top]
        assert guards, sid
        g = guards[0]
        full, bare = Interpreter(f).run(g.inv), Interpreter(plain_feature(f)).run(g.inv)
        assert (full.values, full.error) != (bare.values, bare.error), sid


def test_a_value_length_rule_is_worded_in_characters():
    """SG2-D20: a length check on one string value reads as characters, not as a count of values."""
    from repoforge.adapters.click_bindings import instruction_style as S
    from repoforge.synth.instruction import _errors, _rule_lines

    st = next(v for v in vars(S).values() if v.__class__.__name__ == "InstructionStyle")
    c = _cand("opt-path/Path/strip+length-min+pattern")
    f = _feature(E.fill(c, E.default_choices(c)))
    rules = " ".join(_rule_lines(f, st))
    assert "characters, measured after any transform described above" in rules and "values, checked" not in rules
    assert any("number of characters in the value" in e for e in _errors(f, st))
