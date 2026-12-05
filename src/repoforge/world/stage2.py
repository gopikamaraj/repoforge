"""Stage 2 driver: domains -> applications -> checks -> ``world/inventory.json``.

``live``: the model answers (logged) and the network is used for ``ls-remote`` and clones (allowlisted hosts only).
``replay``: the decision log answers and every check is re-derived from the cache and ``world/fetch-log.json``
(the refs each clone used); no model and no network.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from repoforge.world import fetch as F
from repoforge.world import paths as P
from repoforge.world.inventory import (AppCheck, Seed, changelog_files, check_app, choose_apps, propose_apps,
                                       propose_domains, write_inventory, _doc_files)
from repoforge.world.llm import WorldModel
from repoforge.world.schema import Application, Domain, canonical_json, make_id, slug

FETCH_LOG = P.WORLD / "fetch-log.json"


def _offline_check(a: AppCheck, rec: dict[str, Any], index: F.CacheIndex) -> AppCheck:
    """Re-derive a check from the cache and the recorded fetch (replay)."""
    for k in ("kept", "reason", "sha", "ref", "licence", "licence_files", "docs", "docs_bytes"):
        setattr(a, k, rec[k])
    return a


def run(mode: str = "live", model: WorldModel | None = None) -> dict[str, Any]:
    seed = Seed.load(P.WORLD / "seed.json")
    m = model or P.model(mode)
    live = mode == "live"
    index = F.CacheIndex(P.read(live, P.CACHE_INDEX), P.CACHE)
    index.path = P.out(live, P.CACHE_INDEX)
    seen_log = P.read(live, FETCH_LOG)
    fetch_log: dict[str, Any] = json.loads(seen_log.read_text(encoding="utf-8")) if seen_log.is_file() else {}
    refused: list[str] = []
    report: dict[str, Any] = {"domains_proposed": [], "domains_dropped": [], "apps": [], "refused_hosts": refused,
                              "invalid_answers": 0}

    ans = propose_domains(m, seed)
    report["invalid_answers"] += ans.tries - 1 if ans.ok else ans.tries
    proposed = ans.data["domains"] if ans.ok else []
    names = {slug(d["name"]): d for d in proposed}
    for r in seed.required_domains:  # the three hackathon domains must be present (the prompt names them)
        if slug(r) not in names:
            names[slug(r)] = {"name": r, "description": "", "added": "required"}
    domains_in = list(names.values())
    if len(domains_in) < seed.min_domains + 2:  # thin list: add the fallback suggestions
        for fb in seed.fallback_domains:
            if slug(fb) not in names:
                names[slug(fb)] = {"name": fb, "description": "", "added": "fallback"}
        domains_in = list(names.values())
    report["domains_proposed"] = [{"name": d["name"], "added": d.get("added", "model")} for d in domains_in]

    checks_by_domain: dict[str, list[AppCheck]] = {}
    for d in domains_in:
        a = propose_apps(m, d["name"], d["description"])
        report["invalid_answers"] += a.tries - 1 if a.ok else a.tries
        cands = [AppCheck(name=x["name"], language=x["language"], github=x["github"], paths=x["paths"],
                          domain=d["name"]) for x in (a.data["applications"] if a.ok else [])]
        for req in seed.required_apps:
            if slug(req["domain"]) != slug(d["name"]):
                continue
            hit = next((c for c in cands if c.github.lower() == req["github"].lower()), None)
            if hit:
                hit.source = "required"
            else:
                cands.insert(0, AppCheck(name=req["name"], language=req["language"], github=req["github"],
                                         paths=req["paths"], domain=d["name"], source="required"))
        for c in cands:
            key = c.github.lower() + "|" + ",".join(c.paths)
            if key in fetch_log:
                _offline_check(c, fetch_log[key], index)
            elif mode == "live":
                check_app(c, P.CACHE, index, refused)
                fetch_log[key] = {k: v for k, v in asdict(c).items()
                                  if k in ("kept", "reason", "sha", "ref", "licence", "licence_files", "docs",
                                           "docs_bytes")}
                P.out(live, FETCH_LOG).write_text(canonical_json(fetch_log), encoding="utf-8", newline="\n")
                index.save()
            else:
                c.reason = "not fetched (replay mode, no fetch record)"
        checks_by_domain[d["name"]] = cands

    domains: list[Domain] = []
    apps: dict[str, Application] = {}
    seen_repo: dict[str, str] = {}
    for d in domains_in:
        cands = checks_by_domain[d["name"]]
        for c in cands:  # one repository is one application, whatever name it is given in another domain
            r = c.github.lower() + "|" + ",".join(c.paths)
            if c.kept and r in seen_repo and seen_repo[r] != make_id("app", c.language, c.name):
                c.name = seen_repo[r].split(":", 2)[2]
        chosen = choose_apps(cands, seed.apps_min, seed.apps_max)
        langs = sorted({c.language for c in chosen})
        rec = {"domain": d["name"], "candidates": [asdict(c) for c in cands], "chosen": [c.name for c in chosen],
               "languages": langs}
        report["apps"].append(rec)
        if len(chosen) < 3:
            report["domains_dropped"].append({"name": d["name"], "reason": f"only {len(chosen)} qualifying applications"})
            continue
        dom = Domain(id=make_id("dom", d["name"]), name=d["name"], description=d["description"] or d["name"])
        domains.append(dom)
        for c in chosen:
            aid = make_id("app", c.language, c.name)
            seen_repo[c.github.lower() + "|" + ",".join(c.paths)] = aid
            if aid in apps:
                apps[aid].domain_ids = sorted(set(apps[aid].domain_ids) | {dom.id})
                continue
            apps[aid] = Application(id=aid, name=slug(c.name), domain_ids=[dom.id], language=c.language,
                                    repo_url=f"https://github.com/{c.github}",
                                    docs_urls=[F.raw_url(f"https://github.com/{c.github}", c.sha, p) for p in c.docs[:5]],
                                    licence=c.licence, version=f"{c.ref}@{c.sha}")
    live = P.is_live(m, mode)
    index.path = P.out(live, P.CACHE_INDEX)
    write_inventory(P.out(live, P.WORLD / "inventory.json"), domains, list(apps.values()))
    index.save()
    report["kept_domains"] = [d.id for d in domains]
    report["kept_apps"] = sorted(apps)
    P.out(live, P.WORLD / "inventory-report.json").write_text(canonical_json(report), encoding="utf-8", newline="\n")
    return report
