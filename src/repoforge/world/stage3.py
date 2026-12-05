"""Stage 3 driver: per-application extraction, checks, then canonicalisation across applications.

Canonicalisation: code proposes merge candidates (token similarity of name, description and rule, within a domain);
the model groups them **by id only**; code accepts a member into a group only if its rule kind (does the behaviour
end in an error, or in a value?) agrees with the group representative's, so the examples of both fit one rule form.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from dataclasses import asdict
from typing import Any

from repoforge.world import extract as X
from repoforge.world import paths as P
from repoforge.world.fetch import CacheIndex
from repoforge.world.llm import NotInLog, WorldModel
from repoforge.world.schema import (Application, Capability, DocsEvidence, Domain, Example, Has, Rule, WorldGraph,
                                    canonical_json, make_id, short_hash, slug)

STOP = set("a an the of to in on for and or is are be by with as at it its this that from into when then given "
           "value values which their there each any all not no can will may must should if than more less only "
           "one two use used using user users library".split())
ERR = re.compile(r"\b(error|errors|raise[sd]?|reject(s|ed)?|fail(s|ed|ure)?|invalid|exception|abort(s|ed)?)\b", re.I)


def tokens(text: str) -> set[str]:
    out = set()
    for w in re.findall(r"[a-z][a-z0-9]+", text.lower()):
        if w in STOP or len(w) < 3:
            continue
        for suf in ("ing", "ed", "es", "s"):
            if w.endswith(suf) and len(w) - len(suf) >= 4:
                w = w[: -len(suf)]
                break
        out.add(w)
    return out


def rule_kind(c: dict[str, Any]) -> str:
    return "error" if ERR.search(c["then"]) else "value"


def jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def extract_all(m: WorldModel, k_sections: int, partial: bool = False) -> dict[str, Any]:
    inv = json.loads((P.WORLD / "inventory.json").read_text(encoding="utf-8"))
    doms = {d["id"]: d for d in inv["domains"]}
    index = CacheIndex(P.CACHE_INDEX, P.CACHE)
    fam = X.load_lexicon(P.WORLD / "families.json")
    eff = X.load_lexicon(P.WORLD / "effects.json")
    effect_ids = sorted(eff["tags"])
    kept: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    sections_read: dict[str, list[str]] = {}
    invalid = 0
    unread: list[dict[str, Any]] = []
    for app in sorted(inv["applications"], key=lambda a: a["id"]):
        secs = X.pick_sections(index, app["id"], k_sections)
        sections_read[app["id"]] = [s.id for s in secs]
        app_doms = [{"id": d, "name": doms[d]["name"]} for d in app["domain_ids"]]
        texts: dict[str, str] = {}
        for s in secs:
            if s.key not in texts:
                texts[s.key] = index.read(s.key)
            prompt, schema = X.question(app["name"], app["language"], app_doms, s, effect_ids)
            try:
                ans = m.ask(stage="s3", purpose=f"extract:{app['id']}:{s.id}", system=X.SYSTEM, prompt=prompt,
                            schema=schema, check=X.shape_check, max_tokens=3000)
            except NotInLog:
                if not partial:
                    raise
                unread.append({"app": app["id"], "section": s.id})  # paused before this section was read
                continue
            invalid += (ans.tries - 1) if ans.ok else ans.tries
            if not ans.ok:
                dropped.append({"app": app["id"], "section": s.id, "dropped": "INVALID_ANSWER",
                                "detail": "; ".join(ans.reasons)[:300]})
                continue
            for c in ans.data["capabilities"]:
                e = X.check_capability(c, app["id"], s, texts[s.key])
                e.family = X.family_of(X.cap_text(e), fam)
                e.tags = X.effect_tags(X.cap_text(e) + " " + " ".join(x["input"] + " " + x["outcome"] for x in e.examples),
                                       e.effects, eff)
                (dropped if e.dropped else kept).append(asdict(e))
    # per-application ids must be unique: a repeated name in one application gets its section's hash
    seen: dict[str, int] = defaultdict(int)
    for e in kept:
        seen[e["id"]] += 1
    for e in kept:
        if seen[e["id"]] > 1:
            e["id"] = e["id"] + "-" + short_hash(e["section"], e["name"], n=6)
    return {"kept": kept, "dropped": dropped, "sections": sections_read, "invalid_answers": invalid, "unread": unread}


# -- canonicalisation ---------------------------------------------------------------------------------------

MERGE_SYSTEM = ("You group descriptions of library behaviours. Two descriptions belong in one group only if they "
                "describe the same behaviour, so that one rule covers both. Answer with one JSON object that matches "
                "the schema, nothing else. Use only the ids listed.")


def components(items: list[dict[str, Any]], thr: float, cap: int = 10) -> list[list[dict[str, Any]]]:
    toks = {e["id"]: tokens(X.cap_text(e)) for e in items}
    edges = []
    for i, a in enumerate(items):
        for b in items[i + 1:]:
            if a["app"] == b["app"]:
                continue
            s = jaccard(toks[a["id"]], toks[b["id"]])
            if s >= thr:
                edges.append((s, a["id"], b["id"]))
    parent = {e["id"]: e["id"] for e in items}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    size = defaultdict(lambda: 1)
    for s, a, b in sorted(edges, key=lambda t: (-t[0], t[1], t[2])):  # strongest first, bounded size
        ra, rb = find(a), find(b)
        if ra != rb and size[ra] + size[rb] <= cap:
            parent[rb] = ra
            size[ra] += size[rb]
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for e in items:
        groups[find(e["id"])].append(e)
    return sorted((sorted(g, key=lambda e: e["id"]) for g in groups.values() if len(g) > 1), key=lambda g: g[0]["id"])


def ask_groups(m: WorldModel, comp: list[dict[str, Any]]) -> tuple[list[list[str]], int]:
    ids = [e["id"] for e in comp]
    lines = [f"{e['id']}: {e['name']} - given {e['given']}; when {e['when']}; then {e['then']}" for e in comp]
    prompt = ("Behaviours extracted from different libraries' documentation:\n" + "\n".join(lines) +
              "\n\nGroup the ids that describe the same behaviour. Leave out any id that matches no other. "
              "An id may appear in at most one group.")
    schema = {"type": "object", "required": ["groups"], "additionalProperties": False, "properties": {
        "groups": {"type": "array", "maxItems": len(ids), "items": {
            "type": "array", "minItems": 2, "maxItems": len(ids), "items": {"type": "string", "enum": ids}}}}}

    def check(d: Any) -> str | None:
        seen: set[str] = set()
        for g in d.get("groups", []):
            for x in g:
                if x not in ids:
                    return f"unknown id {x}"
                if x in seen:
                    return f"id {x} in two groups"
                seen.add(x)
        return None

    ans = m.ask(stage="s3", purpose="merge:" + short_hash(*ids), system=MERGE_SYSTEM, prompt=prompt, schema=schema,
                check=check, max_tokens=800)
    bad = (ans.tries - 1) if ans.ok else ans.tries
    return ([sorted(set(g)) for g in ans.data["groups"] if len(set(g)) > 1] if ans.ok else []), bad


def canonicalise(m: WorldModel, kept: list[dict[str, Any]], thr: float = 0.15, merge: bool = True) -> dict[str, Any]:
    by_dom: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for e in kept:
        by_dom[e["domain"]].append(e)
    groups: list[list[dict[str, Any]]] = []
    log: list[dict[str, Any]] = []
    invalid = 0
    for dom in sorted(by_dom):
        items = sorted(by_dom[dom], key=lambda e: e["id"])
        merged_ids: set[str] = set()
        for comp in components(items, thr):
            if not merge:  # the model step is off: code's candidates are recorded, nothing is merged
                log.append({"domain": dom, "proposed": [], "candidates": [e["id"] for e in comp], "accepted": [],
                            "rejected": [], "reason": "not shown to the model (model calls paused)"})
                continue
            proposed, bad = ask_groups(m, comp)
            invalid += bad
            byid = {e["id"]: e for e in comp}
            for g in proposed:
                mem = [byid[i] for i in g]
                rep = sorted(mem, key=lambda e: (-len(e["quotes"]), len(e["name"]), e["id"]))[0]
                ok = [e for e in mem if rule_kind(e) == rule_kind(rep)]
                rej = [e["id"] for e in mem if rule_kind(e) != rule_kind(rep)]
                log.append({"domain": dom, "proposed": g, "accepted": [e["id"] for e in ok], "rejected": rej,
                            "reason": "rule kind differs from the representative's" if rej else ""})
                if len(ok) > 1:
                    groups.append(ok)
                    merged_ids |= {e["id"] for e in ok}
        for e in items:
            if e["id"] not in merged_ids:
                groups.append([e])
    return {"groups": groups, "merge_log": log, "invalid_answers": invalid}


def build_graph(inv: dict[str, Any], groups: list[list[dict[str, Any]]]) -> WorldGraph:
    g = WorldGraph(domains=[Domain(**d) for d in inv["domains"]],
                   applications=[Application(**a) for a in inv["applications"]])
    evs: dict[str, DocsEvidence] = {}
    caps: dict[str, Capability] = {}
    has: dict[tuple[str, str], set[str]] = defaultdict(set)
    for grp in groups:
        rep = sorted(grp, key=lambda e: (-len(e["quotes"]), len(e["name"]), e["id"]))[0]
        cid = make_id("cap", rep["domain"].removeprefix("dom:"), rep["name"])
        if cid in caps:  # a name clash between capabilities that were not merged: disambiguate by content
            name = f"{rep['name']} {short_hash(rep['id'], n=4)}"
            cid = make_id("cap", rep["domain"].removeprefix("dom:"), name)
        else:
            name = rep["name"]
        exs: list[Example] = []
        for e in [rep] + [x for x in grp if x is not rep]:
            for ex in e["examples"]:
                if len(exs) < 4 and all((ex["input"], ex["outcome"]) != (y.input, y.outcome) for y in exs):
                    exs.append(Example(input=ex["input"], outcome=ex["outcome"]))
        tags = sorted({t for e in grp for t in e["tags"]})
        if len(tags) > 1 and "pure" in tags:
            tags.remove("pure")
        caps[cid] = Capability(id=cid, domain_id=rep["domain"], name=name, description=rep["description"],
                               family=rep["family"], rule=Rule(given=rep["given"], when=rep["when"], then=rep["then"]),
                               examples=exs, effect_tags=tags, sources=sorted(e["id"] for e in grp))
        for e in grp:
            for q in e["quotes"]:
                eid = X.evidence_id(q["cache_entry"], q["offset"], q["excerpt"])
                evs[eid] = DocsEvidence(id=eid, cache_entry=q["cache_entry"], excerpt=q["excerpt"], offset=q["offset"])
                has[(e["app"], cid)].add(eid)
    g.capabilities = list(caps.values())
    g.evidence = list(evs.values())
    g.edges = [Has(application=a, capability=c, status="full", evidence_ids=sorted(v)) for (a, c), v in has.items()]
    return g


def verify_quotes(g: WorldGraph, index: CacheIndex) -> tuple[int, int, list[str]]:
    ok, bad = 0, []
    for e in g.evidence:
        if isinstance(e, DocsEvidence):
            t = index.read(e.cache_entry)
            if t[e.offset:e.offset + len(e.excerpt)] == e.excerpt:
                ok += 1
            else:
                bad.append(e.id)
    return ok, len(bad), bad


def run(mode: str = "live", k_sections: int = 5, model: WorldModel | None = None,
        partial: bool = False) -> dict[str, Any]:
    """``partial``: replay what the decision log holds, skip sections it has no answer for, and merge nothing (the
    merge step needs the model)."""
    m = model or P.model(mode)
    ex = extract_all(m, k_sections, partial)
    can = canonicalise(m, ex["kept"], merge=not partial)
    live = P.is_live(m, mode)
    inv = json.loads(P.read(live, P.WORLD / "inventory.json").read_text(encoding="utf-8"))
    g = build_graph(inv, can["groups"])
    from repoforge.world.schema import validate

    errs = validate(g)
    out = P.out(live, P.WORLD / "extraction")
    out.mkdir(parents=True, exist_ok=True)
    (out / "kept.json").write_text(canonical_json(sorted(ex["kept"], key=lambda e: e["id"])), encoding="utf-8", newline="\n")
    (out / "dropped.json").write_text(canonical_json(ex["dropped"]), encoding="utf-8", newline="\n")
    (out / "sections.json").write_text(canonical_json(ex["sections"]), encoding="utf-8", newline="\n")
    (out / "merges.json").write_text(canonical_json(can["merge_log"]), encoding="utf-8", newline="\n")
    g.dump(P.out(live, P.GRAPH))
    ok, nbad, bad = verify_quotes(g, CacheIndex(P.read(live, P.CACHE_INDEX), P.CACHE))
    rep = {"kept": len(ex["kept"]), "dropped": len(ex["dropped"]), "canonical": len(g.capabilities),
           "evidence": len(g.evidence), "quotes_verified": ok, "quotes_failed": nbad, "validator_errors": errs,
           "invalid_answers": ex["invalid_answers"] + can["invalid_answers"], "partial": partial,
           "sections_unread": len(ex["unread"]), "merge_step": "skipped (model paused)" if partial else "model"}
    (out / "unread.json").write_text(canonical_json(ex["unread"]), encoding="utf-8", newline="\n")
    (out / "report.json").write_text(canonical_json(rep), encoding="utf-8", newline="\n")
    return rep
