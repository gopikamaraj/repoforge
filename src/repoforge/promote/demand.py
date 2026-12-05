"""Stage 1: demand items, code-proposed groups, a deterministic score, and the seeded held-out split.

Repo-agnostic: items arrive as plain records (``id``, ``source``, ``text``, ``effects``, ``verified`` and example
*shapes*); nothing here reads a target repository. Example values never leave ``shape_of``: the grouping sees only
their shapes, so the held-out item's examples are not shown before calibration.
"""

from __future__ import annotations

import random
import re
from collections import Counter
from typing import Any

SEED = 20261201

# Score weights (PR-D4), fixed before the groups were scored.
W_ITEMS, W_VERIFIED, W_SIZE, W_LEAN = 2, 3, 2, 2


def behaviour_class(text: str, lex: dict[str, Any]) -> str:
    t = " " + text.lower() + " "
    for name, terms in lex["classes"]:
        if any(k in t for k in terms):
            return name
    return lex["default"]


def input_shape(s: str) -> str:
    t = s.strip()
    if t.startswith("-") or re.match(r"^(\$ )?[\w./-]+(\s+-{1,2}\w)", t):
        return "cli"
    if re.search(r"\w\s*\(", t):
        return "call"
    return "decl"


def outcome_shape(s: str) -> str:
    if re.search(r"\b(error|invalid|reject\w*|fail\w*|exception|usage)\b", s, re.I):
        return "error"
    if "\n" in s or "\\n" in s or len(s) > 60:
        return "text"
    return "value"


def shape_of(examples: list[tuple[str, str]]) -> dict[str, Any]:
    """The dominant (input, outcome) shape of an item's examples, plus counts. Values are not returned."""
    pairs = Counter((input_shape(i), outcome_shape(o)) for i, o in examples)
    top = sorted(pairs.items(), key=lambda kv: (-kv[1], kv[0]))[0][0] if pairs else ("none", "none")
    return {"input": top[0], "outcome": top[1], "n": len(examples),
            "pairs": {f"{a}/{b}": n for (a, b), n in sorted(pairs.items())}}


def size_of(items: list[dict[str, Any]], lex: dict[str, Any]) -> int:
    """1 small, 2 medium, 3 large: +1 for an effect outside the base set, +1 for a user-supplied callback."""
    eff = {e for it in items for e in it["effects"]} - set(lex["base_effects"])
    cb = any(any(k in it["text"].lower() for k in lex["callback_terms"]) for it in items)
    return 1 + (1 if eff else 0) + (1 if cb else 0)


def propose_groups(items: list[dict[str, Any]], lex: dict[str, Any]) -> list[dict[str, Any]]:
    """Items with the same behaviour class and the same dominant input shape form one group."""
    by: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for it in items:
        it["class"] = behaviour_class(it["text"], lex)
        by.setdefault((it["class"], it["shape"]["input"]), []).append(it)
    return [{"id": f"g:{c}:{s}", "class": c, "input": s, "items": sorted(x["id"] for x in xs)}
            for (c, s), xs in sorted(by.items())]


def apply_merges(groups: list[dict[str, Any]], merges: list[list[str]]) -> tuple[list[dict[str, Any]], list[dict]]:
    """Model-chosen merges, by group id only. Code refuses unknown ids and groups whose input shapes differ."""
    gid = {g["id"]: g for g in groups}
    log, out, used = [], [], set()
    for m in merges:
        ids = sorted(set(m))
        bad = [i for i in ids if i not in gid] or [i for i in ids if i in used]
        if len(ids) < 2 or bad:
            log.append({"merge": ids, "accepted": False, "reason": f"unknown or reused ids {bad}" if bad else "fewer than 2"})
            continue
        shapes = {gid[i]["input"] for i in ids}
        if len(shapes) > 1:
            log.append({"merge": ids, "accepted": False, "reason": f"input shapes differ {sorted(shapes)}"})
            continue
        used.update(ids)
        out.append({"id": "g:merged:" + "+".join(i.split(":")[1] for i in ids), "class": "+".join(gid[i]["class"] for i in ids),
                    "input": shapes.pop(), "items": sorted(x for i in ids for x in gid[i]["items"]), "merged_from": ids})
        log.append({"merge": ids, "accepted": True})
    out += [g for g in groups if g["id"] not in used]
    return sorted(out, key=lambda g: g["id"]), log


def score(group: dict[str, Any], items: dict[str, dict[str, Any]], lex: dict[str, Any]) -> dict[str, Any]:
    xs = [items[i] for i in group["items"]]
    n, v, sz = len(xs), sum(1 for x in xs if x["verified"]), size_of(xs, lex)
    lean = 1 if sz == 1 else 0  # first-order and pure: the Lean IR can model it
    s = W_ITEMS * n + W_VERIFIED * v - W_SIZE * sz + W_LEAN * lean
    return {"items": n, "verified": v, "size": sz, "lean": lean, "score": s, "eligible": n >= 2}


def choose(scored: list[dict[str, Any]]) -> tuple[dict[str, Any], bool]:
    """Best eligible group by (score, verified, items, -size, id); if none has 2 items, the best single item
    (a single-item exception)."""
    key = lambda g: (-g["score"]["score"], -g["score"]["verified"], -g["score"]["items"], g["score"]["size"], g["id"])  # noqa: E731
    elig = sorted((g for g in scored if g["score"]["eligible"]), key=key)
    if elig:
        return elig[0], False
    return sorted(scored, key=key)[0], True


def held_out(group: dict[str, Any], seed: int = SEED) -> str:
    return random.Random(seed).choice(sorted(group["items"]))
