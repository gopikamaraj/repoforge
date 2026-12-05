"""Tier promotion: the ``wrap_bulleted_list`` op's laws (Hypothesis), its deriver and mutants, and the function
surface's binding rules. No model, no network."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from repoforge.ir import extensions
from repoforge.ir.extensions.wrap_bulleted_list import deriver, laws, mutants
from repoforge.ir.extensions.wrap_bulleted_list.semantics import render, wrap_item
from repoforge.ir.function import BindError, FunctionSpec, Unsupported, bind, call

ROOT = Path(__file__).resolve().parents[2]
PKG = ROOT / "src" / "repoforge" / "ir" / "extensions" / "wrap_bulleted_list"


def spec(first: object = "- ", rest: object = "  ") -> FunctionSpec:
    return FunctionSpec.model_validate({
        "id": "law", "owner": "lib", "name": "fmt",
        "params": [{"name": "items", "type": "list[str]"},
                   {"name": "width", "type": "int", "default": 20, "has_default": True},
                   {"name": "bullet", "type": "str", "default": "-", "has_default": True}],
        "ops": [{"id": "r", "ext": "wrap_bulleted_list",
                 "args": {"items": {"arg": "items"}, "max_width": {"arg": "width"},
                          "bullet_prefix": first, "indent_prefix": rest}}],
        "returns": "r"})


def test_package_has_every_part() -> None:
    for part in ("schema.py", "semantics.py", "deriver.py", "mutants.py", "laws.py", "PROPOSAL.md", "__init__.py"):
        assert (PKG / part).is_file(), part
    op = extensions.get_function_op("wrap_bulleted_list")
    assert op.name == "wrap_bulleted_list" and op.status in ("provisional", "confirmed")
    assert set(op.provenance) >= {"schema.py", "semantics.py", "deriver.py", "mutants.py", "laws.py"}
    for py in PKG.glob("*.py"):
        text = py.read_text(encoding="utf-8")
        assert "import click" not in text and "from click" not in text, py


# --- laws -------------------------------------------------------------------------------------------------------


@settings(max_examples=150, deadline=None)
@given(xs=laws.item_lists, w=laws.widths)
def test_l1_determinism(xs, w) -> None:
    s = spec()
    a = call(s, (xs,), {"width": w})
    assert a == call(s, (xs,), {"width": w}) == call(copy.deepcopy(s), (list(xs), w))


@settings(max_examples=150, deadline=None)
@given(xs=st.lists(laws.items, min_size=1, max_size=4), ys=st.lists(laws.items, min_size=1, max_size=4),
       w=laws.widths, f=laws.prefixes, r=laws.prefixes)
def test_l2_blocks_concatenate_and_permute(xs, ys, w, f, r) -> None:
    assert render(xs + ys, w, f, r) == render(xs, w, f, r) + "\n" + render(ys, w, f, r)
    assert render(ys + xs, w, f, r) == render(ys, w, f, r) + "\n" + render(xs, w, f, r)


@settings(max_examples=200, deadline=None)
@given(x=laws.items, w=laws.widths, f=laws.prefixes, r=laws.prefixes)
def test_l3_width(x, w, f, r) -> None:
    assert laws.width_ok(wrap_item(x, w, f, r), w, f, r)


@settings(max_examples=200, deadline=None)
@given(x=laws.items, w=laws.widths, f=laws.prefixes, r=laws.prefixes)
def test_l4_words_preserved(x, w, f, r) -> None:
    assert laws.strip_prefixes(wrap_item(x, w, f, r), f, r) == x.split()


@settings(max_examples=200, deadline=None)
@given(ws=st.lists(laws.words, min_size=2, max_size=6), f=laws.prefixes, r=laws.prefixes)
def test_l5_boundary(ws, f, r) -> None:
    x = " ".join(ws)
    exact = len(f) + len(x)
    assert wrap_item(x, exact, f, r) == [f + x]
    assert len(wrap_item(x, exact - 1, f, r)) >= 2


@given(w=laws.widths, f=laws.prefixes, r=laws.prefixes)
def test_l6_empty(w, f, r) -> None:
    assert render([], w, f, r) == ""


# --- deriver and mutants ------------------------------------------------------------------------------------------


def test_deriver_cases_are_distinct_and_run() -> None:
    s = spec()
    cases = deriver.derive(s)
    assert len(cases) >= 10 and len({i for i, _ in cases}) == len(cases)
    outs = {i: call(s, (), k) for i, k in cases}
    assert outs["empty-list"] == "" and "\n" not in outs["exact-fit"] and "\n" in outs["one-over"]
    assert "supercalifragilistic" in outs["long-word"].splitlines()[1]


def test_every_mutant_is_observable_on_derived_cases() -> None:
    s = spec()
    o = json.loads(s.model_dump_json())["ops"][0]
    ms = mutants.mutations(o)
    assert len(ms) >= 2
    for kind, _, args in ms:
        m = FunctionSpec.model_validate({**json.loads(s.model_dump_json()), "ops": [{**o, "args": args}]})
        diff = [i for i, k in deriver.derive(s) if call(s, (), k) != call(m, (), k)]
        assert diff, f"mutant {kind} is not observed by any derived case"


# --- the function surface ---------------------------------------------------------------------------------------


def test_bind_follows_python_rules() -> None:
    s = spec()
    assert bind(s, (["a"], 5)) == {"items": ["a"], "width": 5, "bullet": "-"}
    with pytest.raises(BindError):
        bind(s, ())
    with pytest.raises(BindError):
        bind(s, (["a"],), {"items": ["b"]})
    with pytest.raises(BindError):
        bind(s, (["a"],), {"colour": 1})
    with pytest.raises(Unsupported):
        bind(s, (["a"], "5"))


def test_f1_concatenated_prefix() -> None:
    s = spec(first={"concat": [{"arg": "bullet"}, " "]})
    assert call(s, (["a b c"], 4), {"bullet": "*"}) == "* a\n  b\n  c"
    assert call(s, (["x"],)) == "- x"
    with pytest.raises(Unsupported):
        call(spec(first={"concat": [{"arg": "width"}]}), (["x"],))
