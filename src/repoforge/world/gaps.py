"""Stage 5: gaps, their deterministic ranking, novelty and upstream flags, and scenarios.

A gap is a canonical capability that is ``absent`` or ``partial`` in the target and ``full`` in at least one peer (an
application other than the target itself). Its score has four recorded parts:

* peer: how many peer applications have it (saturating at 4) and in how many languages (saturating at 3);
* fit: the anchors the fit found in the target's study (candidate symbols, saturating at 5);
* size: estimated files touched (distinct files among the top 3 anchors) and the rule's length; smaller is better;
* spread: greedy, against the families already chosen and the families existing tasks cover.

score = 0.35 peer + 0.25 fit + 0.15 (1 - size) + 0.25 spread. Ties break by capability id.
"""

from __future__ import annotations

import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from repoforge.world import fit as FT
from repoforge.world.schema import Capability, WorldGraph

W = {"peer": 0.35, "fit": 0.25, "size": 0.15, "spread": 0.25}


def peers_of(graph: WorldGraph, self_apps: list[str]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = defaultdict(list)
    for e in graph.edges:
        if getattr(e, "kind", "") == "has" and e.status == "full" and e.application not in self_apps:
            out[e.capability].append(e.application)
    return {k: sorted(set(v)) for k, v in out.items()}


def proposed_names(cap: Capability, terms: list[str]) -> list[str]:
    words = [w for w in re.findall(r"[a-z]+", cap.name.lower()) if len(w) > 2 and w not in
             {"the", "and", "for", "with", "from", "into", "value", "values", "string", "number"}]
    names = ["_".join(words[:2])] if len(words) >= 2 else words[:1]
    names += ["_".join(FT.split_ident(t)) for t in terms if not t.endswith("(")]
    out = []
    for n in names:
        if n and n not in out:
            out.append(n)
    return out[:6]


def novelty(names: list[str], study_names: set[str]) -> tuple[bool, list[str]]:
    free = [n for n in names if FT.norm(n) not in study_names]
    return bool(free), free


def upstream_later(full_clone: Path | None, pin: str, terms: list[str], paths: list[str]) -> dict[str, Any]:
    """Did a commit after the pin add one of the terms in source? ``git log -G`` over pin..all refs."""
    if full_clone is None or not (full_clone / ".git").exists():
        return {"checked": False, "why": "no upstream history in the cache"}
    use = [t for t in terms if len(FT.norm(t)) >= 5][:6]
    if not use:
        return {"checked": True, "later": False, "commits": [], "why": "no specific term"}
    rx = r"\b(" + "|".join(re.escape("_".join(FT.split_ident(t))) if "_" in t else re.escape(t) for t in use) + r")\b"
    p = subprocess.run(["git", "-C", str(full_clone), "log", "--all", "--format=%H %cs", "-G", rx, "--not", pin,
                        "--", *paths], capture_output=True, text=True, encoding="utf-8", errors="replace")
    commits = [ln.split() for ln in p.stdout.splitlines() if ln.strip()]
    return {"checked": True, "later": bool(commits), "commits": [c[0][:12] for c in commits[:5]],
            "first_date": min((c[1] for c in commits), default=None), "pattern": rx}


def score_gaps(rows: list[dict[str, Any]], existing_families: Counter) -> list[dict[str, Any]]:
    """Greedy ranking with the spread part recomputed against what was chosen."""
    for r in rows:
        r["parts"] = {"peer": round(min(1, len(r["peers"]) / 4) * 0.6 + min(1, len(r["peer_languages"]) / 3) * 0.4, 4),
                      "fit": round(min(1, r["anchors"] / 5), 4),
                      "size": round(0.5 * min(1, r["files"] / 3) + 0.5 * min(1, r["rule_chars"] / 240), 4)}
    chosen_fam: Counter = Counter()
    out: list[dict[str, Any]] = []
    pool = sorted(rows, key=lambda r: r["capability"])
    while pool:
        best = None
        for r in pool:
            f = r["family"]
            spread = (1.0 if existing_families[f] == 0 else 0.5) / (1 + chosen_fam[f])
            s = (W["peer"] * r["parts"]["peer"] + W["fit"] * r["parts"]["fit"] + W["size"] * (1 - r["parts"]["size"])
                 + W["spread"] * spread)
            key = (-round(s, 6), r["capability"])
            if best is None or key < best[0]:
                best = (key, r, spread, s)
        _, r, spread, s = best
        r["parts"]["spread"] = round(spread, 4)
        r["score"] = round(s, 4)
        r["rank"] = len(out) + 1
        chosen_fam[r["family"]] += 1
        out.append(r)
        pool.remove(r)
    return out


def existing_task_families(contract_texts: list[str], fam: dict[str, Any]) -> Counter:
    from repoforge.world.extract import family_of

    return Counter(family_of(t, fam) for t in contract_texts)
