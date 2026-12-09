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
#: v1.9: plain-option targets, offered only with a new operation's rule (set B's catalogue on them is spent)
V19_TARGETS = ("opt-text", "opt-int", "opt-multi")
CHOOSABLE = TYPED + V19_TARGETS
#: v1.9 slots of the new rules: code fills the values the chooser leaves out
V19_SLOTS = {"config-key": ("key", tuple(MN.CONFIG_KEYS)), "config-section": ("section", MN.CONFIG_SECTIONS),
             "value-map": ("table", tuple(MN.VALUE_MAPS)), "extensions": ("suffixes", tuple(MN.SUFFIX_SETS))}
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
        if r["rule"] in V19_SLOTS:
            slot, options = V19_SLOTS[r["rule"]]
            row[slot] = r.get(slot) if r.get(slot) in options else options[0]
        out.append(row)
    return out


def offered_rules(menu: dict[str, Any]) -> list[str]:
    seen: list[str] = []
    for t in CHOOSABLE:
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
    if target not in menu["targets"] or target not in CHOOSABLE:
        return ["target is not in the list"]
    names = [r.get("rule") for r in answer.get("rules") or []]
    if not 1 <= len(names) <= 3 or len(set(names)) != len(names):
        return ["choose 1 to 3 different rules"]
    wrong = [n for n in names if n not in menu["targets"][target]["rules"]]
    if wrong:
        return [f"rules not offered for {target}: {wrong}"]
    rules = frozenset(names)
    if target in V19_TARGETS and not rules & MN.V19_RULES:
        return [f"{target} is offered only with a new rule ({', '.join(sorted(MN.V19_RULES))})"]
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
                "unit": {"enum": ["none", *MN.UNIT_SETS]},
                **{slot: {"enum": ["none", *options]} for slot, options in V19_SLOTS.values()}})
    return obj({"gap": {"enum": [g["gap_id"] for g in gaps]}, "target": {"enum": [t for t in CHOOSABLE
                                                                                 if t in menu["targets"]]},
                "rules": {"type": "array", "items": rule, "minItems": 1, "maxItems": 3}})


def prompt(menu: dict[str, Any], gaps: list[dict[str, Any]], taken: list[frozenset[str]], cells: list[str],
           note: str, library: str) -> str:
    lines = [f"# Choose one feature for the library {library}: a NEW parameter type that applies 1 to 3 rules, "
             "or new keywords on a plain option", "",
             "## Gaps (peer libraries have these). The rules you choose must answer the gap."]
    for g in gaps:
        kind = G.GAP_FIT[g["name"].strip().lower()]
        need = {"enum": "must include one-of", "combine": "needs 2 or 3 rules, at least one of them a check "
                f"({', '.join(sorted(G.CHECKS))})"}.get(kind) \
            or f"must include one of {', '.join(sorted(G.GAP_NEEDS[kind]))}"
        lines.append(f"- {g['gap_id']} :: {g['name']}. {g['scenario']} [{need}]")
    lines += ["", "## Targets"]
    lines += [f"- {t}: {menu['targets'][t]['text']}; rules: "
              f"{', '.join(r for r in menu['targets'][t]['rules'] if r in offered_rules(menu))}"
              for t in CHOOSABLE if t in menu["targets"]]
    lines += [f"({', '.join(V19_TARGETS)} only with one of: {', '.join(sorted(MN.OPTION_KEYWORD_RULES))}; at most 2 "
              "rules there, both of them configuration rules)"]
    lines += ["", "## Rules"] + [f"- {r}: {MN.RULES[r].meaning}" for r in offered_rules(menu)]
    lines += ["", "Rules that cannot be combined: " + "; ".join(" + ".join(sorted(g)) for g in
                                                                 MN.TYPED_EXCLUSIVE + MN.TYPED_EXCLUSIVE_V19),
              "range-min and range-max need units or value-map.",
              f"pattern: one of {', '.join(E.PATTERNS)} for the rule pattern, otherwise none. unit: for the rule "
              "units only, otherwise none. "
              + " ".join(f"{slot}: one of {', '.join(options)} for the rule {rid} only, otherwise none."
                         for rid, (slot, options) in V19_SLOTS.items()), "",
              "## Rule sets already used (choose a different set)",
              *([f"- {', '.join(sorted(s))}" for s in taken] or ["- none"]), "",
              "Coverage cells already filled (family x number of interacting rules): " + (", ".join(cells) or "none"),
              "Prefer 2 or 3 rules that interact (normalise first, then check)."]
    if note:
        lines += ["", note]
    return "\n".join(lines) + "\n"


def model_gaps(gaps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """v1.9 (V19-D21): the gaps offered to a model chooser. When some open gap is answered by a new operation, only
    those: set B's catalogue on the other gaps is spent, and the code chooser ranks a new operation first too."""
    new = [g for g in gaps if G.GAP_FIT.get(g["name"].strip().lower()) in G.GAP_NEEDS]
    return new or gaps


def rejected_note(rejected: list[dict[str, Any]], last: int = 8) -> str:
    """v1.9 (V19-D21): every answer code rejected earlier in this run (the latest ``last``), not only the previous
    one, so a model at temperature 0 does not cycle through the same answers, and a later idea's prompt differs."""
    if not rejected:
        return ""
    lines = ["## Answers code rejected earlier in this run (do not repeat them)"]
    for r in rejected[-last:]:
        lines.append(f"- {r['target']}: {', '.join(r['rules'])} (gap {r['gap']}) -> {r['why']}")
    return "\n".join(lines)


def parse(text: str) -> Any:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


# --- the deterministic chooser -------------------------------------------------------------------------------------


def ranked(menu: dict[str, Any], gaps: list[dict[str, Any]], taken: list[frozenset[str]], cells: list[str],
           families: list[str], cell_of: Any, target_uses: dict[str, int]) -> list[dict[str, Any]]:
    """Every acceptable choice, best first: (v1.9) a new operation, an empty cell, a new family, at least two rules, more rules, the less used
    attach point, the better supported gap; then a fixed order. No model, no randomness."""
    sets: list[tuple[str, tuple[str, ...]]] = []
    for choice in space.choices(menu, lambda _n: True):
        target = choice["target"]
        if target not in CHOOSABLE:
            continue
        names = tuple(r["rule"] for r in choice["rules"])
        if target in V19_TARGETS and not set(names) & MN.V19_RULES:
            continue
        if frozenset(names) in taken or any(n.startswith("range") or n == "units" for n in names):
            continue
        if any(r["pattern"] not in ("none", E.PATTERNS[0]) for r in choice["rules"]):
            continue
        sets.append((target, names, {k: r[k] for r in choice["rules"] for k in ("key", "section", "table", "suffixes")
                                     if k in r}))
    out = []
    seen_sets: set[tuple[str, frozenset[str]]] = set()
    for order, (target, names, slots) in enumerate(sets):
        if (target, frozenset(names)) in seen_sets:
            continue  # v1.9: one row per rule set; the slot values are the first offered (code's)
        seen_sets.add((target, frozenset(names)))
        fits = [g for g in gaps if G.fit_problem(g["name"], frozenset(names)) is None]
        if not fits:
            continue
        # v1.9 (Principle 2): a new operation answers the gap it was made for, before any other gap that fits
        gap = max(fits, key=lambda g: (G.GAP_FIT[g["name"].strip().lower()] in G.GAP_NEEDS,
                                       G.GAP_FIT[g["name"].strip().lower()] == "combine", len(g["peers"])))
        choice = {"gap": gap["gap_id"], "target": target, "rules": rows([{"rule": n, **slots} for n in names])}
        family, n = cell_of(choice)
        score = (int(bool(set(names) & MN.V19_RULES)), int(f"{family} x {n}" not in cells), int(family not in families), int(len(names) >= 2), len(names),
                 -target_uses.get(target, 0), len(gap["peers"]))
        out.append((tuple(-v for v in score), order, choice))
    return [c for _, _, c in sorted(out, key=lambda x: (x[0], x[1]))]
