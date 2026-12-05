"""The chooser chain for set B: local model, deterministic ranking, cloud model (only when allowed and keyed).

Every chooser answers the same question with the same shape, ``{gap, target, rules: [{rule, pattern, unit}]}``, from
lists code made. Names, message templates, specification, tests and code are never a chooser's.
"""

from __future__ import annotations

import json
from typing import Any

from repoforge.intent import gates as G
from repoforge.intent import menu as MN
from repoforge.intent import space
from repoforge.specgen import enumerate as E

TYPED = ("type-opt", "type-arg", "type-multi")
SYSTEM = ("You help design one small feature for a software library. You choose only from the lists given to you and "
          "answer only with JSON that follows the schema. Code, not you, decides whether a choice is correct.")


def rows(rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for r in rules:
        row = {"rule": r["rule"], "name": "none", "limit": "none", "pattern": "none", "template": "none",
               "error_class": "none", "unit": "none"}
        if r["rule"] == "pattern":
            row["pattern"] = r.get("pattern") if r.get("pattern") in E.PATTERNS else E.PATTERNS[0]
        if r["rule"] == "units":
            row["unit"] = r.get("unit") if r.get("unit") in MN.UNIT_SETS else next(iter(MN.UNIT_SETS))
        out.append(row)
    return out


def offered_rules(menu: dict[str, Any]) -> list[str]:
    seen: list[str] = []
    for t in TYPED:
        for r in (menu["targets"].get(t) or {}).get("rules", []):
            if r != "report-source" and not r.startswith("range") and r not in seen:
                seen.append(r)
    return seen


def problems(answer: Any, menu: dict[str, Any], gaps: list[dict[str, Any]], taken: list[frozenset[str]]) -> list[str]:
    """Why code refuses a choice before anything is built (these are sent back to a model chooser)."""
    if not isinstance(answer, dict):
        return ["the answer is not JSON of the schema"]
    gap = next((g for g in gaps if g["gap_id"] == answer.get("gap")), None)
    if gap is None:
        return ["gap is not in the list"]
    target = answer.get("target")
    if target not in menu["targets"] or target not in TYPED:
        return ["target is not in the list"]
    names = [r.get("rule") for r in answer.get("rules") or []]
    if not 1 <= len(names) <= 3 or len(set(names)) != len(names):
        return ["choose 1 to 3 different rules"]
    wrong = [n for n in names if n not in menu["targets"][target]["rules"]]
    if wrong:
        return [f"rules not offered for {target}: {wrong}"]
    rules = frozenset(names)
    if not space.legal(target, tuple(names)):
        return [f"these rules cannot be combined: {sorted(rules)}"]
    why = G.fit_problem(gap["name"], rules)
    if why:
        return [f"the rules do not answer the gap '{gap['name']}': {why}"]
    if rules in taken:
        return [f"this set of rules is already in the task set: {sorted(rules)}; choose another set"]
    return []


# --- the model choosers --------------------------------------------------------------------------------------------


def schema(menu: dict[str, Any], gaps: list[dict[str, Any]]) -> dict[str, Any]:
    def obj(props: dict[str, Any]) -> dict[str, Any]:
        return {"type": "object", "properties": props, "required": sorted(props), "additionalProperties": False}

    rule = obj({"rule": {"enum": offered_rules(menu)}, "pattern": {"enum": ["none", *E.PATTERNS]},
                "unit": {"enum": ["none", *MN.UNIT_SETS]}})
    return obj({"gap": {"enum": [g["gap_id"] for g in gaps]}, "target": {"enum": [t for t in TYPED
                                                                                 if t in menu["targets"]]},
                "rules": {"type": "array", "items": rule, "minItems": 1, "maxItems": 3}})


def prompt(menu: dict[str, Any], gaps: list[dict[str, Any]], taken: list[frozenset[str]], cells: list[str],
           note: str, library: str) -> str:
    lines = [f"# Choose one feature for the library {library}: a NEW parameter type that applies 1 to 3 rules", "",
             "## Gaps (peer libraries have these). The rules you choose must answer the gap."]
    for g in gaps:
        need = {"enum": "must include one-of", "combine": "needs 2 or 3 rules, at least one of them a check "
                f"({', '.join(sorted(G.CHECKS))})"}[G.GAP_FIT[g["name"].strip().lower()]]
        lines.append(f"- {g['gap_id']} :: {g['name']}. {g['scenario']} [{need}]")
    lines += ["", "## Targets"]
    lines += [f"- {t}: {menu['targets'][t]['text']}; rules: "
              f"{', '.join(r for r in menu['targets'][t]['rules'] if r in offered_rules(menu))}"
              for t in TYPED if t in menu["targets"]]
    lines += ["", "## Rules"] + [f"- {r}: {MN.RULES[r].meaning}" for r in offered_rules(menu)]
    lines += ["", "Rules that cannot be combined: " + "; ".join(" + ".join(sorted(g)) for g in MN.TYPED_EXCLUSIVE),
              f"pattern: one of {', '.join(E.PATTERNS)} for the rule pattern, otherwise none. unit: for the rule "
              "units only, otherwise none.", "",
              "## Rule sets already used (choose a different set)",
              *([f"- {', '.join(sorted(s))}" for s in taken] or ["- none"]), "",
              "Coverage cells already filled (family x number of interacting rules): " + (", ".join(cells) or "none"),
              "Prefer 2 or 3 rules that interact (normalise first, then check)."]
    if note:
        lines += ["", note]
    return "\n".join(lines) + "\n"


def parse(text: str) -> Any:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


# --- the deterministic chooser -------------------------------------------------------------------------------------


def ranked(menu: dict[str, Any], gaps: list[dict[str, Any]], taken: list[frozenset[str]], cells: list[str],
           families: list[str], cell_of: Any, target_uses: dict[str, int]) -> list[dict[str, Any]]:
    """Every acceptable choice, best first: an empty cell, a new family, at least two rules, more rules, the less used
    attach point, the better supported gap; then a fixed order. No model, no randomness."""
    sets: list[tuple[str, tuple[str, ...]]] = []
    for choice in space.choices(menu, lambda _n: True):
        target = choice["target"]
        if target not in TYPED:
            continue
        names = tuple(r["rule"] for r in choice["rules"])
        if frozenset(names) in taken or any(n.startswith("range") or n == "units" for n in names):
            continue
        if any(r["pattern"] not in ("none", E.PATTERNS[0]) for r in choice["rules"]):
            continue
        sets.append((target, names))
    out = []
    for order, (target, names) in enumerate(sets):
        fits = [g for g in gaps if G.fit_problem(g["name"], frozenset(names)) is None]
        if not fits:
            continue
        gap = max(fits, key=lambda g: (G.GAP_FIT[g["name"].strip().lower()] == "combine", len(g["peers"])))
        choice = {"gap": gap["gap_id"], "target": target, "rules": rows([{"rule": n} for n in names])}
        family, n = cell_of(choice)
        score = (int(f"{family} x {n}" not in cells), int(family not in families), int(len(names) >= 2), len(names),
                 -target_uses.get(target, 0), len(gap["peers"]))
        out.append((tuple(-v for v in score), order, choice))
    return [c for _, _, c in sorted(out, key=lambda x: (x[0], x[1]))]
