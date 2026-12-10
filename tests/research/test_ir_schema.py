"""Phase 0: IR schema and graph validation."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from repoforge.ir import OP_KINDS, Feature, IRValidationError, load_feature, problems
from repoforge.ir.validation import topo_order

ROOT = Path(__file__).resolve().parents[2]
SPECS = sorted((ROOT / "specs" / "click").rglob("*.ir.yaml"))


def base(**over):
    data = {
        "id": "demo",
        "kind": "feature",
        "title": "t",
        "summary": "s",
        "repo": {"adapter": "click", "commit": "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"},
        "command": {"params": [
            {"name": "a", "decls": ["--a"], "kind": "flag", "type": "bool", "envvar": "A"},
            {"name": "b", "decls": ["--b"], "kind": "flag", "type": "bool"},
        ]},
        "ops": [
            {"id": "ab", "op": "conflict", "params": ["a", "b"], "on_error": "msg"},
            {"id": "msg", "op": "format_error", "error_class": "usage",
             "template": "{x} vs {y}", "fields": {"x": "first.opts", "y": "second.opts"}},
        ],
    }
    data.update(over)
    return data


def test_catalogue_is_phase0_ten_plus_logged_phase1_additions():
    from repoforge.ir.models import PHASE0_OP_KINDS, PHASE1_OP_KINDS

    assert len(PHASE0_OP_KINDS) == 10
    assert set(PHASE0_OP_KINDS) == {"read_source", "resolve_precedence", "parse", "validate", "conflict",
                                    "require_together", "accumulate", "transform", "format_error", "record_state"}
    log = (Path(__file__).resolve().parents[2] / "docs" / "research" / "phase1" / "catalogue-changes.md").read_text(
        encoding="utf-8")
    for op in PHASE1_OP_KINDS:
        assert f"`{op}`" in log, f"Phase 1 operation {op} is not logged in catalogue-changes.md"
    from repoforge.ir.models import PHASE2_OP_KINDS

    log2 = (Path(__file__).resolve().parents[2] / "docs" / "research" / "phase2" / "catalogue-changes.md").read_text(
        encoding="utf-8")
    for op in PHASE2_OP_KINDS:
        assert f"`{op}`" in log2, f"Phase 2 operation {op} is not logged in phase2/catalogue-changes.md"
    from repoforge.ir.effects import catalogue_kinds
    from repoforge.ir.models import V19_OP_KINDS

    design = (Path(__file__).resolve().parents[2] / "docs" / "v19" / "DESIGN.md").read_text(encoding="utf-8")
    for op in V19_OP_KINDS:
        assert f"`{op}`" in design, f"v1.9 operation {op} is not designed in docs/v19/DESIGN.md"
    assert OP_KINDS == PHASE0_OP_KINDS + PHASE1_OP_KINDS + PHASE2_OP_KINDS + V19_OP_KINDS
    # the core's OP_KINDS is pinned by the operations catalogue's hash (models.py must stay byte-identical), so it
    # lacks v1.9's default_rule; the catalogue's authoritative list is the Operation union
    assert catalogue_kinds() == OP_KINDS + ("default_rule",)
    assert "`default_rule`" in design  # designed in DESIGN.md §5 (E3)


def test_minimal_feature_is_valid():
    assert problems(Feature.model_validate(base())) == []


@pytest.mark.parametrize("spec", SPECS, ids=lambda p: p.name)
def test_every_checked_in_spec_validates(spec):
    load_feature(spec)


def test_unknown_operation_kind_is_rejected():
    data = base()
    data["ops"].append({"id": "x", "op": "explode"})
    with pytest.raises(ValidationError):
        Feature.model_validate(data)


def test_unknown_keys_are_rejected():
    data = base()
    data["ops"][0]["surprise"] = 1
    with pytest.raises(ValidationError):
        Feature.model_validate(data)


def test_unknown_param_reference():
    data = base()
    data["ops"][0]["params"] = ["a", "zzz"]
    assert any("'zzz' is not a parameter" in p for p in problems(Feature.model_validate(data)))


def test_cycle_is_detected():
    data = base()
    data["ops"] = [
        {"id": "r", "op": "read_source", "param": "a", "source": "cli"},
        {"id": "s", "op": "resolve_precedence", "param": "a", "order": ["cli"], "after": ["r"]},
        {"id": "t1", "op": "transform", "param": "a", "fn": {"kind": "strip"}, "after": ["s", "t2"]},
        {"id": "t2", "op": "transform", "param": "a", "fn": {"kind": "lower"}, "after": ["t1"]},
    ]
    found = problems(Feature.model_validate(data))
    assert any("cycle" in p for p in found)


def test_typed_edges_are_checked():
    data = base()
    data["ops"] = [
        {"id": "r", "op": "read_source", "param": "a", "source": "cli"},
        # validate cannot consume RAW: it needs a resolved (SOURCED) or parsed (VALUE) input
        {"id": "v", "op": "validate", "param": "a", "predicate": {"kind": "one_of", "values": ["x"]},
         "after": ["r"], "on_error": "m"},
        {"id": "m", "op": "format_error", "error_class": "bad_parameter", "template": "bad"},
    ]
    found = problems(Feature.model_validate(data))
    assert any("cannot consume RAW" in p for p in found)


def test_edge_about_another_param_is_rejected():
    data = base()
    data["ops"] = [
        {"id": "r", "op": "read_source", "param": "b", "source": "cli"},
        {"id": "s", "op": "resolve_precedence", "param": "a", "order": ["cli"], "after": ["r"]},
    ]
    assert any("is about ['b'], not 'a'" in p for p in problems(Feature.model_validate(data)))


def test_failing_op_needs_on_error_and_format_error_target():
    data = base()
    del data["ops"][0]["on_error"]
    found = problems(Feature.model_validate(data))
    assert any("can fail and needs on_error" in p for p in found)
    assert any("unused format_error" in p for p in found)


def test_on_error_cannot_point_at_a_non_format_error():
    data = base()
    data["ops"].append({"id": "r", "op": "read_source", "param": "a", "source": "cli"})
    data["ops"][0]["on_error"] = "r"
    assert any("must name a format_error" in p for p in problems(Feature.model_validate(data)))


def test_template_fields_must_match_and_be_available():
    data = base()
    data["ops"][1]["fields"] = {"x": "first.opts", "y": "raw.repr"}  # raw.repr is not available from conflict
    found = problems(Feature.model_validate(data))
    assert any("'raw.repr' is not available from ab" in p for p in found)
    data["ops"][1]["template"] = "{x}"
    assert any("must equal fields" in p for p in problems(Feature.model_validate(data)))


@pytest.mark.parametrize(
    ("op", "needle"),
    [
        ({"id": "v", "op": "validate", "param": "a", "predicate": {"kind": "range", "min": 5, "max": 1},
          "on_error": "msg"}, "greater than max"),
        ({"id": "v", "op": "validate", "param": "a", "predicate": {"kind": "range"}, "on_error": "msg"},
         "needs min or max"),
        ({"id": "v", "op": "validate", "param": "a", "predicate": {"kind": "regex", "pattern": "("},
          "on_error": "msg"}, "does not compile"),
        ({"id": "p", "op": "parse", "param": "a", "on_error": "msg",
          "grammar": {"kind": "number_with_units", "units": [["s", 1], ["m", 60]]}}, "largest first"),
        ({"id": "x", "op": "accumulate", "param": "a", "max_count": 2, "on_error": "msg"}, "multiple or count"),
        ({"id": "t", "op": "transform", "param": "a", "fn": {"kind": "clamp", "min": 3, "max": 1}},
         "clamp min is greater"),
        ({"id": "rp", "op": "resolve_precedence", "param": "a", "order": ["cli", "cli"]}, "repeats a source"),
    ],
)
def test_parameters_out_of_range(op, needle):
    data = base()
    data["ops"].append(op)
    assert any(needle in p for p in problems(Feature.model_validate(data))), problems(Feature.model_validate(data))


def test_accumulate_max_count_must_be_positive():
    data = base()
    data["ops"].append({"id": "x", "op": "accumulate", "param": "a", "max_count": 0, "on_error": "msg"})
    with pytest.raises(ValidationError):
        Feature.model_validate(data)


def test_precedence_must_list_exactly_the_fed_sources():
    data = base()
    data["ops"] += [
        {"id": "r1", "op": "read_source", "param": "a", "source": "cli"},
        {"id": "r2", "op": "read_source", "param": "a", "source": "env"},
        {"id": "rp", "op": "resolve_precedence", "param": "a", "order": ["cli"], "after": ["r1", "r2"]},
    ]
    assert any("must list exactly the sources" in p for p in problems(Feature.model_validate(data)))


def test_env_source_needs_an_envvar():
    data = base()
    data["ops"].append({"id": "r", "op": "read_source", "param": "b", "source": "env"})
    assert any("declares no envvar" in p for p in problems(Feature.model_validate(data)))


def test_api_parameter_must_be_used_by_the_fixture():
    data = base(api=[{"kind": "new_parameter", "owner": "Option", "name": "excludes", "signature": "x"}])
    assert any("no fixture parameter uses it" in p for p in problems(Feature.model_validate(data)))


def test_load_feature_raises_with_all_problems(tmp_path):
    bad = tmp_path / "bad.ir.yaml"
    bad.write_text("id: demo\nkind: feature\ntitle: t\nsummary: s\nrepo: {adapter: click, commit: " +"a" * 40 + "}\n"
                   "command: {params: [{name: a, decls: ['--a']}]}\n"
                   "ops: [{id: c, op: conflict, params: [a, z]}]\n", encoding="utf-8")
    with pytest.raises(IRValidationError) as exc:
        load_feature(bad)
    assert len(exc.value.problems) >= 2


def test_topological_order_is_deterministic_and_respects_edges():
    f = load_feature(ROOT / "specs" / "click" / "golden" / "duration.ir.yaml")
    order = topo_order(f)
    assert order == topo_order(f)
    pos = {i: n for n, i in enumerate(order)}
    for o in f.ops:
        for src in o.after:
            assert pos[src] < pos[o.id]
