"""v1.9 E1 `config_lookup` (docs/v19/DESIGN.md §3): IR, interpreter, cases, mutants, menus, chooser, gap fit, Lean
translation. Specs come from tests/fixtures/v19 (made by scripts/v19/make_fixtures.py; never tasks)."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from repoforge.intent import chooser as CH
from repoforge.intent import gates as G
from repoforge.intent import menu as MN
from repoforge.intent import space, strength
from repoforge.ir.interpreter import Interpreter, Invocation, Unsupported, config_paths, lookup_path
from repoforge.ir.models import ConfigLookup
from repoforge.ir.validation import load_feature, problems
from repoforge.lean import spec_to_lean as S
from repoforge.synth.cases import derive_cases

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "v19"


def fx(name: str):  # noqa: ANN201
    return load_feature(FIX / f"{name}.ir.yaml")


def value(f, inv: Invocation, param: str):  # noqa: ANN001, ANN201
    out = Interpreter(f).run(inv)
    assert out.error is None, out.error
    return out.values[f.param(param).key], out.sources[f.param(param).key]


# --- IR ------------------------------------------------------------------------------------------------------------


def test_needs_a_path_or_a_section() -> None:
    with pytest.raises(ValidationError):
        ConfigLookup(id="x", op="config_lookup", param="p")


def test_key_pattern_refuses_dots_and_spaces() -> None:
    with pytest.raises(ValidationError):
        ConfigLookup(id="x", op="config_lookup", param="p", path=("a.b",), path_keyword="k")
    with pytest.raises(ValidationError):
        ConfigLookup(id="x", op="config_lookup", param="p", section="a b", section_keyword="k")


@pytest.mark.parametrize("name", sorted(p.name.split(".")[0] for p in FIX.glob("*.ir.yaml")))
def test_fixtures_are_valid(name: str) -> None:
    assert problems(fx(name)) == []


# --- interpreter ---------------------------------------------------------------------------------------------------


def test_lookup_path() -> None:
    assert lookup_path({"a": {"b": 1}}, ("a", "b")) == (True, 1)
    assert lookup_path({"a": "text"}, ("a", "b")) == (False, None)  # a text on the way: absent
    assert lookup_path({"a": {"c": 1}}, ("a", "b")) == (False, None)
    assert lookup_path({}, ("a",)) == (False, None)


def test_path_wins_over_section_and_own_entry() -> None:
    f = fx("cfg-text-key-section")
    cfg = {"settings": {"region": "p"}, "common": {"region": "s"}, "region": "o"}
    assert value(f, Invocation(config=cfg), "region") == ("p", "config")
    assert value(f, Invocation(config={"common": {"region": "s"}, "region": "o"}), "region") == ("s", "config")
    assert value(f, Invocation(config={"region": "o"}), "region") == ("o", "config")


def test_section_first_order() -> None:
    f = fx("cfg-text-section-first")
    cfg = {"settings": {"region": "p"}, "common": {"region": "s"}}
    assert value(f, Invocation(config=cfg), "region") == ("s", "config")


def test_text_on_the_way_is_absent_not_an_error() -> None:
    f = fx("cfg-text-key-section")
    assert value(f, Invocation(config={"settings": "plain", "region": "o"}), "region") == ("o", "config")


def test_cli_and_env_beat_the_lookup_and_the_lookup_beats_the_default() -> None:
    f = fx("cfg-text-key-section")
    p = f.param("region")
    cfg = {"settings": {"region": "p"}}
    assert value(f, Invocation(argv=(p.decls[-1], "c"), config=cfg), "region")[0] == "c"
    if p.envvar:
        assert value(f, Invocation(env={p.envvar: "e"}, config=cfg), "region")[0] == "e"
    assert value(f, Invocation(config=cfg, defaults={"region": "d"}), "region")[0] == "p"


def test_mapping_values_are_outside_the_model() -> None:
    f = fx("cfg-text-key-section")
    with pytest.raises(Unsupported):
        Interpreter(f).run(Invocation(config={"settings": {"region": {"deeper": "x"}}}))
    with pytest.raises(Unsupported):
        Interpreter(f).run(Invocation(config={"region": {"x": 1}}))


def test_lookup_value_is_checked_like_any_other() -> None:
    f = fx("cfg-type-oneof-key")
    path = next(o for o in f.ops if o.op == "config_lookup").path
    cfg: dict = {}
    node = cfg
    for k in path[:-1]:
        node = node.setdefault(k, {})
    node[path[-1]] = "not-a-member"
    assert Interpreter(f).run(Invocation(config=cfg)).error is not None


def test_config_paths_order_and_unsplit_path() -> None:
    f = fx("cfg-text-key-section")
    o = next(o for o in f.ops if o.op == "config_lookup")
    p = f.param(o.param)
    assert config_paths(o, p) == [tuple(o.path), (o.section, p.key)]
    flat = o.model_copy(update={"split_path": False, "order": "section-first"})
    assert config_paths(flat, p) == [(o.section, p.key), (".".join(o.path),)]


# --- cases and wrong solutions -------------------------------------------------------------------------------------


def test_cases_cover_each_lookup_rule() -> None:
    labels = {c.label for c in derive_cases(fx("cfg-text-key-section"))}
    # (own-key-when-path-absent equals the existing config-only case; the deriver keeps one of the two)
    for want in ("path-only", "path-and-own-key", "path-through-a-text",
                 "path-prefix-without-key", "section-only", "section-and-own-key", "section-without-the-key",
                 "section-is-a-text", "path-and-section", "path-section-and-own", "cli-over-config",
                 "config-over-default"):
        assert want in labels, want


def test_wrong_solutions_for_the_op() -> None:
    ids = [m.id for m in strength.wrong_candidates(fx("cfg-text-key-section"))]
    for kind in ("drop-config-path", "drop-config-section", "swap-config-order", "own-entry-first",
                 "flat-config-path"):
        assert any(kind in i for i in ids), kind


def test_every_wrong_solution_disagrees_with_some_case() -> None:
    f = fx("cfg-text-key-section")
    cases = [c for c in derive_cases(f) if not c.plain]
    for m in strength.wrong_candidates(f):
        I = Interpreter(m.feature)
        differs = 0
        for c in cases:
            try:
                r = I.run(c.inv)
            except Unsupported:
                differs += 1
                continue
            if r.values != c.outcome.values or (r.error is None) != (c.outcome.error is None):
                differs += 1
        assert differs >= 2, m.id


# --- menus, chooser, gap fit ---------------------------------------------------------------------------------------


def test_config_rules_only_on_single_value_options() -> None:
    for t in ("opt-text", "opt-int", "type-opt"):
        assert {"config-key", "config-section"} <= set(MN.rules_for(t)), t
    for t in ("arg-text", "type-arg", "type-multi", "pair", "opt-multi"):
        assert not {"config-key", "config-section"} & set(MN.rules_for(t)), t


def test_legal_combinations() -> None:
    assert space.legal("opt-text", ("config-key", "config-section"))
    assert space.legal("opt-text", ("config-key",))
    assert not space.legal("type-opt", ("config-key",))  # a new type needs a rule of its own
    assert space.legal("type-opt", ("one-of", "config-key"))


def test_gap_fit_for_inheriting_arguments() -> None:
    gap = "Inheriting arguments from parent parsers"
    assert G.fit_problem(gap, frozenset({"config-section"})) is None
    assert G.fit_problem(gap, frozenset({"lower"})) is not None


def test_chooser_refuses_a_plain_target_without_a_new_rule() -> None:
    menu = MN.menu(lambda _n: True, lambda _n: True)
    gaps = [{"gap_id": "g1", "name": "Inheriting arguments from parent parsers", "scenario": "", "peers": ["x"]}]
    bad = CH.problems({"gap": "g1", "target": "opt-text", "rules": [{"rule": "lower"}]}, menu, gaps, [])
    assert bad and "only with a new rule" in bad[0]
    ok = CH.problems({"gap": "g1", "target": "opt-text", "rules": [{"rule": "config-section"}]}, menu, gaps, [])
    assert ok == []


def test_deterministic_chooser_ranks_a_new_operation_first() -> None:
    menu = MN.menu(lambda _n: True, lambda _n: True)
    gaps = [{"gap_id": "g1", "name": "Inheriting arguments from parent parsers", "scenario": "", "peers": ["x"]},
            {"gap_id": "g2", "name": "Restrict values to custom enums", "scenario": "", "peers": ["x", "y"]}]
    ranked = CH.ranked(menu, gaps, [], [], [], lambda c: ("f", len(c["rules"])), {})
    assert ranked and {r["rule"] for r in ranked[0]["rules"]} & MN.V19_RULES
    assert all(r.get("key") in MN.CONFIG_KEYS for c in ranked for r in c["rules"] if r["rule"] == "config-key")


def test_schema_offers_the_new_slots() -> None:
    menu = MN.menu(lambda _n: True, lambda _n: True)
    gaps = [{"gap_id": "g1", "name": "Inheriting arguments from parent parsers", "scenario": "", "peers": []}]
    sch = CH.schema(menu, gaps)
    item = sch["properties"]["rules"]["items"]["properties"]
    assert set(item["key"]["enum"]) == {"none", *MN.CONFIG_KEYS}
    assert "opt-text" in sch["properties"]["target"]["enum"]


# --- Lean translation ----------------------------------------------------------------------------------------------


def test_lean_terms() -> None:
    f = fx("cfg-text-key-section")
    pidx = {p.name: i for i, p in enumerate(f.command.params)}
    oidx = {o.id: i for i, o in enumerate(f.ops)}
    o = next(o for o in f.ops if o.op == "config_lookup")
    term = S.op_term(f, o, pidx, oidx)
    assert term.startswith(".configLookup ") and term.endswith(" false")
    t = S.input_term(f, Invocation(config={"settings": {"region": "p"}, "region": "o"}))
    assert "cfgTree := " in t and "config := " in t
    assert S.config_leaves({"a": {"b": 1}, "c": 2}) == [(("a", "b"), 1), (("c",), 2)]
    with pytest.raises(S.Unmodelled):
        S.config_leaves({"a": {}})


def test_specs_without_the_op_translate_as_before() -> None:
    # no cfgTree for a spec without config_lookup (existing modules stay byte-identical; see scripts/v19/regress.py)
    from repoforge.ir.models import Feature

    f = fx("cfg-text-key-section")
    data = f.model_dump(mode="json", exclude_none=True)
    data["ops"] = [o for o in data["ops"] if o["op"] != "config_lookup"]
    g = Feature.model_validate(data)
    assert "cfgTree" not in S.input_term(g, Invocation(config={"region": "o"}))


# --- binding sites and the fixture without the keywords (V19-D10, V19-D11) ----------------------------------------


def test_predicted_sites_are_the_bindings_sites() -> None:
    from repoforge.adapters.click_bindings import v19

    sites = v19.predicted_sites(fx("cfg-text-key-section"))  # a plain option: the two lookup sites only
    assert sorted(x for v in sites.values() for x in v) == ["src/click/core.py::Option._config_paths",
                                                             "src/click/core.py::Option.consume_value"]
    assert v19.predicted_sites(load_feature(FIX.parent.parent.parent / "examples" / "factory-set" / "colorname"
                                            / "contract" / "spec.ir.yaml")) == {}


def test_plain_fixture_keeps_the_new_types_behaviour() -> None:
    from repoforge.synth.cases import plain_feature

    f = fx("cfg-type-oneof-key")
    pf = plain_feature(f)
    assert any(o.op == "validate" for o in pf.ops) and not any(o.op == "config_lookup" for o in pf.ops)
    guards = [c for c in derive_cases(f) if c.plain]
    cfg = {o.id for o in f.ops if o.op == "config_lookup"}
    assert guards and all(c.op_id in cfg for c in guards)


def test_a_new_operation_answers_its_own_gap() -> None:
    menu = MN.menu(lambda _n: True, lambda _n: True)
    gaps = [{"gap_id": "g1", "name": "Inheriting arguments from parent parsers", "scenario": "", "peers": ["x"]},
            {"gap_id": "g2", "name": "Combine multiple argument validation rules", "scenario": "", "peers": ["x"]}]
    ranked = CH.ranked(menu, gaps, [], [], [], lambda c: ("f", len(c["rules"])), {})
    for c in ranked:
        if {r["rule"] for r in c["rules"]} & MN.V19_RULES:
            assert c["gap"] == "g1", c
