"""Stage 1 step 8: re-fit a target against a new world version, incrementally, with the v2.0 absence rule.

* The mechanical checks are recomputed for every capability of the fit's domains (they are cheap and code).
* The model's verdict is reused for a capability whose id and search terms are unchanged since the previous fit
  (recorded as ``verdict: reused``); a new or changed capability is asked (in batches, as in v1).
* **The fix (v2.0 Stage 1 step 5):** when the model's verdict and the mechanical checks disagree, v1 let the
  mechanical result win (``fit.decide``), which overrode correct model absences that the checks matched only through a
  synonym. Now the row's status is ``review`` and the disagreement, with both sides, goes to the review queue. The v1
  status is kept beside it (``v1_status``) so the change is visible, and a self-check confirms that the v1 rule on the
  reused verdicts reproduces the previous fit exactly.
* Gaps (absent or partial here, full in a peer) are computed for the old and the new fit with the same v1 functions,
  and diffed. Each gap shows its catalogue status from ``mappings/<target>.json``.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from repoforge.adapters.world_targets import FIRST_FIT_DOMAINS, TARGETS  # noqa: F401 (re-exported)
from repoforge.world import fit as FT
from repoforge.world import gaps as G
from repoforge.world import guard as GD
from repoforge.world import paths as P
from repoforge.world.adapters import study as make_study
from repoforge.world.schema import WorldGraph, slug
from repoforge.world.stage4 import quotes_of, specific_terms
from repoforge.world.update.target import Target  # noqa: F401 (re-exported)


NOT_FITTABLE: dict[str, str] = {}


def first_fit(t: Target, graph: WorldGraph) -> dict[str, Any]:
    """An empty previous fit, so ``refit`` asks every verdict (v2.0: a target with no world fit yet, B1)."""
    self_apps = sorted(a.id for a in graph.applications if a.repo_url.rstrip("/").lower().endswith("/" + t.name.lower())
                       or a.name == slug(t.name))
    return {"target": t.name, "repo_path": t.repo.as_posix().split("/world/", 1)[-1].join(["world/", ""])
            if "/world/" in t.repo.as_posix() else t.repo.as_posix(), "pin": t.pin, "language": t.language,
            "domains": FIRST_FIT_DOMAINS[t.name], "domain_answer": "given (v2.0 first fit)", "self_apps": self_apps,
            "map": []}


def available(t: Target) -> str | None:
    if not t.repo.is_dir():
        return f"clone missing: {t.repo.as_posix()}"
    return None


def refit(t: Target, old_fit: dict[str, Any], graph: WorldGraph, model: Any, *, batch: int = 4,
          absence_rule: str = "review", decided: dict[str, str] | None = None,
          carry: bool = False, reviewer: str = "person") -> tuple[dict[str, Any], dict[str, Any]]:
    """``decided``: a person's decisions on disagreements, capability id -> "model" (take the model's verdict) or
    "mechanical" (keep the mechanical one); a decided row leaves review and records ``decided_by: person``."""
    decided = decided or {}
    st = make_study(t.repo, t.pin, t.language, t.name, list(t.limit_paths) if t.limit_paths else None)
    tgt = FT.Target(t.name, t.repo, t.pin, st)
    tgt.load_text()
    domains = old_fit["domains"]
    caps = sorted((c for c in graph.capabilities if c.domain_id in domains), key=lambda c: c.id)
    terms = {c.id: FT.terms_for(c, quotes_of(graph, c)) for c in caps}
    spec = specific_terms(caps, terms)
    sym = {s.id: s for s in st.symbols}
    old_rows = {r["capability"]: r for r in old_fit["map"]}
    reuse: dict[str, dict[str, Any]] = {}
    ask: list[tuple[Any, list[dict[str, str]], list[Any]]] = []
    pending: list[tuple[Any, list[dict[str, str]], list[Any]]] = []
    for c in caps:
        checks = FT.mechanical(tgt, terms[c.id], spec)
        cands = FT.candidates(tgt, c, terms[c.id])
        pending.append((c, cands, checks))
        o = old_rows.get(c.id)
        if o is not None and o["terms"] == terms[c.id]:
            reuse[c.id] = {"status": o["model_status"], "symbols": o["model_symbols"]}
        else:
            ask.append((c, cands, checks))
    verdicts: dict[str, dict[str, Any]] = {}
    invalid = 0
    for i in range(0, len(ask), batch):
        chunk = ask[i:i + batch]
        tag = "refit:" + ",".join(slug(c.id)[-24:] for c, _, _ in chunk)
        if model is None:
            continue
        v, bad = FT.ask_batch(model, t.name, [(c, cands) for c, cands, _ in chunk], sym, tag)
        verdicts.update(v)
        invalid += bad
    rows = []
    selfcheck_diff = []
    for c, cands, checks in pending:
        src = "reused" if c.id in reuse else ("asked" if c.id in verdicts else "none")
        v = reuse.get(c.id) or verdicts.get(c.id) or {}
        status, syms, disagree = FT.decide(v.get("status"), v.get("symbols", []), checks, set(sym),
                                           FT.peer_terms(c, quotes_of(graph, c)))
        o = old_rows.get(c.id)
        if src == "reused" and o is not None and o["status"] != status:
            selfcheck_diff.append(c.id)
        final = "review" if (disagree and absence_rule == "review") else status
        who = None
        if disagree and decided.get(c.id) in ("model", "mechanical"):
            final = (v.get("status") or status) if decided[c.id] == "model" else status
            who = f"{reviewer} ({decided[c.id]} verdict)"
        elif disagree and decided.get(c.id) in ("full", "partial", "absent", "undetermined"):  # V20-D31
            final = decided[c.id]
            who = f"{reviewer} (stated verdict: {final})"
        elif disagree and carry and (kept := carried(o, terms[c.id], v.get("status"), status)):
            final, who = kept
        rows.append({"capability": c.id, "name": c.name, "family": c.family, "model_status": v.get("status"),
                     **({"decided_by": who} if who else {}),
                     "model_symbols": v.get("symbols", []), "status": final, "v1_status": status, "symbols": syms,
                     "disagreement": disagree, "verdict": src, "terms": terms[c.id],
                     "checks": [x.model_dump() for x in checks], "candidates": [x["id"] for x in cands]})
    counts = Counter(r["status"] for r in rows)
    res = {k: old_fit[k] for k in ("target", "repo_path", "pin", "language", "domains", "domain_answer", "self_apps")}
    res.update({"symbols": len(st.symbols), "source_files": len(st.source_files), "doc_files": len(st.doc_files),
                "counts": {k: counts.get(k, 0) for k in ("full", "partial", "absent", "undetermined", "review")},
                "disagreements": sum(1 for r in rows if r["disagreement"]), "invalid_answers": invalid,
                "verdicts": "model + mechanical; disagreements go to review (v2.0)", "absence_rule": absence_rule,
                "reused_verdicts": len(reuse), "asked_verdicts": len(ask),
                "selfcheck": {"v1_rule_reproduces_previous_fit": not selfcheck_diff, "differs": selfcheck_diff},
                "map": rows})
    return res, st.to_json()


def carried(old_row: dict[str, Any] | None, terms: Any, model_status: str | None,
            mechanical_status: str) -> tuple[str, str] | None:
    """V20-D32: a person's decision on an absence carries into the next fit while it is the same disagreement (same
    search terms, same model verdict, same mechanical verdict). Any change on either side sends it back to review."""
    o = old_row
    if (o is not None and o.get("decided_by") and o.get("terms") == terms and o.get("model_status") == model_status
            and o.get("v1_status") == mechanical_status):
        return o["status"], o["decided_by"]
    return None


def gap_rows(graph: WorldGraph, fitres: dict[str, Any], study: dict[str, Any], policy: dict[str, Any]) -> list[dict]:
    from repoforge.world.stage5 import build_rows

    rows = build_rows(graph, {**fitres, "map": [r for r in fitres["map"] if r["status"] in ("absent", "partial")]},
                      study, policy, None, [])
    eligible = [r for r in rows if not r["rejected"]]
    return G.score_gaps(eligible, Counter())


def catalogue_status(mappings: dict[str, Any] | None, cap: str) -> str:
    if not mappings:
        return "not mapped (no mappings for this target)"
    m = next((x for x in mappings.get("mappings", []) if x.get("capability") == cap), None)
    if m is None:
        return "not mapped"
    if m.get("by") == "code":  # V20-D35: recomputed from the factory's rules and the catalogue's operations
        if m.get("accepted"):
            return f"fits the catalogue: {', '.join(m['operations'])} (rules: {' or '.join(m['rules'])})"
        return f"not covered: {m.get('missing')}"
    if m.get("accepted"):
        return f"fits the catalogue: {m.get('target')} {'+'.join(m.get('rules', []))}"
    return f"blocked: needs catalogue operation {m.get('missing') or '(unnamed)'}"


def gap_diff(old: list[dict[str, Any]], new: list[dict[str, Any]], mappings: dict[str, Any] | None) -> dict[str, Any]:
    o = {r["capability"]: r for r in old}
    n = {r["capability"]: r for r in new}

    def row(r: dict[str, Any]) -> dict[str, Any]:
        return {"capability": r["capability"], "name": r["name"], "family": r["family"], "status": r["status"],
                "peers": r["peers"], "score": r.get("score"), "catalogue": catalogue_status(mappings, r["capability"])}

    return {"before": len(o), "after": len(n),
            "new": [row(n[k]) for k in sorted(set(n) - set(o))],
            "closed": [row(o[k]) for k in sorted(set(o) - set(n))],
            "kept": [row(n[k]) for k in sorted(set(n) & set(o))]}


def load_json(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def policy(world: Path) -> dict[str, Any]:
    return GD.load_policy(world / "policy.toml")
