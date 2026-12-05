"""The whole choice space, listed by code: every (target, rules, slot values) the assembler can state.

Slot values that change only wording (message template) take the first option; names come from :mod:`naming`.
Used by the deterministic chooser (no model) and to measure how large the countable space is.
"""

from __future__ import annotations

import itertools
from typing import Any, Iterator

from repoforge.intent import menu as MN
from repoforge.intent import naming
from repoforge.specgen import enumerate as E

TARGETS = ("type-opt", "type-arg", "type-multi", "pair", "arg-text", "arg-var")
RANGE_LIMITS = {"range-min": 2, "range-max": 1}  # which of the rule's limits is offered (index)


def _slot_options(rid: str) -> list[dict[str, Any]]:
    rule = MN.RULES[rid]
    if rid == "pattern":
        return [{"pattern": p} for p in E.PATTERNS]
    if rid == "units":
        return [{"unit": u} for u in MN.UNIT_SETS]
    if rid == "help-show":
        return [{"unit": u} for u in E.UNITS[:2]]
    if rule.limits:
        return [{"limit": str(x)} for x in rule.limits[:2]]
    return [{}]


def legal(target: str, rules: tuple[str, ...]) -> bool:
    if MN.TARGETS[target]["domain"] != "typed":
        return len(rules) == 1
    seen = set(rules)
    if any(len(seen & g) > 1 for g in MN.TYPED_EXCLUSIVE):
        return False
    return not any(r in seen and need not in seen for r, need in MN.TYPED_REQUIRES.items())


def choices(menu: dict[str, Any], is_new: Any, max_rules: int = 3) -> Iterator[dict[str, Any]]:
    """Every legal choice over the open menu, simplest first within a target; names derived by code."""
    for target in TARGETS:
        info = menu["targets"].get(target)
        if info is None:
            continue
        offered = [r for r in info["rules"] if r != "report-source"]
        typed = MN.TARGETS[target]["domain"] == "typed"
        for size in range(1, (max_rules if typed else 1) + 1):
            for rules in itertools.combinations(offered, size):
                if not legal(target, rules):
                    continue
                for slots in itertools.product(*[_slot_options(r) for r in rules]):
                    rows = []
                    for rid, s in zip(rules, slots, strict=True):
                        row = {"rule": rid, "name": "none", "limit": "none", "pattern": "none", "template": "none",
                               "error_class": "none", "unit": "none", **s}
                        if "name" in MN.RULES[rid].slots and not typed:
                            row["name"] = menu["names"][rid][0]
                        rows.append(row)
                    choice = {"expressible": True, "why_not": "", "target": target, "rules": rows}
                    yield finish(choice, is_new)


def finish(choice: dict[str, Any], is_new: Any) -> dict[str, Any]:
    """The choice with the names code decides."""
    out = dict(choice)
    out["param_name"] = naming.param_name(out["target"], out)
    out["type_name"] = naming.type_name(out, is_new) if MN.TARGETS[out["target"]]["domain"] == "typed" else "none"
    return out
