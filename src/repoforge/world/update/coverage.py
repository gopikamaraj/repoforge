"""Which gaps the operation catalogue covers, computed by code (V20-D35). No model, no network.

The stored ``world/mappings/<target>.json`` of world v1 came from a model mapping each top gap onto the set-B shapes
(stage 7.1, before the v1.9 operations). This recomputes it from the factory's own rules, so the Gaps page and
"Create a task" agree:

* a gap is **covered** when the factory has a rule kind that answers it (``repoforge.intent.gates.GAP_FIT``) and its
  repo model holds the gap open with peer evidence (``gates.open_gaps``): exactly the gaps ``--gap`` honours;
* its operations are the ones the catalogue assembles for those rules (``repoforge.intent.menu.assemble``), so a new
  operation shows here as soon as the menu can state it;
* a repository the page cannot create for (``adapters.page_repos``) covers nothing: "not supported yet".

The fit (which capabilities a repo has) does not depend on the catalogue, so it is not redone; the gaps are the
active version's, ranked as in update step 8.
"""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from repoforge.world import paths as P
from repoforge.world.update import refit as RF

BY = "code: the factory's gap rules (intent.gates) and the catalogue's operations (intent.menu); no model"
NO_RULE = "no catalogue operation answers this gap"
NO_EVIDENCE = "the factory's repo model holds no open gap with peer evidence for it"
NOT_SUPPORTED = "not supported yet: the factory cannot create a task for this repository"
_PLUMBING = ("read_source", "format_error")


def _build_adapter() -> str:
    """The adapter of the repository the page builds for (named by the adapters, never here)."""
    from repoforge.adapters import page_repos as PR
    from repoforge.irloop import common as K

    return K.repo_conf(PR.BUILD_REPO)["adapter"]


@lru_cache(maxsize=None)
def rule_operations(rule: str) -> tuple[str, ...]:
    """The catalogue operations the menu assembles for one rule (``parse(value_map)``, ``config_lookup``, ...)."""
    from repoforge.intent import menu as MN

    none = {k: "none" for k in ("error_class", "limit", "name", "pattern", "template", "unit")}
    choice = {"target": "type-opt", "param_name": "level", "type_name": "Level", "rules": [dict(none, rule=rule)]}
    spec, _ = MN.assemble(choice, {"adapter": _build_adapter(), "commit": "-", "tag": ""})
    out = []
    for o in spec["ops"]:
        if o["op"] in _PLUMBING:
            continue
        kind = (o.get("predicate") or o.get("grammar") or {}).get("kind")
        out.append(f"{o['op']}({kind})" if kind else o["op"])
    return tuple(dict.fromkeys(out))


def _row(r: dict[str, Any], accepted: bool, missing: str | None, rules: list[str], ops: list[str],
         kind: str | None) -> dict[str, Any]:
    return {"capability": r["capability"], "name": r["name"], "family": r.get("family"), "gap_rank": r.get("rank"),
            "accepted": accepted, "gap_kind": kind, "rules": rules, "operations": ops, "missing": missing, "by": "code"}


def mapping(target: str, gap_rows: list[dict[str, Any]], *, supported: bool,
            repo_model: dict[str, Any] | None) -> dict[str, Any]:
    from repoforge.intent import gates as G

    open_ids = {g.get("capability_id") for g in G.open_gaps(repo_model)} if repo_model else set()
    rows = []
    for r in gap_rows:
        kind = G.GAP_FIT.get(r["name"].strip().lower())
        if not supported:
            rows.append(_row(r, False, NOT_SUPPORTED, [], [], None))
        elif kind is None:
            rows.append(_row(r, False, NO_RULE, [], [], None))
        else:
            rules = sorted(G.GAP_ANSWERS[kind])
            ops = sorted({op for rule in rules for op in rule_operations(rule)})
            ok = r["capability"] in open_ids
            rows.append(_row(r, ok, None if ok else NO_EVIDENCE, rules, ops, kind))
    blocked: dict[str, int] = {}
    for x in rows:
        if not x["accepted"]:
            blocked[x["missing"]] = blocked.get(x["missing"], 0) + 1
    return {"target": target, "by": BY, "gaps_considered": len(rows), "accepted": sum(x["accepted"] for x in rows),
            "invalid_answers": 0, "mappings": rows,
            "catalogue_gaps": [{"missing": k, "blocks": v,
                                "capabilities": [x["name"] for x in rows if x["missing"] == k]}
                               for k, v in sorted(blocked.items(), key=lambda kv: (-kv[1], kv[0]))]}


def recompute(world: Path, targets: list[str], *, repo_models: Path | None = None) -> dict[str, Any]:
    """Rewrite ``world/mappings/<target>.json`` for each target from the world's active fit; returns the counts."""
    from repoforge.adapters import page_repos as PR
    from repoforge.world.schema import WorldGraph, canonical_json

    reg = {r["name"]: r for r in PR.registry()}
    models = repo_models or (P.ROOT / "docs" / "research" / "intent" / "model")
    g = WorldGraph.load(world / "graph")
    pol = RF.policy(world)
    out: dict[str, Any] = {}
    for t in targets:
        fit, study = RF.load_json(world / "fits" / f"{t}.json"), RF.load_json(world / "studies" / f"{t}.json")
        if fit is None or study is None:
            raise ValueError(f"{t}: no fit in this world version")
        supported = bool(reg.get(t, {}).get("create"))
        mp = models / t / "repo-model.json"
        model = json.loads(mp.read_text(encoding="utf-8")) if supported and mp.is_file() else None
        m = mapping(t, RF.gap_rows(g, fit, study, pol), supported=supported, repo_model=model)
        (world / "mappings").mkdir(parents=True, exist_ok=True)
        (world / "mappings" / f"{t}.json").write_text(canonical_json(m), encoding="utf-8", newline="\n")
        out[t] = {"gaps": m["gaps_considered"], "covered": m["accepted"],
                  "repo_model_sha256": hashlib.sha256(mp.read_bytes()).hexdigest() if model is not None else None,
                  "uncovered": m["gaps_considered"] - m["accepted"],
                  "covered_gaps": [x["capability"] for x in m["mappings"] if x["accepted"]]}
    return out
