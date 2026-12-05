"""Step 3c: structured cases (C3a pattern + C3b JSON values, rendered by code), duplicate dropping,
code-derived boundary inputs, E3 replacement, and the tuning switches."""

from __future__ import annotations

from typing import Any

import pytest

from repoforge.drafting.local_flow.models import CallPattern, CaseValues
from repoforge.drafting.local_flow.render import Case, render_module
from repoforge.drafting.local_flow.structured import (boundary_inputs, dedupe, pattern_problems, py_value,
                                                      render_item, values_problems)
from repoforge.generation import checks


class _Adapter:
    module, source_root = "pkg", "src"
    local_test_header = "import re\n\nimport pytest\n\nimport {module}\n"
    local_cli_invoke = "Runner().invoke(cli, {args}, input={input})"
    test_import_roots = ("pytest", "pkg")


PIN = {"pkg": {"Thing", "echo", "BadThing"}, "pkg.core": {"Thing", "echo", "BadThing"}}
IMP = {k: sorted(v) for k, v in PIN.items()}
CALL = CallPattern(type="call", setup="", expr="pkg.wrap({text}, width={width})",
                   slots=[{"name": "text"}, {"name": "width"}])


def _cv(kind: str = "normal", text: Any = "a b", width: Any = 3, expected: dict | None = None) -> CaseValues:
    return CaseValues(kind=kind, slots={"text": text, "width": width},
                      expected=expected or {"kind": "returns", "value": ["a", "b"]})


def _vp(cases: list[CaseValues], kinds: list[str] | None = None, p: CallPattern = CALL) -> str:
    return " | ".join(values_problems(cases, p, "R1", kinds or ["normal"], _Adapter(), "pkg", IMP, ["pkg.wrap"], PIN,
                                      ["pkg.wrap"]))


# --- rendering: the old C3 faults cannot be written ---------------------------------------------

def test_json_values_render_to_python_literals_and_an_expression_from_the_pattern() -> None:
    item = render_item(CALL, _cv(text="x\ny", width=None, expected={"kind": "returns", "value": {"k": [1, True, None]}}))
    assert item.expr == "pkg.wrap('x\\ny', width=None)"
    assert item.expect.value == "{'k': [1, True, None]}"
    assert py_value({"py": "pkg.Thing(1)"}) == "pkg.Thing(1)"
    b = render_item(CALL, _cv(expected={"kind": "returns_bytes", "text": "é"}))
    assert b.expect.value == repr("é".encode())
    r = render_item(CALL, _cv(kind="invalid", expected={"kind": "raises", "exception": "pkg.BadThing",
                                                        "message_fragment": "too narrow"}))
    assert (r.expect.raises, r.expect.match) == ("pkg.BadThing", "too narrow")
    src = render_module([Case("R1-normal-1", "R1", "normal", "public", item)], _Adapter(), "pkg", IMP, {"wrap"})
    compile(src, "t.py", "exec")


def test_cli_patterns_render_args_and_stdin_as_text() -> None:
    p = CallPattern(type="cli", command="@pkg.command()\ndef cli():\n    pkg.echo('{word}')", args=["--n", "{n}"],
                    input_slot="stdin", slots=[{"name": "word"}, {"name": "n"}, {"name": "stdin"}])
    item = render_item(p, CaseValues(kind="normal", slots={"word": "hi", "n": 3, "stdin": "y\n"},
                                     expected={"kind": "cli", "exit_code": 0, "output_fragment": "hi"}))
    assert item.args == ["--n", "3"] and item.input == "y\n" and item.expect.output_contains == ["hi"]
    assert "pkg.echo('hi')" in item.command  # a slot written inside quotes becomes one string literal


# --- C3a and C3b checks ------------------------------------------------------------------------

def test_pattern_checks_slots_names_and_mocks() -> None:
    def pp(p: CallPattern) -> str:
        return " | ".join(pattern_problems(p, "R1", _Adapter(), "pkg", IMP, ["pkg.wrap"], PIN, ["pkg.wrap"]))

    assert pp(CALL) == ""
    assert "undeclared slots ['width']" in pp(CallPattern(type="call", expr="pkg.wrap({text}, {width})",
                                                          slots=[{"name": "text"}]))
    assert "not used" in pp(CallPattern(type="call", expr="pkg.wrap(1)", slots=[{"name": "text"}]))
    assert "needs 'expr'" in pp(CallPattern(type="call", expr=" ", slots=[]))
    assert "does not exist" in pp(CallPattern(type="call", expr="pkg.nope({x})", slots=[{"name": "x"}]))
    assert "do not patch or mock" in pp(CallPattern(type="call", setup="from unittest.mock import patch",
                                                    expr="patch('pkg.wrap', {x})", slots=[{"name": "x"}]))


def test_values_must_fill_every_slot_and_cover_the_kinds() -> None:
    assert _vp([_cv()]) == ""
    assert "fill exactly the slots" in _vp([CaseValues(kind="normal", slots={"text": "a"},
                                                       expected={"kind": "returns", "value": 1})])
    assert "missing ['boundary']" in _vp([_cv()], ["normal", "boundary"])
    assert "not 'cli'" in _vp([_cv(expected={"kind": "cli", "exit_code": 0})])
    te = _cv(kind="normal", expected={"kind": "raises", "exception": "TypeError"})
    assert "also what the current code raises" in _vp([te])


# --- Stage 2: duplicates are dropped by code; Stage 1.3: boundary inputs ---------------------------

def test_duplicates_are_dropped_not_rejected() -> None:
    kept, dropped = dedupe([_cv(), _cv(kind="boundary"), _cv(width=4)])
    assert [c.slots["width"] for c in kept] == [3, 4] and dropped == [1]


def test_boundary_inputs_only_for_numbers_the_rule_states_and_for_lists() -> None:
    normal = _cv(text=["a", "b"], width=10)
    got = boundary_inputs(normal, "given a width of 10, when wrapping, then lines have at most 10 characters", [normal])
    assert {"text": ["a", "b"], "width": 9} in got and {"text": ["a", "b"], "width": 11} in got
    got2 = boundary_inputs(_cv(text=["a", "b"], width=7), "then each item is on its own line", [])
    assert got2 == [{"text": [], "width": 7}, {"text": ["a"], "width": 7}]


# --- E3 replaces a case once instead of failing the idea -----------------------------------------

def test_e3_replaces_a_case_once_when_a_drop_would_break_coverage() -> None:
    from repoforge.drafting.local_flow.flow import IdeaFailed, IdeaRun, LocalFlow
    from repoforge.drafting.local_flow.tuning import tuning_for

    flow = LocalFlow.__new__(LocalFlow)
    flow.tuning, flow._replaced = tuning_for("cases"), set()
    new_item = render_item(CALL, _cv(width=5))
    flow._one_case = lambda rid, kind, problem, cases: (new_item, {"text": "a b", "width": 5})  # type: ignore[method-assign]
    c = Case("R1-normal-1", "R1", "normal", "public", render_item(CALL, _cv()))
    run = IdeaRun(idea={})
    cases = [c]
    flow._drop(run, cases, c, "arbitration: ambiguous", 1, {("R1", "normal")})
    assert cases == [c] and c.origin == "replaced" and c.item is new_item and run.replaced[0]["replaced"]
    with pytest.raises(IdeaFailed, match="E3"):  # only once per (rule, kind): now the limits apply
        flow._drop(run, cases, c, "arbitration: ambiguous", 1, {("R1", "normal")})
    off = LocalFlow.__new__(LocalFlow)
    off.tuning, off._replaced = tuning_for("none"), set()
    with pytest.raises(IdeaFailed):  # Step 3b behaviour unchanged
        off._drop(IdeaRun(idea={}), [c], c, "x", 1, {("R1", "normal")})


# --- switches ---------------------------------------------------------------------------------

def test_tuning_profiles() -> None:
    from repoforge.drafting.local_flow.tuning import tuning_for

    none, cases, all_ = tuning_for("none"), tuning_for("cases"), tuning_for("all")
    assert not none.structured_cases and none.reference_best_of == 3 and none.keep_alive is None
    assert cases.structured_cases and cases.case_repair and not cases.body_only_reference
    assert all_.body_only_reference and all_.reference_best_of == 6 and all_.keep_alive == "30m"
    assert tuning_for("all", reference_best_of=4).reference_best_of == 4
    with pytest.raises(ValueError):
        tuning_for("fast")


def test_rendered_structured_cases_keep_their_rule_tags() -> None:
    cases = [Case("R1-normal-1", "R1", "normal", "public", render_item(CALL, _cv()), slots={"text": "a b", "width": 3})]
    src = render_module(cases, _Adapter(), "pkg", IMP, {"wrap"})
    assert checks.rule_tags_of(src) == {"test_r1_normal_1": [("R1", "normal")]}
    assert cases[0].as_dict()["slots"] == {"text": "a b", "width": 3}


# --- Stage 3: skeleton by code, body by the model; best-of-N then repair from the best ---------------

def _pkg(tmp_path):  # type: ignore[no-untyped-def]
    from pathlib import Path

    root = Path(tmp_path)
    (root / "src" / "pkg").mkdir(parents=True)
    (root / "src" / "pkg" / "fmt.py").write_text(
        "import functools\n\n\ndef helper(x):\n    return x\n\n\n@functools.lru_cache(None)\ndef wrap(text, width=3):\n"
        "    return [text]\n", encoding="utf-8")
    study = {"module": "pkg", "api": {"pkg.fmt": {"path": "src/pkg/fmt.py"}}}
    return root, study


def test_skeleton_for_a_new_function_and_for_an_existing_one(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from repoforge.drafting.local_flow.models import ApiDraft
    from repoforge.drafting.local_flow.reference3c import assemble, plan_skeleton

    root, study = _pkg(tmp_path)
    new = ApiDraft.model_validate({"items": [{"name": "pkg.shout", "kind": "function", "signature": "def shout(t: str) -> str",
                                              "summary": "upper-case t"}]})
    sk = plan_skeleton(new, root, study, ["src/pkg/fmt.py"], ["helper"], ["R1: then returns 'A'"], ["`pkg.shout('a')` returns `'A'`."])
    assert sk and sk.op == "insert_after_symbol" and sk.symbol == "helper" and sk.head == "def shout(t: str) -> str:"
    src = assemble(sk, "return t.upper()")
    compile(src, "x.py", "exec")
    assert '"""upper-case t' in src and "Rules:" in src and src.rstrip().endswith("return t.upper()")
    changed = ApiDraft.model_validate({"items": [{"name": "pkg.fmt.wrap", "kind": "parameter",
                                                  "signature": "def wrap(text, width=3, sep=' '):", "summary": "wraps text"}]})
    sk2 = plan_skeleton(changed, root, study, ["src/pkg/fmt.py"], ["wrap"], ["R1"], [])
    assert sk2 and sk2.op == "replace_symbol" and sk2.symbol == "wrap"
    assert sk2.head.splitlines() == ["@functools.lru_cache(None)", "def wrap(text, width=3, sep=' '):"]
    # a body that repeats the def line and docstring is unwrapped
    again = assemble(sk2, "def wrap(text, width=3, sep=' '):\n    '''doc'''\n    return [text]")
    assert again.count("def wrap") == 1 and again.rstrip().endswith("return [text]")
    cls = ApiDraft.model_validate({"items": [{"name": "pkg.Thing", "kind": "class", "signature": "class Thing:",
                                              "summary": "a new thing"}]})
    assert plan_skeleton(cls, root, study, ["src/pkg/fmt.py"], ["helper"], [], []) is None  # classes: edits mode


def test_whitespace_detail_shows_hidden_characters_and_the_first_difference() -> None:
    from repoforge.drafting.local_flow.reference3c import whitespace_detail

    d = whitespace_detail(r"'- a\n- b'", r"AssertionError: expected '- a\n- b', got '- a\n-  b'" + "\nassert x == y")
    assert d and "-·a↵-·b" in d and "-·a↵-··b" in d and "first difference at index 6" in d
    assert "repr 3" in (whitespace_detail("3", "AssertionError: expected 3, got 4\nassert 4 == 3") or "")
    assert whitespace_detail("raises ValueError", "x") is None


def test_best_of_n_then_repair_from_the_best_with_its_own_code(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from repoforge.drafting.local_flow.models import BodyDraft
    from repoforge.drafting.local_flow.reference3c import Skeleton, draft_reference_v2

    root, _ = _pkg(tmp_path)
    sk = Skeleton("src/pkg/fmt.py", "insert_after_symbol", "helper", "def shout(t):", "doc", "shout")
    bodies = ["return t", "return t.lower()", "return t.upper() + '!'", "return t.upper()"]
    seen: list[dict] = []

    class Runner:
        def call(self, step, fields, output, **kw):  # type: ignore[no-untyped-def]
            seen.append({"step": step, **fields})
            return BodyDraft(body=bodies.pop(0)), None, {"step": step}

        def _log(self, entry):  # type: ignore[no-untyped-def]
            pass

    class Run:
        def __init__(self, ok: bool, msg: str = "") -> None:
            self.applied, self.collection_errors, self.output_tail = True, [], ""
            self.tests = {"test_r1_normal_1": ("PASSED", None, "") if ok else ("FAILED", "AssertionError", msg)}

    class Checker:
        def run(self, label, patch, harness):  # type: ignore[no-untyped-def]
            text = patch.decode()
            return Run("t.upper()" in text and "'!'" not in text, "AssertionError: expected 'A', got 'a'\nassert")

    pub = [Case("R1-normal-1", "R1", "normal", "public", render_item(CALL, _cv(expected={"kind": "returns", "value": "A"})))]
    res = draft_reference_v2(runner=Runner(), fields={}, base=root, editable=("src/pkg",), export_names=[], public=pub,
                             checker=Checker(), adapter=_Adapter(), pkg="pkg", importable=IMP, new_idents=set(),
                             pin_names={"pkg": set(), "pkg.fmt": {"helper", "wrap"}}, label="t", best_of=3,
                             skeleton=sk, show_whitespace=True)
    assert res.ok and b"return t.upper()" in res.patch and res.calls == 4
    assert [s["step"] for s in seen] == ["D-body"] * 4 and "<BODY>" in seen[0]["skeleton"]
    assert seen[3]["previous"] in ("return t", "return t.lower()", "return t.upper() + '!'")  # repaired from a candidate
    assert "whitespace shown" in seen[3]["feedback"]


def test_a_body_indented_as_if_inside_the_function_is_reindented_by_code() -> None:
    from repoforge.drafting.local_flow.models import BodyDraft

    seen = "lines = t.splitlines()\n    out = []\n    for x in lines:\n        out.append(x)\n    return out"
    assert BodyDraft(body=seen).body == "lines = t.splitlines()\nout = []\nfor x in lines:\n    out.append(x)\nreturn out"
    fine = "for x in y:\n    print(x)\nreturn 1"
    assert BodyDraft(body=fine).body == fine  # a body that parses is never changed
    with pytest.raises(ValueError, match="not valid Python"):
        BodyDraft(body="return (")


def test_a_python_literal_inside_a_json_string_is_unwrapped() -> None:
    from repoforge.drafting.local_flow.structured import unquote

    item = render_item(CALL, _cv(text="'a b'", expected={"kind": "returns", "value": "'  k1: v1'"}))
    assert item.expr == "pkg.wrap('a b', width=3)" and item.expect.value == "'  k1: v1'"
    assert unquote("'x") == "'x" and unquote("it's") == "it's" and unquote(3) == 3


def test_structured_value_cases_compare_tuples_as_lists() -> None:
    item = render_item(CALL, _cv(expected={"kind": "returns", "value": [["-a"], "/tmp"]}))
    structured = Case("R1-normal-1", "R1", "normal", "public", item, slots={"text": "a b", "width": 3})
    free = Case("R1-normal-2", "R1", "normal", "public", item)
    src = render_module([structured, free], _Adapter(), "pkg", IMP, {"wrap"})
    assert "actual = json_like(pkg.wrap('a b', width=3))" in src and "actual = (pkg.wrap('a b', width=3))" in src
    from repoforge.drafting.local_flow.render import LOCAL_HARNESS

    ns: dict = {}
    exec(LOCAL_HARNESS, ns)
    assert ns["json_like"]((["-a"], "/tmp")) == [["-a"], "/tmp"]
