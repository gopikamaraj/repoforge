"""v1.9 E5 `value_map` grammar (docs/v19/DESIGN.md §7): IR, interpreter, cases, mutants, menus, gap fit, binding
text, Lean translation. Fixtures: tests/fixtures/v19/vm-*.ir.yaml (scripts/v19/make_fixtures.py; never tasks)."""

from __future__ import annotations

from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from repoforge.intent import chooser as CH
from repoforge.intent import gates as G
from repoforge.intent import menu as MN
from repoforge.intent import naming, space, strength
from repoforge.ir.interpreter import Interpreter, Invocation, ascii_lower
from repoforge.ir.models import ValueMap
from repoforge.ir.validation import load_feature, problems
from repoforge.lean import spec_to_lean as S
from repoforge.synth.cases import derive_cases

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "v19"


def fx(name: str):  # noqa: ANN201
    return load_feature(FIX / f"{name}.ir.yaml")


def run(f, inv: Invocation):  # noqa: ANN001, ANN201
    return Interpreter(f).run(inv)


def test_ir_rules() -> None:
    with pytest.raises(ValidationError):
        ValueMap(kind="value_map", entries=(("low", 1),))  # at least two names
    with pytest.raises(ValidationError):
        ValueMap(kind="value_map", entries=(("Low", 1), ("high", 2)))  # names are lower-case
    for name in ("vm-levels", "vm-strip-sizes-range", "vm-lower-speeds-multi", "vm-arg-levels"):
        assert problems(fx(name)) == []


def test_names_map_to_numbers_case_blind() -> None:
    f = fx("vm-levels")
    d = f.param("level").decls[-1]
    assert run(f, Invocation(argv=(d, "medium"))).values["level"] == 5
    assert run(f, Invocation(argv=(d, "HIGH"))).values["level"] == 10
    for bad in ("zz", "", "1", "low "):
        assert run(f, Invocation(argv=(d, bad))).error is not None, bad


def test_a_number_of_the_table_passes_through() -> None:
    f = fx("vm-levels")
    assert run(f, Invocation(config={"level": 5})).values["level"] == 5
    assert run(f, Invocation(config={"level": 6})).error is not None


def test_strip_then_map_then_range() -> None:
    f = fx("vm-strip-sizes-range")
    d = f.param("size").decls[-1]
    assert run(f, Invocation(argv=(d, "  small "))).values["size"] == 1
    assert run(f, Invocation(argv=(d, "large"))).values["size"] == 3  # the maximum, inclusive
    assert run(f, Invocation(argv=(d, "huge"))).error is not None


def test_repeatable_option_maps_each_item() -> None:
    f = fx("vm-lower-speeds-multi")
    p = f.param("speed")
    assert run(f, Invocation(env={p.envvar: "slow, FAST"})).values["speed"] == (1, 4)


@settings(max_examples=200, deadline=None, derandomize=True)
@given(st.text(alphabet="lowmediuhgLOWMEDIUHG -x", max_size=8))
def test_law_case_blind_lookup(text: str) -> None:
    f = fx("vm-levels")
    d = f.param("level").decls[-1]
    a, b = run(f, Invocation(argv=(d, text))), run(f, Invocation(argv=(d, ascii_lower(text))))
    assert a.values == b.values and (a.error is None) == (b.error is None)


def test_cases_and_wrong_solutions() -> None:
    f = fx("vm-levels")
    labels = {c.label for c in derive_cases(f)}
    for want in ("name-medium", "name-high", "upper-case-name", "padded-name", "unknown-name",
                 "number-text", "number-from-config", "unmapped-number-from-config"):
        assert want in labels, want
    ids = [m.id for m in strength.wrong_candidates(f)]
    for kind in ("drop-map-entry", "shift-map-values", "map-miss-to-first", "case_sensitive"):
        assert any(kind.replace("_", "-") in i or kind in i for i in ids), kind


def test_menu_space_and_names() -> None:
    assert "value-map" in MN.rules_for("type-opt") and "value-map" not in MN.rules_for("opt-text")
    assert space.legal("type-opt", ("strip", "value-map", "range-max"))
    assert not space.legal("type-opt", ("value-map", "units"))
    assert not space.legal("type-opt", ("value-map", "pattern"))
    assert not space.legal("type-opt", ("range-max",))  # a range still needs a number-making rule
    choice = {"target": "type-opt", "rules": [{"rule": "strip", "name": "trim"}, {"rule": "value-map", "table": "sizes"}]}
    assert naming.type_words(choice) == ["Trimmed", "SizeScale"]
    assert MN.choice_problems({**choice, "param_name": "limit", "type_name": "Setting"},
                              MN.menu(lambda _n: True, lambda _n: True)) == []


def test_gap_fit_and_chooser_slots() -> None:
    assert G.fit_problem("Support foreign enum values", frozenset({"value-map"})) is None
    assert G.fit_problem("Support foreign enum values", frozenset({"one-of"})) is not None
    assert G.fit_problem("restrict values to custom enums", frozenset({"value-map"})) is None
    menu = MN.menu(lambda _n: True, lambda _n: True)
    gaps = [{"gap_id": "g1", "name": "Support foreign enum values", "scenario": "", "peers": ["x"]}]
    sch = CH.schema(menu, gaps)
    assert set(sch["properties"]["rules"]["items"]["properties"]["table"]["enum"]) == {"none", *MN.VALUE_MAPS}


def test_lean_term() -> None:
    f = fx("vm-levels")
    o = next(o for o in f.ops if o.op == "parse")
    term = S.op_term(f, o, {p.name: i for i, p in enumerate(f.command.params)}, {x.id: i for i, x in enumerate(f.ops)})
    assert ".valueMap [" in term and term.count("false") == 2
