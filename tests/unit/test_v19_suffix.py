"""v1.9 E6 `suffix` predicate (docs/v19/DESIGN.md §8): IR, interpreter, cases, mutants, menus, gap fit, Lean term.
Fixtures: tests/fixtures/v19/sx-*.ir.yaml (scripts/v19/make_fixtures.py; never tasks)."""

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
from repoforge.ir.interpreter import Interpreter, Invocation, suffix_ok
from repoforge.ir.models import Suffix
from repoforge.ir.validation import load_feature, problems
from repoforge.lean import spec_to_lean as S
from repoforge.synth.cases import derive_cases

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "v19"
NAMES = ("sx-data", "sx-strip-lower-text", "sx-arg-archive", "sx-multi-data", "sx-data-key")


def fx(name: str):  # noqa: ANN201
    return load_feature(FIX / f"{name}.ir.yaml")


def run(f, inv: Invocation):  # noqa: ANN001, ANN201
    return Interpreter(f).run(inv)


def test_ir_rules() -> None:
    with pytest.raises(ValidationError):
        Suffix(kind="suffix", values=())
    with pytest.raises(ValidationError):
        Suffix(kind="suffix", values=("json",))  # a suffix starts with a dot
    with pytest.raises(ValidationError):
        Suffix(kind="suffix", values=(".JSON",))  # and is lower-case
    for name in NAMES:
        assert problems(fx(name)) == [], name


def test_ends_with_one_of_the_suffixes_case_blind() -> None:
    f = fx("sx-data")
    d = f.param("spec").decls[-1]
    for ok in ("a.json", "b.yaml", "A.JSON", "x.Yaml", ".json"):
        assert run(f, Invocation(argv=(d, ok))).error is None, ok
    for bad in ("a.jsonx", "a.json.bak", "ajson", "a", "", "a.exe"):
        assert run(f, Invocation(argv=(d, bad))).error is not None, bad


def test_error_lists_the_suffixes() -> None:
    f = fx("sx-data")
    d = f.param("spec").decls[-1]
    assert ".json, .yaml" in run(f, Invocation(argv=(d, "a.exe"))).error.message


def test_after_strip_and_lower() -> None:
    f = fx("sx-strip-lower-text")
    d = f.param("target").decls[-1]
    assert run(f, Invocation(argv=(d, "  README.MD "))).values["target"] == "readme.md"


def test_each_item_of_a_repeatable_option() -> None:
    f = fx("sx-multi-data")
    p = f.param("spec")
    assert run(f, Invocation(env={p.envvar: "a.json,b.yaml"})).values["spec"] == ("a.json", "b.yaml")
    assert run(f, Invocation(env={p.envvar: "a.json,b.exe"})).error is not None


@settings(max_examples=300, deadline=None, derandomize=True)
@given(st.text(alphabet="abJSONjson.yamlYAML", max_size=10), st.sampled_from([".json", ".yaml"]))
def test_laws(prefix: str, sfx: str) -> None:
    pr = Suffix(kind="suffix", values=(".json", ".yaml"))
    assert suffix_ok(pr, prefix + sfx)  # S1
    assert suffix_ok(pr, prefix + sfx.upper())  # case-blind
    assert suffix_ok(Suffix(kind="suffix", values=(".json", ".yaml", ".toml")), prefix) >= suffix_ok(pr, prefix)  # S2


def test_cases_and_wrong_solutions() -> None:
    f = fx("sx-data")
    labels = {c.label for c in derive_cases(f)}
    for want in ("ends-yaml",  # "ends-json" is the same invocation as cli-only (deduplicated)
                 "upper-case-extension", "only-the-extension", "extension-with-more",
                 "extension-in-the-middle", "extension-without-dot", "no-dot", "extension-from-env",
                 "extension-from-config", "miss-from-config"):
        assert want in labels, want
    kinds = {m.kind for m in strength.wrong_candidates(f)}
    assert {"suffix-case", "drop-suffix", "suffix-anywhere", "suffix-dotless"} <= kinds


def test_menu_space_names_and_gap() -> None:
    assert "extensions" in MN.rules_for("type-opt") and "extensions" not in MN.rules_for("opt-text")
    assert space.legal("type-opt", ("strip", "lower", "extensions"))
    for bad in (("extensions", "pattern"), ("extensions", "one-of"), ("extensions", "units"),
                ("extensions", "value-map")):
        assert not space.legal("type-opt", bad), bad
    choice = {"target": "type-opt", "rules": [{"rule": "extensions", "suffixes": "archive"}]}
    assert naming.type_words(choice) == ["ArchiveFileName"]
    assert MN.choice_problems({**choice, "param_name": "target", "type_name": "Setting"},
                              MN.menu(lambda _n: True, lambda _n: True)) == []
    assert G.fit_problem("Flag value file completion with extensions", frozenset({"extensions"})) is None
    assert G.fit_problem("Flag value file completion with extensions", frozenset({"pattern"})) is not None
    gaps = [{"gap_id": "g", "name": "Flag value file completion with extensions", "scenario": "", "peers": []}]
    sch = CH.schema(MN.menu(lambda _n: True, lambda _n: True), gaps)
    assert set(sch["properties"]["rules"]["items"]["properties"]["suffixes"]["enum"]) == {"none", *MN.SUFFIX_SETS}


def test_pre_v19_typed_checks_unchanged() -> None:
    m = MN.menu(lambda _n: True, lambda _n: True)
    c = {"target": "type-opt", "param_name": "limit", "type_name": "Setting",
         "rules": [{"rule": "units", "unit": "duration"}, {"rule": "pattern", "name": "pattern"}]}
    assert [x["expected"] for x in MN.choice_problems(c, m) if x["node"] == "rules"] == ["only one of pattern / units"]


def test_lean_term() -> None:
    f = fx("sx-data")
    o = next(o for o in f.ops if o.op == "validate" and o.predicate.kind == "suffix")
    term = S.op_term(f, o, {p.name: i for i, p in enumerate(f.command.params)}, {x.id: i for i, x in enumerate(f.ops)})
    assert term.startswith(".validate") and "(.suffix [" in term and term.count("false") >= 3
