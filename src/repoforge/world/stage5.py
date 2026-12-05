"""Stage 5 driver: gaps per target, ranked, flagged, with scenarios for the top gaps.

Writes ``world/gaps/<target>.json``. Scenarios go through Stage 6(c)'s free-text review before any use; a flagged
scenario is written to ``world/review/`` and never used.
"""

from __future__ import annotations

import json
import re
import tomllib
from collections import Counter
from pathlib import Path
from typing import Any

from repoforge.world import fit as FT
from repoforge.world import gaps as G
from repoforge.world import guard as GD
from repoforge.world import paths as P
from repoforge.world.extract import load_lexicon
from repoforge.world.llm import WorldModel
from repoforge.world.schema import DocsEvidence, Scenario, WorldGraph, canonical_json, short_hash, slug

SCN_SYSTEM = ("You write short user scenarios for software features. Answer with one JSON object that matches the "
              "schema, nothing else. Cite only the evidence ids listed.")


def contract_texts(adapter: str) -> list[str]:
    out = []
    for c in sorted((P.ROOT / "contracts" / adapter).glob("**/contract.toml")):
        t = tomllib.loads(c.read_text(encoding="utf-8"))
        task = t.get("task") or {}
        out.append(" ".join(str(x) for x in (task.get("id", ""), task.get("title", ""), task.get("summary", ""),
                                              (t.get("feature") or {}).get("summary", ""), c.parent.name)))
    return out


def build_rows(graph: WorldGraph, fitres: dict[str, Any], study: dict[str, Any], policy: dict[str, Any],
               full_clone: Path | None, src_paths: list[str]) -> list[dict[str, Any]]:
    caps = {c.id: c for c in graph.capabilities}
    apps = {a.id: a for a in graph.applications}
    peers = G.peers_of(graph, fitres["self_apps"])
    names = {FT.norm(s["qualname"].split(".")[-1]) for s in study["symbols"]}
    names |= {FT.norm(p) for s in study["symbols"] for p in s["params"]}
    files_of = {s["id"]: s["file"] for s in study["symbols"]}
    rows = []
    for r in fitres["map"]:
        if r["status"] not in ("absent", "partial"):
            continue
        pe = peers.get(r["capability"], [])
        if not pe:
            continue
        c = caps[r["capability"]]
        prop = G.proposed_names(c, r["terms"])
        novel, free = G.novelty(prop, names)
        reason = GD.reject_reason(c.effect_tags, policy)
        up = G.upstream_later(full_clone, fitres["pin"], r["terms"], src_paths)
        top = r["candidates"][:3]
        rows.append({"capability": c.id, "name": c.name, "family": c.family, "status": r["status"],
                     "peers": pe, "peer_languages": sorted({apps[a].language for a in pe}),
                     "anchors": len(r["candidates"]), "files": len({files_of.get(x) for x in top}) if top else 3,
                     "rule_chars": len(c.rule.when) + len(c.rule.then), "proposed_names": prop,
                     "novel": novel, "free_names": free, "effect_tags": c.effect_tags,
                     "rejected": reason, "upstream": up,
                     "flags": sorted(([] if novel else ["not_novel"]) + (["forbidden_effect"] if reason else []) +
                                     (["upstream_later"] if up.get("later") else []))})
    return rows


def scenario(m: WorldModel, graph: WorldGraph, target: str, row: dict[str, Any]) -> tuple[Scenario | None, dict]:
    c = next(x for x in graph.capabilities if x.id == row["capability"])
    ev = {e.id: e for e in graph.evidence}
    cites = []
    for e in graph.edges:
        if getattr(e, "kind", "") == "has" and e.capability == c.id and e.application in row["peers"]:
            for x in e.evidence_ids:
                if isinstance(ev.get(x), DocsEvidence):
                    cites.append((x, e.application, ev[x].excerpt))
    cites = sorted(cites)[:6]
    lines = "\n".join(f"{i}: {a}: \"{q[:200]}\"" for i, a, q in cites)
    prompt = (f"Library {target} lacks this behaviour, which these other libraries document:\n"
              f"{c.name}: given {c.rule.given}; when {c.rule.when}; then {c.rule.then}.\nEvidence:\n{lines}\n\n"
              f"Write a scenario of 2 to 4 sentences: who, using {target}, needs this behaviour and why. Mention that "
              "other libraries offer it. Plain, neutral language. Cite 1-3 evidence ids.")
    ids = [i for i, _, _ in cites]
    schema = {"type": "object", "required": ["text", "evidence"], "additionalProperties": False, "properties": {
        "text": {"type": "string", "maxLength": 700},
        "evidence": {"type": "array", "minItems": 1, "maxItems": 3, "items": {"type": "string", "enum": ids}}}}

    def check(d: Any) -> str | None:
        n = len([s for s in re.split(r"(?<=[.!?])\s+", d.get("text", "").strip()) if s])
        if not 2 <= n <= 4:
            return f"the text has {n} sentences, not 2-4"
        if GD.malformed(d.get("text", "")):
            return "the text contains markup or a repeated token; write plain sentences only"
        return None

    ans = m.ask(stage="s5", purpose=f"scenario:{target}:{c.id}", system=SCN_SYSTEM, prompt=prompt, schema=schema,
                check=check, max_tokens=500)
    if not ans.ok:
        return None, {"invalid": ans.tries, "reasons": ans.reasons}
    sid = "scn:" + slug(c.id.split(":", 2)[2]) + ":" + short_hash(target, ans.data["text"], n=8)
    return Scenario(id=sid, capability_id=c.id, text=ans.data["text"].strip(),
                    evidence_ids=sorted(set(ans.data["evidence"]))), {"invalid": ans.tries - 1}


def run(target: str, *, mode: str = "live", model: WorldModel | None = None, full_clone: Path | None = None,
        src_paths: list[str] | None = None, scenarios: int = 10, adapter: str | None = None,
        fit_name: str | None = None) -> dict[str, Any]:
    m = model or P.model(mode)
    live = mode == "live"
    graph = WorldGraph.load(P.read(live, P.GRAPH))
    fit_name = fit_name or target
    fitres = json.loads(P.read(live, P.WORLD / "fits" / f"{fit_name}.json").read_text(encoding="utf-8"))
    study = json.loads(P.read(live, P.WORLD / "studies" / f"{fit_name}.json").read_text(encoding="utf-8"))
    policy = GD.load_policy(P.WORLD / "policy.toml")
    fam = load_lexicon(P.WORLD / "families.json")
    existing = G.existing_task_families(contract_texts(adapter), fam) if adapter else Counter()
    rows = build_rows(graph, fitres, study, policy, full_clone, src_paths or [])
    eligible = [r for r in rows if not r["rejected"]]
    ranked = G.score_gaps(eligible, existing)
    rejected = sorted((r for r in rows if r["rejected"]), key=lambda r: r["capability"])
    scns, reviews, bad = [], [], 0
    for r in [x for x in ranked if "upstream_later" not in x["flags"] and x["novel"]][:scenarios]:
        s, info = scenario(m, graph, target, r)
        bad += info["invalid"]
        if s is None:
            r["scenario"] = None
            continue
        hits = GD.filter_text(s.text, policy)
        r["scenario"] = s.model_dump()
        r["scenario_filter"] = hits
        scns.append(s)
        if hits:
            reviews.append({"id": s.id, "text": s.text, "hits": hits, "stage": "5"})
    res = {"target": fit_name, "pin": fitres["pin"], "domains": fitres["domains"],
           "existing_task_families": dict(sorted(existing.items())), "weights": G.W, "gaps": ranked,
           "rejected_forbidden": rejected, "counts": {"gaps": len(rows), "eligible": len(eligible),
                                                      "rejected_forbidden": len(rejected),
                                                      "not_novel": sum(1 for r in rows if not r["novel"]),
                                                      "upstream_later": sum(1 for r in rows if r["upstream"].get("later")),
                                                      "scenarios": len(scns)},
           "invalid_answers": bad}
    live = P.is_live(m, mode)
    gaps = P.out(live, P.WORLD / "gaps")
    gaps.mkdir(parents=True, exist_ok=True)
    (gaps / f"{fit_name}.json").write_text(canonical_json(res), encoding="utf-8", newline="\n")
    if reviews:
        review = P.out(live, P.WORLD / "review")
        review.mkdir(parents=True, exist_ok=True)
        (review / f"scenarios-{fit_name}.json").write_text(canonical_json(reviews), encoding="utf-8",
                                                                      newline="\n")
    return res
