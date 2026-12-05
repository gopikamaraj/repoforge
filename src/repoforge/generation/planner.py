"""Seeded planner (STEP3 §3): pick the least-covered cell of the variation grid. No model is involved.

The grid's axes are those of docs/variation.md:
  task type x area (from the adapter) x primary rule kind x API surface x rule count (1-3 rules).
Not every combination is meaningful, so a cell must pass ``valid_cell`` (a feature adds API, a
change or bugfix changes behaviour of existing API).

Coverage is counted from every contract that exists (the hand-written Step 2 set plus anything
already generated) and from the briefs already planned in this run. A cell's score is the sum of
its values' counts over the axes, plus a large penalty per contract in exactly that cell; the
lowest score wins and ties are broken by ``random.Random(seed)``, so the same seed and inputs give
the same plan (unit-tested).
"""

from __future__ import annotations

import itertools
import random
from dataclasses import asdict, dataclass
from typing import Any, get_args

from repoforge.contracts.models import ApiSurface, RuleKind, TaskType

RULE_KINDS: tuple[str, ...] = get_args(RuleKind)
API_SURFACES: tuple[str, ...] = get_args(ApiSurface)
TASK_TYPES: tuple[str, ...] = get_args(TaskType)
RULE_COUNTS = (1, 2, 3)
EXACT_CELL_PENALTY = 100

SURFACES_FOR = {
    "feature": ("new-parameter", "new-type", "new-function"),
    "change": ("changed-behaviour", "new-parameter"),
    "bugfix": ("changed-behaviour",),
}

TYPE_MEANING = {
    "feature": "a new capability: without the change the new public API does not exist, so every behaviour test "
               "fails with a missing name, an unexpected keyword argument or a failed assertion",
    "change": "an intentional change of existing behaviour, with guard tests that pin what must stay the same "
              "(guards pass both before and after the change)",
    "bugfix": "wrong behaviour at the pin that a reproduction script demonstrates",
}
SURFACE_MEANING = {
    "new-parameter": "add one new keyword parameter to an existing public class or function",
    "new-type": "add one new public class (for example a parameter type), exported from the package",
    "new-function": "add one new public function or method",
    "changed-behaviour": "change what existing public API does; add no new public names unless unavoidable",
}


@dataclass(frozen=True)
class Cell:
    task_type: str
    area: str
    rule_kind: str
    api_surface: str
    rule_count: int


def valid_cell(c: Cell) -> bool:
    return c.api_surface in SURFACES_FOR[c.task_type]


def contract_axes(task_type: str, area: str, rule_kinds: list[str], api_surface: str,
                  rule_count: int | None = None) -> dict[str, list[Any]]:
    """The axis values one contract covers. Hand-written contracts have no numbered rule count, so
    their number of rule kinds stands in for it (capped at 3)."""
    n = rule_count if rule_count is not None else min(len(rule_kinds), 3)
    return {"task_type": [task_type], "area": [area], "rule_kind": list(rule_kinds), "api_surface": [api_surface],
            "rule_count": [n]}


def grid(areas: list[str], task_types: tuple[str, ...]) -> list[Cell]:
    cells = [Cell(t, a, k, s, n) for t, a, k, s, n in
             itertools.product(task_types, sorted(areas), RULE_KINDS, API_SURFACES, RULE_COUNTS)]
    return [c for c in cells if valid_cell(c)]


def score(cell: Cell, covered: list[dict[str, list[Any]]]) -> int:
    total = 0
    for axes in covered:
        for axis, values in axes.items():
            total += values.count(getattr(cell, axis))
        if (axes["task_type"] == [cell.task_type] and axes["area"] == [cell.area]
                and cell.rule_kind in axes["rule_kind"] and axes["api_surface"] == [cell.api_surface]
                and axes["rule_count"] == [cell.rule_count]):
            total += EXACT_CELL_PENALTY
    return total


def pick(cells: list[Cell], covered: list[dict[str, list[Any]]], rng: random.Random) -> tuple[Cell, int, int]:
    scored = [(score(c, covered), c) for c in cells]
    best = min(s for s, _ in scored)
    ties = sorted((c for s, c in scored if s == best), key=lambda c: tuple(asdict(c).values()))
    chosen = rng.choice(ties)
    from repoforge.stepper import capture  # complete capture: every cell's score and the tie-break (no-op if off)

    if capture.active():
        capture.decision("plan.cell", candidates=[{**asdict(c), "score": sc, "verdict": "tied for best" if sc == best
                                                    else f"rejected: score {sc} > best {best}"} for sc, c in scored],
                         chosen=asdict(chosen), why=f"least-covered score {best}; {len(ties)} cells tied; "
                                                    "tie broken by the seeded rng (choice over the sorted ties)",
                         ties=[asdict(c) for c in ties])
    return chosen, best, len(ties)


def brief_for(cell: Cell, *, index: int, seed: int, best: int, ties: int, area_files: list[str],
              existing: list[dict[str, Any]]) -> dict[str, Any]:
    constraints = [
        f"Task type '{cell.task_type}': {TYPE_MEANING[cell.task_type]}.",
        f"API surface '{cell.api_surface}': {SURFACE_MEANING[cell.api_surface]}.",
        f"Area '{cell.area}': the change lives mainly in {area_files}.",
        f"Exactly {cell.rule_count} numbered rule(s) R1..R{cell.rule_count}. At least one rule has kind "
        f"'{cell.rule_kind}'. Every rule is checkable by a black-box test through the public API."
        + (" The rules interact: at least one behaviour depends on two rules at once." if cell.rule_count > 1 else ""),
        "The task must be new: no existing public name may be reused for the new API, and it must not duplicate "
        "an existing task (listed under existing_tasks).",
        "A competent engineer can finish it in 30-120 minutes, in fewer than about 150 changed lines.",
        "No new dependencies, no network, no changes to the repository's existing tests.",
    ]
    return {"schema": "repoforge-brief/1", "index": index, "seed": seed, "cell": asdict(cell),
            "coverage_score": best, "tied_cells": ties, "area_files": area_files, "constraints": constraints,
            "existing_tasks": existing}


def plan(count: int, *, seed: int, areas: dict[str, list[str]], covered: list[dict[str, list[Any]]],
         existing: list[dict[str, Any]], task_types: tuple[str, ...] = ("feature", "change")) -> list[dict[str, Any]]:
    """``count`` briefs, each for the least-covered cell given the contracts and the briefs before it."""
    rng = random.Random(seed)
    cells = grid(list(areas), task_types)
    covered = list(covered)
    briefs = []
    from repoforge.stepper import capture

    capture.record("plan.grid", seed=seed, cells=len(cells), covered=covered, task_types=list(task_types))
    for i in range(count):
        cell, best, ties = pick(cells, covered, rng)
        briefs.append(brief_for(cell, index=i, seed=seed, best=best, ties=ties, area_files=areas[cell.area],
                                existing=existing))
        covered.append(contract_axes(cell.task_type, cell.area, [cell.rule_kind], cell.api_surface, cell.rule_count))
    return briefs
