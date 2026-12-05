"""Variation cards (pre-registered M1, M2) and the planner hook."""

from __future__ import annotations

from pathlib import Path

from repoforge.ir import load_feature
from repoforge.packaging.cards import Card, changed_ops, distance, distance_summary, family_of, plan

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "specs" / "click" / "new" / "max-uses.ir.yaml"


def _card(cid: str, family: str, structure: list[str] | None, *, repo: str = "r", sha: str | None = None,
          task_type: str = "feature", counted: bool = True) -> Card:
    return Card(id=cid, counted=counted, repo=repo, task_type=task_type, surface="Option", family=family,
                family_from="ir", rules=1, interacting_rules=0, sources=[], phases=[], sites=[], contract="c",
                spec_sha256=sha, structure=structure)


def test_family_follows_the_priority_list_and_the_changed_ops() -> None:
    f = load_feature(SPEC)
    assert family_of(f) == "accumulation"  # accumulate outranks validate and precedence
    precedence = [o.id for o in f.ops if o.op == "resolve_precedence"]
    assert family_of(f, precedence) == "source precedence"
    check = [o.id for o in f.ops if o.op == "validate"]
    assert family_of(f, check) == "validation"


def test_changed_ops_names_removed_and_altered_operations() -> None:
    f = load_feature(SPEC)
    data = f.model_dump(mode="json")
    target = next(o for o in data["ops"] if o["op"] == "resolve_precedence")
    target["order"] = [target["order"][1], target["order"][0], *target["order"][2:]]
    assert changed_ops(f, type(f).model_validate(data)) == {target["id"]: "resolve_precedence"}


def test_distance_is_one_minus_jaccard_and_missing_specs_are_left_out() -> None:
    a, b = _card("a", "x", ["p", "q"]), _card("b", "x", ["q", "r"])
    none = _card("n", "y", None)
    assert abs(distance(a, b) - (1 - 1 / 3)) < 1e-9
    assert distance(a, none) is None
    s = distance_summary([a, b, none])
    assert (s["counted"], s["with_ir"], s["without_ir"], s["all_pairs"]["pairs"]) == (3, 2, 1, 1)


def test_cross_repository_pairs_sharing_a_spec_are_reported_apart() -> None:
    a = _card("a", "x", ["p"], repo="one", sha="s")
    b = _card("b", "x", ["p"], repo="two", sha="s")
    c = _card("c", "y", ["z"], repo="one", sha="t")
    s = distance_summary([a, b, c])
    assert s["all_pairs"]["min"] == 0.0
    assert s["cross_repo_shared_spec_pairs"] == 1
    assert s["without_cross_repo_shared_spec"]["min"] == 1.0


def test_planner_takes_the_least_covered_cells_first() -> None:
    have = [_card("a", "validation", None), _card("b", "validation", None), _card("c", "help", None)]
    cands = [{"id": "v", "family": "validation", "task_type": "feature", "repo": "r"},
             {"id": "h", "family": "help", "task_type": "bugfix", "repo": "r"},
             {"id": "p", "family": "source precedence", "task_type": "bugfix", "repo": "r"},
             {"id": "p2", "family": "source precedence", "task_type": "bugfix", "repo": "r"}]
    assert [c["id"] for c in plan(cands, have)] == ["p", "h", "p2", "v"]
