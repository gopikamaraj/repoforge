"""Stage 4 driver: ``repoforge world fit --repo <path> --pin <sha>``.

Writes ``world/fits/<name>.json`` (the capability map with every check) and ``world/studies/<name>.json``.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from repoforge.world import fit as FT
from repoforge.world import paths as P
from repoforge.world.adapters import study as make_study
from repoforge.world.llm import WorldModel
from repoforge.world.schema import Capability, DocsEvidence, WorldGraph, canonical_json, slug

DOMAIN_SYSTEM = ("You place a software library into a catalogue of domains. Answer with one JSON object that matches "
                 "the schema, nothing else. Use only the domain ids listed, or 'new' if none fits.")


def readme_head(t: FT.Target, n: int = 2500) -> str:
    for f in sorted(t.doc_text, key=lambda f: (f.count("/"), not f.lower().startswith("readme"), f)):
        if Path(f).name.lower().startswith("readme"):
            return t.doc_text[f][:n]
    return ""


def pick_domains(m: WorldModel, t: FT.Target, graph: WorldGraph) -> tuple[list[str], dict[str, Any]]:
    ids = [d.id for d in graph.domains]
    lines = "\n".join(f"{d.id}: {d.name} - {d.description[:160]}" for d in sorted(graph.domains, key=lambda d: d.id))
    names = Counter(s.qualname.split(".")[0] for s in t.study.symbols if s.kind in ("class", "function"))
    api = ", ".join(sorted(names)[:120])
    prompt = (f"Library {t.name} ({t.study.language}).\nREADME (start):\n<<<\n{readme_head(t)}\n>>>\n"
              f"Public names (sample): {api}\n\nDomains:\n{lines}\n\nWhich domains does this library belong to? "
              "List 1 or 2 ids, the main one first. Answer 'new' alone only if no listed domain fits; then name the "
              "new domain.")
    schema = {"type": "object", "required": ["domains", "new_domain"], "additionalProperties": False, "properties": {
        "domains": {"type": "array", "minItems": 1, "maxItems": 2, "items": {"type": "string", "enum": ids + ["new"]}},
        "new_domain": {"type": "string", "maxLength": 60}}}

    def check(d: Any) -> str | None:
        return None if d.get("domains") else "no domain"

    ans = m.ask(stage="s4", purpose=f"domain:{t.name}", system=DOMAIN_SYSTEM, prompt=prompt, schema=schema,
                check=check, max_tokens=200)
    if not ans.ok:
        return [], {"answer": None, "invalid": ans.tries}
    ds = [x for x in ans.data["domains"] if x != "new"]
    # an id next to 'new' is kept: the listed domain fits, and the proposed new one is recorded
    return ds, {"answer": ans.data, "invalid": ans.tries - 1,
                "new_domain_proposed": ans.data.get("new_domain") if "new" in ans.data["domains"] else None}


def quotes_of(graph: WorldGraph, cap: Capability) -> list[str]:
    ev = {e.id: e for e in graph.evidence}
    out = []
    for e in graph.edges:
        if getattr(e, "kind", "") == "has" and e.capability == cap.id:
            for x in e.evidence_ids:
                if isinstance(ev.get(x), DocsEvidence):
                    out.append(ev[x].excerpt)
    return out


def specific_terms(caps: list[Capability], terms: dict[str, list[str]]) -> set[str]:
    """A term is specific if at most max(2, 10%) of the domain's capabilities use it."""
    df = Counter(FT.norm(t) for c in caps for t in {FT.norm(x) for x in terms[c.id]})
    lim = max(2, len(caps) // 10)
    return {t for t, n in df.items() if n <= lim}


def fit(name: str, repo: Path, pin: str, language: str, *, mode: str = "live", model: WorldModel | None = None,
        limit_paths: list[str] | None = None, graph_dir: Path | None = None, out_name: str | None = None,
        batch: int = 4, domains: list[str] | None = None, mechanical_only: bool = False) -> dict[str, Any]:
    """``mechanical_only``: no model at all (the domains must be given); every status comes from the mechanical
    checks through ``fit.decide`` with no model verdict."""
    m = None if mechanical_only else (model or P.model(mode))
    if mechanical_only and domains is None:
        raise ValueError("a mechanical-only fit needs the domains")
    live = mode == "live" and not mechanical_only
    graph = WorldGraph.load(graph_dir or P.read(live, P.GRAPH))
    st = make_study(repo, pin, language, name, limit_paths)
    t = FT.Target(name, repo, pin, st)
    t.load_text()
    out_name = out_name or slug(name)
    studies = P.out(live, P.WORLD / "studies")
    studies.mkdir(parents=True, exist_ok=True)
    (studies / f"{out_name}.json").write_text(canonical_json(st.to_json()), encoding="utf-8", newline="\n")
    if domains is None:
        domains, dom_rec = pick_domains(m, t, graph)
    else:
        dom_rec = {"answer": "given", "invalid": 0}
    caps = sorted((c for c in graph.capabilities if c.domain_id in domains), key=lambda c: c.id)
    # a target's own documentation must not count as peer evidence for itself
    self_apps = sorted(a.id for a in graph.applications if a.repo_url.rstrip("/").lower().endswith("/" + name.lower())
                       or a.name == slug(name))
    terms = {c.id: FT.terms_for(c, quotes_of(graph, c)) for c in caps}
    spec = specific_terms(caps, terms)
    sym = {s.id: s for s in st.symbols}
    rows: list[dict[str, Any]] = []
    pending = []
    for c in caps:
        checks = FT.mechanical(t, terms[c.id], spec)
        cands = FT.candidates(t, c, terms[c.id])
        pending.append((c, cands, checks))
    invalid = dom_rec.get("invalid", 0)
    for i in range(0, len(pending), batch):
        chunk = pending[i:i + batch]
        tag = ",".join(slug(c.id)[-24:] for c, _, _ in chunk)
        if m is None:
            verdicts, bad = {}, 0
        else:
            verdicts, bad = FT.ask_batch(m, name, [(c, cands) for c, cands, _ in chunk], sym, tag)
        invalid += bad
        for c, cands, checks in chunk:
            v = verdicts.get(c.id) or {}
            status, syms, disagree = FT.decide(v.get("status"), v.get("symbols", []), checks, set(sym),
                                               FT.peer_terms(c, quotes_of(graph, c)))
            rows.append({"capability": c.id, "name": c.name, "family": c.family, "model_status": v.get("status"),
                         "model_symbols": v.get("symbols", []), "status": status, "symbols": syms,
                         "disagreement": disagree, "terms": terms[c.id],
                         "checks": [x.model_dump() for x in checks], "candidates": [x["id"] for x in cands]})
    counts = Counter(r["status"] for r in rows)
    res = {"target": name, "repo_path": repo.as_posix() if not repo.is_absolute() else _rel(repo), "pin": pin,
           "language": language, "domains": domains, "domain_answer": dom_rec.get("answer"), "self_apps": self_apps,
           "symbols": len(st.symbols), "source_files": len(st.source_files), "doc_files": len(st.doc_files),
           "counts": {k: counts.get(k, 0) for k in ("full", "partial", "absent", "undetermined")},
           "disagreements": sum(1 for r in rows if r["disagreement"]), "invalid_answers": invalid,
           "verdicts": "mechanical only (model paused)" if mechanical_only else "model + mechanical", "map": rows}
    fits = P.out(live or (m is not None and P.is_live(m, mode)), P.WORLD / "fits")
    fits.mkdir(parents=True, exist_ok=True)
    (fits / f"{out_name}.json").write_text(canonical_json(res), encoding="utf-8", newline="\n")
    return res


def _rel(p: Path) -> str:
    try:
        return p.resolve().relative_to(P.ROOT).as_posix()
    except ValueError:
        return re.sub(r"^.*?/(workspace|world)/", r"\1/", p.as_posix())
