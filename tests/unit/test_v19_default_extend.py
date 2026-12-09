"""v1.9 E3 `default_rule` extend (docs/v19/DESIGN.md §5): IR, interpreter, cases, mutants, menus, gap fit, binding.
Fixtures: tests/fixtures/v19/df-*.ir.yaml (scripts/v19/make_fixtures.py; never tasks)."""

from __future__ import annotations

from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from repoforge.intent import chooser as CH
from repoforge.intent import gates as G
from repoforge.intent import menu as MN
from repoforge.intent import space, strength
from repoforge.ir.interpreter import Interpreter, Invocation
from repoforge.ir.validation import load_feature, problems
from repoforge.synth.cases import derive_cases, plain_feature

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "v19"
NAMES = ("df-multi", "df-type-lower", "df-type-oneof")


def fx(name: str):  # noqa: ANN201
    return load_feature(FIX / f"{name}.ir.yaml")


def run(f, inv: Invocation):  # noqa: ANN001, ANN201
    return Interpreter(f).run(inv)


def test_fixtures_valid_and_rules() -> None:
    for name in NAMES:
        assert problems(fx(name)) == [], name
    f = fx("df-multi")
    data = f.model_dump(mode="json")
    data["command"]["params"][0]["default"] = []
    from repoforge.ir.models import Feature
    assert any("non-empty list default" in x for x in problems(Feature.model_validate(data)))


def test_given_values_follow_the_default() -> None:
    f = fx("df-multi")
    d = f.param("tag").decls[-1]
    assert run(f, Invocation()).values["tag"] == ("alpha", "beta")
    out = run(f, Invocation(argv=(d, "x", d, "y")))
    assert out.values["tag"] == ("alpha", "beta", "x", "y") and out.sources["tag"] == "cli"
    assert run(f, Invocation(config={"tag": ["c"]})).values["tag"] == ("alpha", "beta", "c")
    assert run(f, Invocation(argv=(d, "x"), defaults={"tag": ["o"]})).values["tag"] == ("o", "x")


def test_without_the_keyword_given_values_replace_the_default() -> None:
    f = fx("df-multi")
    d = f.param("tag").decls[-1]
    assert run(plain_feature(f), Invocation(argv=(d, "x"))).values["tag"] == ("x",)


def test_default_items_go_through_the_type() -> None:
    f = fx("df-type-lower")
    d = f.param("spec").decls[-1]
    assert run(f, Invocation(argv=(d, "MiXeD"))).values["spec"] == ("alpha", "beta", "mixed")
    g = fx("df-type-oneof")
    p = g.param("spec")
    assert run(g, Invocation(env={p.envvar: "blue red"})).values["spec"] == ("red", "green", "blue", "red")
    assert run(g, Invocation(env={p.envvar: "pink"})).error is not None
    assert not space.legal("type-multi", ("one-of", "split-env", "default-extend"))


@settings(max_examples=150, deadline=None, derandomize=True)
@given(st.lists(st.sampled_from(["a", "b", "zz", "alpha"]), max_size=4))
def test_laws(given_items: list[str]) -> None:
    f = fx("df-multi")
    d = f.param("tag").decls[-1]
    argv = tuple(x for v in given_items for x in (d, v))
    out = run(f, Invocation(argv=argv)).values["tag"]
    if not given_items:
        assert out == ("alpha", "beta")  # nothing given: the default, unchanged
    else:
        assert out == ("alpha", "beta", *given_items)  # length = default + given, default first


def test_cases_guards_and_wrong_solutions() -> None:
    f = fx("df-multi")
    cases = derive_cases(f)
    labels = {c.label for c in cases}
    for want in ("nothing-given", "three-given",  # "one-given" is the same invocation as cli-only "given-from-env", "given-from-config",
                 "default-override-and-given"):  # "given-equals-a-default-item" = cli-only here (deduplicated)
        assert want in labels, want
    assert any(c.plain and c.label.startswith("without-keyword-") for c in cases)
    kinds = {m.kind for m in strength.wrong_candidates(f)}
    assert {"default-last", "default-replaced", "default-twice"} <= kinds


def test_menu_targets_and_gap() -> None:
    assert "default-extend" in MN.rules_for("opt-multi") and "default-extend" in MN.rules_for("type-multi")
    for t in ("opt-text", "type-opt", "type-arg", "arg-var"):
        assert "default-extend" not in MN.rules_for(t), t
    assert space.legal("type-multi", ("lower", "default-extend"))
    assert not space.legal("type-multi", ("default-extend",))  # a new type needs a rule of its own
    assert "opt-multi" in CH.V19_TARGETS
    assert G.fit_problem("Setting default values for processed options", frozenset({"default-extend"})) is None
    assert G.fit_problem("Setting default values for processed options", frozenset({"lower"})) is not None
    assert G.fit_problem("Combine multiple argument validation rules", frozenset({"pattern", "default-extend"}))
    assert MN.extend_default([{"rule": "one-of"}]) == ["red", "green"]
    assert MN.extend_default([{"rule": "extensions", "suffixes": "text"}]) == ["base.txt", "extra.md"]


def test_binding_text() -> None:
    from repoforge.adapters.click_bindings import v19
    from repoforge.synth.compile import read_pristine

    f = fx("df-multi")
    assert v19.predicted_sites(f) == {"default-extend": ["src/click/core.py::Option.process_value"]}
    _ = read_pristine  # the full binding is exercised against real click by scripts/v19 probes


def test_the_declared_default_passes_the_options_own_rules() -> None:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "v19"))
    import make_fixtures as MF  # noqa: E402

    from repoforge.intent import builder as B

    conf = MF.K.repo_conf("click")
    pin = {"adapter": "click", "commit": conf["pin"], "tag": conf["tag"]}

    def spec(*rules: str) -> dict:
        ch = {"target": "type-multi", "param_name": "spec", "type_name": "Fixturemode",
              "rules": [{"rule": r, "name": "extend_default"} if r == "default-extend" else {"rule": r} for r in rules]}
        s, _ = MN.assemble(ch, pin)
        return B.complete(s, "click")[0]

    for rules in (("key-value",), ("units",), ("length-max",), ("one-of",), ("extensions",), ("value-map",)):
        assert G.default_problems(spec(*rules, "default-extend")) == [], rules
    assert G.default_problems(spec("value-map", "range-max", "default-extend"))  # the gate stops it
    assert G.default_problems(spec("lower")) == []  # no default_rule: nothing checked
