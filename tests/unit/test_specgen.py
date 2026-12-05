"""Automatic spec generation without a model: the enumerator, the filters and the choosers are deterministic, every
listed spec is well-typed, and a spec rebuilds byte for byte from its decision log."""

from __future__ import annotations

import json

import pytest

from repoforge.generation.planner import Cell
from repoforge.specgen import choose as C
from repoforge.specgen import enumerate as E
from repoforge.specgen import filters as F

CELL = Cell("feature", "core-parsing", "boundary", "new-parameter", 1)


def test_enumeration_is_deterministic():
    a = [(c.shape.id, [(s.id, [o["id"] for o in s.options]) for s in c.slots]) for c in E.enumerate_cell(CELL)]
    b = [(c.shape.id, [(s.id, [o["id"] for o in s.options]) for s in c.slots]) for c in E.enumerate_cell(CELL)]
    assert a == b and a
    assert json.dumps(a) == json.dumps(b)


def test_only_feature_new_parameter_cells_have_shapes():
    assert E.enumerate_cell(Cell("bugfix", "core-parsing", "boundary", "changed-behaviour", 1)) == []


def test_every_default_spec_is_well_typed():
    from repoforge.ir.validation import problems

    for c in E.all_cells():
        for cand in E.enumerate_cell(c):
            f = F.feature_of(E.fill(cand, E.default_choices(cand)))
            assert problems(f) == [], cand.shape.id


def test_rule_order_is_canonical():
    assert not E._valid_order(("pattern", "lower"))  # a transform comes first  # noqa: SLF001
    assert not E._valid_order(("help-show", "pattern"))  # a help item comes last  # noqa: SLF001
    assert not E._valid_order(("lower", "strip"))  # one transform  # noqa: SLF001
    assert E._valid_order(("lower", "pattern"))  # noqa: SLF001


@pytest.fixture(scope="module")
def ctx():
    return F.Context()


def _cand(shape_id: str):
    for c in E.all_cells():
        for cand in E.enumerate_cell(c):
            if cand.shape.id == shape_id:
                return cand
    raise AssertionError(shape_id)


def test_schema_filter_rejects_a_broken_spec(ctx):
    spec = E.fill(_cand("opt-int/Option/range-max"), E.default_choices(_cand("opt-int/Option/range-max")))
    spec["ops"] = [o for o in spec["ops"] if o["op"] != "format_error"]
    ok, why, _ = F.f_schema(ctx, spec)
    assert not ok and why in ("schema_invalid", "graph_problem")


def test_reachability_and_interaction(ctx):
    cand = _cand("opt-text/Option/lower+pattern")
    spec = E.fill(cand, E.default_choices(cand))
    assert F.f_reachability(ctx, spec)[0]
    ok, why, det = F.f_interaction(ctx, spec)
    assert ok, (why, det)


def test_help_item_does_not_interact_with_a_check(ctx):
    cand = _cand("opt-text/Option/pattern+help-show")
    spec = E.fill(cand, E.default_choices(cand))
    ok, why, _ = F.f_interaction(ctx, spec)
    assert not ok and why == "rules_do_not_interact"


@pytest.mark.skipif(not (F.E.ROOT / "workspace" / f"{F.E.PIN['adapter']}-pin").is_dir(),
                    reason="needs the pinned checkout in workspace/ (the novelty filter reads names from it)")
def test_novelty_removes_names_the_library_has(ctx):
    cand = _cand("opt-int/Option/range-max")
    cand.slots[1].options.insert(0, {"id": "max_content_width", "text": "max_content_width"})
    ok, _, det = F.f_novelty(ctx, cand)
    assert ok and "max_content_width" in det["removed"]["kw0"]


def test_structure_of_identical_specs_is_identical():
    cand = _cand("arg-var/Argument/length-min")
    f = F.feature_of(E.fill(cand, E.default_choices(cand)))
    assert F.jaccard(F.structure(f), F.structure(f)) == 1.0


@pytest.mark.parametrize("ranker", [C.Heuristic(), C.Random()])
def test_choose_and_replay_rebuild_the_same_spec(ranker):
    cands = E.enumerate_cell(Cell("feature", "core-parsing", "parsing", "new-parameter", 2))
    ch = C.choose(CELL, cands, ranker)
    text = E.spec_yaml(ch.spec, "generated")
    log = C.log_record(CELL, cands, ch, text)
    again = C.replay(log, E.enumerate_cell(Cell("feature", "core-parsing", "parsing", "new-parameter", 2)))
    assert E.spec_yaml(again, "generated") == text


def test_replay_refuses_a_changed_list():
    cands = E.enumerate_cell(CELL)
    ch = C.choose(CELL, cands, C.Heuristic())
    log = C.log_record(CELL, cands, ch, E.spec_yaml(ch.spec, ""))
    log["listed"] = list(reversed(log["listed"]))
    with pytest.raises(ValueError):
        C.replay(log, cands)


def test_question_answers_are_checked_against_the_list():
    cands = E.enumerate_cell(CELL)
    q = C.shape_question(CELL, cands)
    assert C.Q.check(q, json.dumps({"ranking": [cands[0].shape.id]}))[0] == [cands[0].shape.id]
    assert C.Q.check(q, json.dumps({"ranking": ["not-an-id"]}))[0] is None
    assert C.Q.check(q, "not json")[0] is None


def test_site_sets_are_every_combination():
    opts = {"new-kwarg": ["a::Owner.__init__"], "transform-attr": ["a::f", "a::g", "a::h"]}
    sets = F.site_sets(opts)
    assert len(sets) == 3 and {"a::Owner.__init__", "a::g"} in sets
    assert F.site_sets({}) == [set()]


def _fake_run(ctx, tmp_path, monkeypatch, keep_log=True):
    from dataclasses import asdict

    from repoforge.specgen import replay as R

    monkeypatch.setattr(R, "RUNS", tmp_path)
    run = "20990101T000000Z-specgen-heuristic-s1"
    cands = R._candidates(ctx, CELL, [c.shape.id for c in E.enumerate_cell(CELL)])  # pruned, as a run chooses
    ch = C.choose(CELL, cands, C.Heuristic())
    stem = f"01-{ch.spec['id']}"
    header = (f"Generated by repoforge.specgen (run {run}, attempt 1). No person wrote this spec.\n"
              f"Shape {ch.shape_id}; ranker heuristic; decision log {stem}.decisions.json.\nDo not edit.")
    text = E.spec_yaml(ch.spec, header)
    (tmp_path / run).mkdir()
    log = C.log_record(CELL, cands, ch, text)
    log["header"] = header
    if keep_log:
        (tmp_path / run / f"{stem}.decisions.json").write_text(json.dumps(log), encoding="utf-8")
    (tmp_path / run / "attempts.json").write_text(json.dumps([{"n": 1, "cell": asdict(CELL), "shape": ch.shape_id,
                                                               "choices": ch.choices}]), encoding="utf-8")
    spec = tmp_path / "spec.ir.yaml"
    spec.write_text(text, encoding="utf-8", newline="\n")
    return R, spec


def test_replay_from_the_decision_log_is_byte_identical(ctx, tmp_path, monkeypatch):
    R, spec = _fake_run(ctx, tmp_path, monkeypatch)
    res = R.replay_spec(spec)
    assert res["method"] == "decision log" and res["identical"] and res["sha_matches_log"]


def test_replay_without_a_log_falls_back_and_says_so(ctx, tmp_path, monkeypatch):
    R, spec = _fake_run(ctx, tmp_path, monkeypatch, keep_log=False)
    res = R.replay_spec(spec)
    assert res["method"].startswith("attempts.json") and res["identical"]
    spec.write_text(spec.read_text(encoding="utf-8") + "# edited\n", encoding="utf-8")
    assert not R.replay_spec(spec)["identical"]
