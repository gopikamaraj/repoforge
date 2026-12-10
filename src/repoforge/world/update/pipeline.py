"""``repoforge world update`` (v2.0 Stage 1) and ``world experiment`` (Stage 1b): ten steps, each written to
``runs/world/<run-id>/steps/NN-<name>.json``, replayable with no network and no model.

The run works on a **sandbox**: the base version's files materialised under ``runs/world/<run-id>/world/``. Nothing
under ``world/`` changes until step 7 writes version n+1 into the store; an ``update`` then makes it active, an
``experiment`` never does (``world adopt`` does that later). ``--mode replay`` re-runs every step into
``runs/world/<run-id>/replay/`` from the HTTP cache, the document cache and the run's decision log, and compares the
outputs byte for byte.

Determinism: the run's clock (``started``) is recorded once in ``run.json`` and reused by replay; every list is sorted;
JSON is canonical.
"""

from __future__ import annotations

import filecmp
import json
import shutil
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from repoforge.adapters.world_targets import DEFAULT_TARGETS
from repoforge.world import extract as X
from repoforge.world import paths as P
from repoforge.world import stage3 as S3
from repoforge.world.fetch import CacheIndex
from repoforge.world.inventory import AppCheck, check_app
from repoforge.world.llm import NotInLog, WorldModel, ids_check
from repoforge.world.schema import (Application, Capability, DocsEvidence, Domain, Example, Has, Rule, WorldGraph,
                                    canonical_json, make_id, short_hash, slug)
from repoforge.world.update import discover as D
from repoforge.world.update import refit as RF
from repoforge.world.update import sections as SC
from repoforge.world.update.net import Http
from repoforge.world.versions import Store, VersionError, files_diff

RUNS = P.ROOT / "runs" / "world"
STEPS = ("domain", "discovery", "fetch", "extraction", "merge", "review", "version", "refit", "operations", "report")
SOURCES = ("auto", "local", "frontier")
DISCOVERY_V = 3  # V20-D20; 3: a new domain's profile is seeded from its definition (V20-D28)
REFIT_V = 2  # V20-D32; 2: a person's absence decision carries forward while the same disagreement remains


class UpdateError(RuntimeError):
    pass


ENTERED_BY_SESSION = "Claude Code session (at the owner's request)"  # C2: human input typed on the command line


@dataclass
class Settings:
    run_id: str
    domain: str  # an existing domain id, or new:"name"
    peers: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=lambda: ["auto", "local"])
    provider: str | None = None
    review: str = "auto"
    base: int | None = None  # the version the sandbox starts from (default: the active one)
    experiment: bool = False
    top_n: int = 4
    k_sections: int = 4
    min_stars: int = 300
    readme_pool: int = 30
    targets: list[str] = field(default_factory=lambda: list(DEFAULT_TARGETS))
    budget: int = 120  # local model calls per run
    started: str = ""
    inputs: str = ""  # the experiment's input combination label, for compare
    human: str | None = None  # a JSON file: human-entered peers, capabilities and review decisions
    refetch: bool = False
    review_of: str = ""  # a review run: the run whose queue a person decided (same base, its recorded answers)
    supersedes: int | None = None  # a review run of an update may replace that update's version while it is active
    reviewer: str = ""  # V20-D33: who decided a review run ("" in old runs: recorded as "person", no provenance field)
    refit_v: int = 1  # 1: decisions from this run's human input only (old runs replay unchanged); 2: V20-D32
    discovery_v: int = 1  # the discovery algorithm a run used (recorded, so old runs replay unchanged); new: 2
    session: str = "cli"  # who started it: "cli", or an anonymous UI session id (never personal data)
    # who typed the human input (C2) and the named peers (C3): "person" (the page, or --entered-by person) or
    # ENTERED_BY_SESSION (a command-line run). "" in runs recorded before: they keep "person" and replay unchanged.
    entered_by: str = ""

    @property
    def discovery_on(self) -> bool:
        return "auto" in self.sources

    @property
    def model_on(self) -> bool:
        return "local" in self.sources

    def check(self) -> None:
        bad = [s for s in self.sources if s not in SOURCES]
        if bad:
            raise UpdateError(f"unknown sources {bad}; use {', '.join(SOURCES)}")
        if self.review not in ("auto", "queue"):
            raise UpdateError("--review is auto or queue")
        if "frontier" in self.sources and not self.provider:
            raise UpdateError("--sources frontier needs --provider anthropic|gemini|vertex")


def _w(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(canonical_json(obj), encoding="utf-8", newline="\n")


class UpdateRun:
    @property
    def reviewer(self) -> str:
        """Who decided this review run's items (V20-D33); old runs and the UI: "person"."""
        return self.s.reviewer or "person"

    @property
    def reviewer_text(self) -> str:
        return self.s.reviewer or "a person"

    def __init__(self, s: Settings, *, mode: str = "live", runs: Path = RUNS, store: Store | None = None,
                 http: Http | None = None, model: WorldModel | None = None, resume: bool = False,
                 frontier: Any = None) -> None:
        """``frontier``: a ``world.providers`` client (a visitor key from the session store, or a test double).
        Without one, the house credential is used only when the owner set ``REPOFORGE_ALLOW_PAID=1``; otherwise the
        frontier source is recorded as not run (B3). In replay the decision log answers and no provider is built."""
        import os

        s.check()
        self.s, self.mode, self.resume = s, mode, resume
        self.dir = runs / s.run_id
        self.out = self.dir if mode == "live" else self.dir / "replay"
        self.store = store or Store(P.WORLD)
        self.world = self.out / "world"  # the sandbox
        self.http = http or Http(P.CACHE, mode=mode)
        fnote = self.dir / "frontier.json"
        pv = None
        if "frontier" not in s.sources:
            self.frontier_note = "not requested"
        elif mode != "live":
            self.frontier_note = (json.loads(fnote.read_text(encoding="utf-8"))["note"] if fnote.is_file() else
                                  "not run: frontier models are paid or billed to credits and need the owner's yes "
                                  "(v2.0 B3)")
        elif frontier is not None or os.environ.get("REPOFORGE_ALLOW_PAID") == "1":
            from repoforge.world.providers import house_provider

            pv = frontier or house_provider(s.provider or "", env_file=_env_file())
            self.frontier_note = f"on: {pv.name} {pv.model} ({pv.credential})"
        else:
            self.frontier_note = ("not run: frontier models are paid or billed to credits and need the owner's yes "
                                  "(v2.0 B3)")
        if mode == "live" and "frontier" in s.sources:
            _w(fnote, {"note": self.frontier_note})
        self.model = model or WorldModel(mode="live" if mode == "live" else "replay", log_dir=self.dir / "decisions",
                                         calls_log=self.dir / "model-calls.jsonl", drafts_root=P.DRAFTS, lock=P.LOCK,
                                         budget=s.budget, env_file=_env_file(), provider=pv)
        # a model answers when the local model is an input, or when the frontier model is on (it then answers alone)
        self.model_on = s.model_on or self.frontier_note.startswith("on:")
        self.model_label = ("frontier model (" + self.frontier_note.split(" (")[0].removeprefix("on: ") + ")"
                            if self.frontier_note.startswith("on:") else "local model")
        self.step: dict[str, Any] = {}
        import time

        self.timing: dict[str, float] = {}
        self._t = time.monotonic()

    # --- plumbing ----------------------------------------------------------------------------------------------

    def save(self, n: int, name: str, data: Any) -> None:
        import time

        self.step[name] = data
        _w(self.out / "steps" / f"{n:02d}-{name}.json", data)
        now = time.monotonic()
        self.timing[name] = round(now - self._t, 1)
        self._t = now
        _w(self.out / "timing.json", self.timing)  # wall clock: outside steps/ and world/, never compared

    def seed_sandbox(self) -> int:
        base = self.s.base if self.s.base is not None else self.store.active()
        if base is None:
            raise UpdateError("no world version yet: run `repoforge world versions --init`")
        if self.world.exists():
            shutil.rmtree(self.world)
        for rel, sha in self.store.manifest(base)["files"].items():
            t = self.world / rel
            t.parent.mkdir(parents=True, exist_ok=True)
            t.write_bytes((self.store.objects / sha).read_bytes())
        return base

    def graph(self) -> WorldGraph:
        return WorldGraph.load(self.world / "graph")

    def provenance(self) -> dict[str, Any]:
        p = self.world / "graph" / "provenance.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {
            "schema": "repoforge.world.provenance/1", "domains": {}, "applications": {}, "capabilities": {},
            "merges": [], "absences": []}

    # --- the steps ---------------------------------------------------------------------------------------------

    def run(self) -> dict[str, Any]:
        if self.mode == "live":
            if self.resume:
                if not (self.dir / "run.json").is_file():
                    raise UpdateError(f"no run {self.s.run_id} to resume")
                if (self.dir / "steps" / "10-report.json").is_file():
                    raise UpdateError(f"run {self.s.run_id} finished; replay it with --mode replay")
                with (self.dir / "resumed.jsonl").open("a", encoding="utf-8", newline="\n") as fh:
                    fh.write(json.dumps({"at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                         "steps_before": sorted(f.name for f in (self.dir / "steps").glob("*.json"))
                                         if (self.dir / "steps").is_dir() else []}) + "\n")
            elif (self.dir / "run.json").exists():
                raise UpdateError(f"run {self.s.run_id} exists; resume it with --resume, replay it with --mode replay "
                                  "or pick a new id")
        if self.mode == "live" and not self.resume:
            self.s.started = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            self.s.discovery_v = DISCOVERY_V
            self.s.refit_v = REFIT_V
            if self.s.base is None:
                self.s.base = self.store.active()
            if self.s.human:
                self.s.human = json.dumps(json.loads(Path(self.s.human).read_text(encoding="utf-8")), sort_keys=True)
            _w(self.dir / "run.json", asdict(self.s))
        self.human = json.loads(self.s.human) if self.s.human else {}
        base = self.seed_sandbox()
        self.base = base
        prov = self.provenance()
        g = self.graph()
        dom = self.step_domain(g, prov)
        peers = self.step_discovery(g, dom)
        apps = self.step_fetch(dom, peers)
        ext = self.step_extraction(dom, apps)
        merged = self.step_merge(g, dom, ext)
        accepted = self.step_review(merged)
        ver = self.step_version(g, prov, dom, apps, accepted)
        fits = self.step_refit(ver)
        ops = self.step_operations(fits) if not self.s.experiment else {
            "groups": [], "counts": {"groups": 0, "gaps": 0}, "note": "experiments stop after step 8 (Stage 1b): "
            "the operation queue runs on an adopted version"}
        if self.s.experiment:
            self.save(9, "operations", ops)
        return self.step_report(ver, fits, ops)

    def step_domain(self, g: WorldGraph, prov: dict[str, Any]) -> dict[str, Any]:
        d = self.s.domain
        if not d.startswith("new:"):
            hit = next((x for x in g.domains if x.id == d), None)
            if hit is None:
                raise UpdateError(f"no domain {d}; existing: {', '.join(x.id for x in g.domains)}")
            rec = {"id": hit.id, "name": hit.name, "description": hit.description, "new": False,
                   "proposed_by": "existing world", "scope": prov["domains"].get(hit.id, {}).get("scope")}
            self.save(1, "domain", rec)
            return rec
        name = d.removeprefix("new:").strip().strip('"')
        did = make_id("dom", name)
        if any(x.id == did for x in g.domains):
            raise UpdateError(f"domain {did} already exists: use --domain {did}")
        schema = {"type": "object", "required": ["description", "in_scope", "out_of_scope"],
                  "additionalProperties": False, "properties": {
                      "description": {"type": "string", "maxLength": 600},
                      "in_scope": {"type": "array", "minItems": 2, "maxItems": 8, "items": {"type": "string"}},
                      "out_of_scope": {"type": "array", "minItems": 1, "maxItems": 6, "items": {"type": "string"}}}}
        if not self.model_on:
            rec = {"id": did, "name": name, "description": f"Libraries for {name}.", "new": True,
                   "proposed_by": "person (name only; no model in this input combination)",
                   "verified_by": "code (unique id)", "scope": None}
            self.save(1, "domain", rec)
            return rec
        ans = self.model.ask(stage="u1", purpose=f"domain:{did}", system=DOMAIN_SYSTEM,
                             prompt=f"Domain name: {name}\n\nDefine this domain of software libraries: one paragraph "
                                    "on what such libraries do, then what is in scope and what is out of scope.",
                             schema=schema, check=lambda x: None if len(x.get("description", "")) >= 40 else
                             "description too short", max_tokens=900)
        if not ans.ok:
            raise UpdateError(f"the model gave no valid domain definition: {ans.reasons}")
        rec = {"id": did, "name": name, "description": ans.data["description"], "new": True,
               "proposed_by": self.model_label, "verified_by": "code (schema)",
               "scope": {"in": ans.data["in_scope"], "out": ans.data["out_of_scope"]}}
        self.save(1, "domain", rec)
        return rec

    def step_discovery(self, g: WorldGraph, dom: dict[str, Any]) -> list[D.Candidate]:
        log: list[dict[str, Any]] = []
        in_dom = [a for a in g.applications if dom["id"] in a.domain_ids]
        existing = {a.repo_url.removeprefix("https://github.com/").lower() for a in g.applications
                    if a.repo_url.startswith("https://github.com/")}
        langs = sorted({a.language for a in in_dom}) or ["python", "typescript", "rust", "java", "cpp"]
        caps = [c.model_dump() for c in g.capabilities if c.domain_id == dom["id"]]
        profile = D.domain_profile(dom, caps)
        cands: list[D.Candidate] = []
        people = list(self.s.peers) + list(self.human.get("peers", []))
        if people:
            cands += D.manual(self.http, people, log, entered_by=self.s.entered_by)
        if self.model_on:
            cands += self.model_peers(dom, g, log)
        if self.s.discovery_on:
            today = date.fromisoformat(self.s.started[:10])
            v = self.s.discovery_v
            cands += D.github_search(self.http, dom["name"], langs[:4], today, self.s.min_stars, log, v)
            cands += D.npm_search(self.http, dom["name"], log, v)
            cands += D.crates_search(self.http, dom["name"], log, v)
        cands = D.merge_candidates(cands)
        if self.s.discovery_on and self.s.discovery_v >= 2:
            D.confirm_registry(self.http, cands, self.s.min_stars, log)
        profiles = readme_profiles(self.world, g)
        seeded = False
        if profiles is not None and self.s.discovery_v >= 3 and dom["id"] not in profiles.centroids:
            scope = (dom.get("scope") or {}).get("in") or []
            profiles.seed(dom["id"], D.words(" ".join([dom["name"]] * 3 + [dom.get("description") or ""] + scope)))
            seeded = True
        D.rank(self.http, cands, profile, existing, self.s.top_n, self.s.readme_pool, profiles, dom["id"], seeded)
        rec = {"languages_searched": langs[:4], "profile_terms": len(profile), "queries": log,
               "readme_profiles": {"libraries": sum((profiles.size if profiles else {}).values()),
                                   "domains": len(profiles.centroids) if profiles else 0},
               "frontier": self.frontier_note, "candidates": D.as_rows(cands),
               "kept": [c.full_name for c in cands if c.kept], "counts": {
                   "found": len(cands), "kept": sum(c.kept for c in cands),
                   "dropped": dict(Counter("kept" if c.kept else (D.reason_kind(c.reason) if self.s.discovery_v >= 2
                                                                  else c.reason.split(" ")[0]) for c in cands))}}
        if self.s.discovery_v >= 3:
            rec["domain_profile"] = ("seeded from the domain's definition (no libraries yet): ranked by it, no "
                                     "closeness test") if seeded else "from the domain's libraries"
        self.save(2, "discovery", rec)
        return [c for c in cands if c.kept]

    def model_peers(self, dom: dict[str, Any], g: WorldGraph, log: list[dict[str, Any]]) -> list[D.Candidate]:
        """The local model proposes peer names only; each is confirmed by a GitHub API lookup (else dropped)."""
        have = sorted(a.name for a in g.applications if dom["id"] in a.domain_ids)
        schema = {"type": "object", "required": ["repositories"], "additionalProperties": False, "properties": {
            "repositories": {"type": "array", "maxItems": 10, "items": {"type": "string", "pattern":
                                                                         "^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$"}}}}
        ans = self.model.ask(stage="u2", purpose=f"peers:{dom['id']}", system=PEERS_SYSTEM,
                             prompt=f"Domain: {dom['name']}: {dom['description']}\n\nAlready known: "
                                    f"{', '.join(have) or 'none'}.\n\nName up to 10 other widely used open-source "
                                    "libraries of this domain, as GitHub owner/repo, in several programming "
                                    "languages. Only repositories you are sure exist.",
                             schema=schema, check=lambda d: None, max_tokens=500)
        out = []
        for full in (ans.data["repositories"] if ans.ok else []):
            item = D.lookup(self.http, full)
            if not item or "full_name" not in item:
                log.append({"model_peer": full, "error": "not found by the GitHub API"})
                continue
            c = D._from_repo(item, self.model_label)
            c.confirmed_by, c.proposed_by = "api.github.com repository lookup", self.model_label
            out.append(c)
        log.append({"model_peers": ans.data["repositories"] if ans.ok else [], "confirmed": [c.full_name for c in out]})
        return out

    def step_fetch(self, dom: dict[str, Any], peers: list[D.Candidate]) -> list[dict[str, Any]]:
        index = CacheIndex(self.world / "cache-index.json", P.CACHE)
        prev = (json.loads((self.dir / "steps" / "03-fetch.json").read_text(encoding="utf-8"))
                if self.mode != "live" else None)
        out, sections = [], {}
        for c in peers:
            lang = c.language or "other"
            a = AppCheck(name=c.full_name.split("/")[-1], language=lang, github=c.full_name, paths=[],
                         domain=dom["name"], source="person" if c.proposed_by == "person" else "discovery")
            reused = (P.CACHE / "repos" / slug(a.github.replace("/", "--"))).is_dir() and not self.s.refetch
            if prev is None:
                if self.s.refetch:
                    dest = P.CACHE / "repos" / slug(a.github.replace("/", "--"))
                    if dest.is_dir():  # the git-ignored fetch cache only: a fresh clone replaces it
                        shutil.rmtree(dest)
                check_app(a, P.CACHE, index, [])
            else:
                rec = next(x for x in prev["apps"] if x["github"] == c.full_name)
                for k in ("kept", "reason", "sha", "ref", "licence", "licence_files", "docs", "docs_bytes"):
                    setattr(a, k, rec[k])
                for k, e in prev["index_entries"].get(c.full_name, {}).items():
                    index.entries[k] = e
            app_id = make_id("app", a.language, a.name)
            row = asdict(a) | {"app_id": app_id, "proposed_by": c.proposed_by, "found_by": c.found_by,
                               "documents_reused_from_cache": reused if prev is None else
                               next(x for x in prev["apps"] if x["github"] == c.full_name)["documents_reused_from_cache"],
                               "confirmed_by": c.confirmed_by, "package": c.package,
                               **({"entered_by": c.entered_by} if c.entered_by else {})}
            if a.kept:
                picked, record = SC.pick(index, app_id, self.s.k_sections)
                sections[app_id] = record
                row["sections_read"] = [s.id for s in picked]
            out.append(row)
        entries_by: dict[str, dict[str, Any]] = defaultdict(dict)
        for r in out:
            for k, e in index.entries.items():
                if e["app"] == r["app_id"]:
                    entries_by[r["github"]][k] = e
        index.save()
        dropped = Counter(x["label"] for v in sections.values() for x in v if not x["kept"])
        self.save(3, "fetch", {"apps": out, "index_entries": entries_by, "sections": sections,
                               "counts": {"fetched": sum(r["kept"] for r in out), "failed": sum(not r["kept"] for r in out),
                                          "sections_kept": sum(x["kept"] for v in sections.values() for x in v),
                                          "sections_dropped": dict(sorted(dropped.items()))}})
        return [r for r in out if r["kept"]]

    def step_extraction(self, dom: dict[str, Any], apps: list[dict[str, Any]]) -> dict[str, Any]:
        index = CacheIndex(self.world / "cache-index.json", P.CACHE)
        fam = X.load_lexicon(self.world / "families.json")
        eff = X.load_lexicon(self.world / "effects.json")
        effect_ids = sorted(eff["tags"])
        kept, dropped, invalid = [], [], 0
        doms = [{"id": dom["id"], "name": dom["name"]}]
        for a in (apps if self.model_on else []):
            secs = {s.id: s for k in index.for_app(a["app_id"], "doc") for s in X.split_sections(index.read(k), k)}
            for sid in a.get("sections_read", []):
                s = secs[sid]
                text = index.read(s.key)
                prompt, schema = X.question(a["name"], a["language"], doms, s, effect_ids)
                ans = self.model.ask(stage="u4", purpose=f"extract:{a['app_id']}:{s.id}", system=X.SYSTEM,
                                     prompt=prompt, schema=schema, check=X.shape_check, max_tokens=3000)
                invalid += (ans.tries - 1) if ans.ok else ans.tries
                if not ans.ok:
                    dropped.append({"app": a["app_id"], "section": s.id, "dropped": "INVALID_ANSWER",
                                    "detail": "; ".join(ans.reasons)[:300]})
                    continue
                for c in ans.data["capabilities"]:
                    e = X.check_capability(c, a["app_id"], s, text)
                    e.family = X.family_of(X.cap_text(e), fam)
                    e.tags = X.effect_tags(X.cap_text(e) + " " + " ".join(x["input"] + " " + x["outcome"]
                                                                          for x in e.examples), e.effects, eff)
                    (dropped if e.dropped else kept).append(asdict(e))
        # one library stating one behaviour in two sections is one item: its quotes are joined
        by_id: dict[str, dict[str, Any]] = {}
        for e in kept:
            if e["id"] in by_id:
                b = by_id[e["id"]]
                have = {(q["cache_entry"], q["offset"]) for q in b["quotes"]}
                b["quotes"] += [q for q in e["quotes"] if (q["cache_entry"], q["offset"]) not in have]
                b.setdefault("also_sections", []).append(e["section"])
            else:
                by_id[e["id"]] = e
        kept = list(by_id.values())
        # the second check: a separate question, per application, on whether each quote states its behaviour
        support: dict[str, bool] = {}
        for app in sorted({e["app"] for e in kept}) if self.model_on else []:
            items = [e for e in kept if e["app"] == app]
            ids = [e["id"] for e in items]
            lines = "\n\n".join(f"{e['id']}: {e['name']}: given {e['given']}; when {e['when']}; then {e['then']}\n"
                                f"  quote: \"{e['quotes'][0]['excerpt'][:400]}\"" for e in items)
            schema = {"type": "object", "required": ["supported"], "additionalProperties": False,
                      "properties": {"supported": {"type": "array", "items": {"type": "string", "enum": ids}}}}
            ans = self.model.ask(stage="u4", purpose=f"support:{app}", system=SUPPORT_SYSTEM,
                                 prompt="Each item is a behaviour with a quote from the library's documentation.\n\n"
                                        + lines + "\n\nList the ids whose quote itself states the behaviour.",
                                 schema=schema, check=ids_check("supported", set(ids)), max_tokens=800)
            ok = set(ans.data["supported"]) if ans.ok else set()
            for i in ids:
                support[i] = i in ok
        for e in kept:
            e["second_check"] = {"by": "local model (separate question)", "supported": support.get(e["id"], False)}
            e["proposed_by"] = self.model_label
        h_kept, h_dropped = self.human_capabilities(dom, apps, index)
        kept += h_kept
        dropped += h_dropped
        rec = {"kept": sorted(kept, key=lambda e: e["id"]), "dropped": dropped, "invalid_answers": invalid,
               "frontier": self.frontier_note, "local_model": "on" if self.s.model_on else "off (not in the inputs)",
               "counts": {"kept": len(kept), "dropped": len(dropped),
                          "dropped_by": dict(sorted(Counter(d["dropped"] for d in dropped).items())),
                          "second_check_supported": sum(support.values())}}
        self.save(4, "extraction", rec)
        return rec

    def human_capabilities(self, dom: dict[str, Any], apps: list[dict[str, Any]],
                           index: CacheIndex) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Human-entered capabilities: verified by code exactly like model output (the quote must be found verbatim
        in the cached source document; the rule complete; 2+ literal examples)."""
        kept, dropped = [], []
        by_repo = {a["github"].lower(): a for a in apps}
        g = self.graph()
        for a in g.applications:
            by_repo.setdefault(a.repo_url.removeprefix("https://github.com/").lower(),
                               {"app_id": a.id, "github": a.repo_url.removeprefix("https://github.com/")})
        for i, h in enumerate(self.human.get("capabilities", [])):
            app = by_repo.get(str(h.get("library", "")).lower())
            if app is None:
                dropped.append({"id": f"human:{i}", "dropped": "UNKNOWN_LIBRARY", "detail": h.get("library")})
                continue
            try:
                r = self.http.get(h["source_url"])
            except Exception as exc:  # noqa: BLE001 (refused host, not cached in replay, ...)
                dropped.append({"id": f"human:{i}", "dropped": "SOURCE_NOT_FETCHED", "detail": str(exc)[:200]})
                continue
            if r["status"] != 200:
                dropped.append({"id": f"human:{i}", "dropped": "SOURCE_NOT_FETCHED", "detail": f"HTTP {r['status']}"})
                continue
            local = P.CACHE / "human" / (r["sha256"] + ".txt")
            local.parent.mkdir(parents=True, exist_ok=True)
            if not local.is_file():
                local.write_bytes(r["text"].encode("utf-8"))
            key = f"{app['app_id']}@human/{r['sha256'][:12]}"
            index.entries[key] = {"url": h["source_url"], "retrieved": r["retrieved"],
                                  "sha256": X.sha256_text(r["text"]) if hasattr(X, "sha256_text") else
                                  __import__("hashlib").sha256(r["text"].encode("utf-8")).hexdigest(),
                                  "bytes": len(r["text"].encode("utf-8")), "app": app["app_id"],
                                  "path": h["source_url"], "kind": "human-source",
                                  "local": local.relative_to(P.CACHE).as_posix()}
            index.save()
            text = r["text"]
            sec = X.Section(key, 0, len(text), "(person)", text)
            c = {"name": h["name"], "description": h.get("description", ""), "given": h.get("given", ""),
                 "when": h.get("when", ""), "then": h.get("then", ""), "examples": h.get("examples", []),
                 "effects": [], "domain": dom["id"], "quotes": [h["quote"]]}
            e = X.check_capability(c, app["app_id"], sec, text)
            d = asdict(e)
            d["id"] = d["id"].replace("pcap:", "pcap:human:", 1)
            d["family"] = X.family_of(X.cap_text(e), X.load_lexicon(self.world / "families.json"))
            d["tags"] = []
            if e.dropped:
                dropped.append({**d, "proposed_by": "person"})
                continue
            d["second_check"] = {"by": "person (entered with its source)", "supported": True}
            d["proposed_by"] = "person"  # the human-input marker review and merge rely on; provenance uses entered_by
            if self.s.entered_by:
                d["entered_by"] = self.s.entered_by
            kept.append(d)
        return kept, dropped

    def step_merge(self, g: WorldGraph, dom: dict[str, Any], ext: dict[str, Any]) -> dict[str, Any]:
        ev = {e.id: e for e in g.evidence}
        quotes: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for e in g.edges:
            if getattr(e, "kind", "") == "has":
                for x in e.evidence_ids:
                    if isinstance(ev.get(x), DocsEvidence):
                        quotes[e.capability].append({"excerpt": ev[x].excerpt})
        old = [{"id": c.id, "name": c.name, "description": c.description, "given": c.rule.given,
                "when": c.rule.when, "then": c.rule.then, "domain": c.domain_id, "quotes": quotes[c.id],
                "existing": True, "app": "existing:" + c.id} for c in g.capabilities if c.domain_id == dom["id"]]
        new = [e for e in ext["kept"] if e["domain"] == dom["id"]]
        off_domain = [e["id"] for e in ext["kept"] if e["domain"] != dom["id"]]
        items = sorted(old + new, key=lambda e: e["id"])
        comps = [c for c in S3.components(items, 0.15) if any(not x.get("existing") for x in c)]
        log, groups = [], []
        in_group: set[str] = set()
        for comp in comps:
            proposed, _bad = _ask_groups(self.model, comp)
            byid = {e["id"]: e for e in comp}
            for grp in proposed:
                mem = [byid[i] for i in grp]
                if not any(not m.get("existing") for m in mem):
                    continue  # existing capabilities are not re-merged with each other
                olds = [m for m in mem if m.get("existing")]
                rep = olds[0] if len(olds) == 1 else sorted(mem, key=lambda e: (-len(e["quotes"]), len(e["name"]),
                                                                                  e["id"]))[0]
                ok = [m for m in mem if not m.get("existing") and S3.rule_kind(m) == S3.rule_kind(rep)]
                rej = [m["id"] for m in mem if not m.get("existing") and S3.rule_kind(m) != S3.rule_kind(rep)]
                entry = {"proposed": grp, "into": rep["id"] if len(olds) == 1 else None,
                         "members": [m["id"] for m in ok], "rejected": rej,
                         "proposed_by": "code (term overlap) + local model (grouping)",
                         "verified_by": "code (rule kind)", "existing": [m["id"] for m in olds]}
                if len(olds) > 1:
                    entry["queue"] = "the model grouped two existing capabilities: a person decides"
                log.append(entry)
                if ok and len(olds) <= 1 and (olds or len(ok) > 1):
                    groups.append(entry)
                    in_group |= {m["id"] for m in ok}
        singles = [e["id"] for e in new if e["id"] not in in_group]
        rec = {"components": len(comps), "log": log, "groups": groups, "singles": sorted(singles),
               "off_domain": sorted(off_domain), "frontier": self.frontier_note,
               "counts": {"merges_into_existing": sum(1 for x in groups if x["into"]),
                          "new_groups": sum(1 for x in groups if not x["into"]), "singles": len(singles),
                          "queued": sum(1 for x in log if x.get("queue"))}}
        self.save(5, "merge", rec)
        return rec

    def step_review(self, merged: dict[str, Any]) -> dict[str, Any]:
        ext = {e["id"]: e for e in self.step["extraction"]["kept"]}
        approve = set(self.human.get("approve", []))
        reject = set(self.human.get("reject", []))
        accepted_merges, accepted_new, queue = [], [], []
        decided = []
        for x in merged["log"]:
            if x.get("queue"):
                queue.append({"kind": "merge", "item": x, "why": x["queue"]})
        for grp in merged["groups"]:
            sup = [ext[m]["second_check"]["supported"] for m in grp["members"]]
            if set(grp["members"]) <= reject:
                decided.append({"item": grp, "decision": f"rejected by {self.reviewer_text}"})
            elif set(grp["members"]) <= approve:
                (accepted_merges if grp["into"] else accepted_new).append(grp | {"decided_by": self.reviewer})
                decided.append({"item": grp, "decision": f"approved by {self.reviewer_text}"})
            elif self.s.review == "queue":
                queue.append({"kind": "merge" if grp["into"] else "capability", "item": grp, "why": "--review queue"})
            elif all(sup):
                (accepted_merges if grp["into"] else accepted_new).append(grp)
            else:
                queue.append({"kind": "merge" if grp["into"] else "capability", "item": grp,
                              "why": "code verified the quotes; the second check did not support every member"})
        for sid in merged["singles"]:
            e = ext[sid]
            item = {"into": None, "members": [sid]}
            if sid in reject:
                decided.append({"item": item, "decision": f"rejected by {self.reviewer_text}"})
            elif sid in approve or e.get("proposed_by") == "person":
                accepted_new.append(item | {"decided_by": self.reviewer})
                decided.append({"item": item, "decision": f"approved by {self.reviewer_text}"})
            elif self.s.review == "queue":
                queue.append({"kind": "capability", "item": item, "why": "--review queue"})
            elif e["second_check"]["supported"]:
                accepted_new.append(item)
            else:
                queue.append({"kind": "capability", "item": item,
                              "why": "code verified the quote; the second check did not support it"})
        for q in queue:
            q["id"] = "q:" + short_hash(self.s.run_id, json.dumps(q["item"], sort_keys=True), n=10)
            q["status"] = "pending"
            q["run"] = self.s.run_id
        rec = {"mode": self.s.review, "accepted_merges": accepted_merges, "accepted_new": accepted_new,
               "decided_by_person": decided,
               "queue": sorted(queue, key=lambda q: q["id"]),
               "counts": {"merges": len(accepted_merges), "new": len(accepted_new), "queued": len(queue)}}
        self.save(6, "review", rec)
        return rec

    def step_version(self, g: WorldGraph, prov: dict[str, Any], dom: dict[str, Any], apps: list[dict[str, Any]],
                     acc: dict[str, Any]) -> dict[str, Any]:
        ext = {e["id"]: e for e in self.step["extraction"]["kept"]}
        before = _peer_counts(g)
        before_ids = {"domains": {d.id for d in g.domains}, "apps": {a.id for a in g.applications},
                      "langs": {a.language for a in g.applications}, "caps": {c.id for c in g.capabilities}}
        run = {"run": self.s.run_id, "decision_log": f"runs/world/{self.s.run_id}/decisions/"}
        if dom["new"] and not any(d.id == dom["id"] for d in g.domains):
            g.domains.append(Domain(id=dom["id"], name=dom["name"], description=dom["description"]))
            prov["domains"][dom["id"]] = {"proposed_by": dom["proposed_by"], "verified_by": dom["verified_by"],
                                          "scope": dom["scope"], **run}
        caps = {c.id: c for c in g.capabilities}
        evs = {e.id: e for e in g.evidence}
        has = {(e.application, e.capability): e for e in g.edges if getattr(e, "kind", "") == "has"}
        used_apps: set[str] = set()

        def add_has(app: str, cid: str, e: dict[str, Any]) -> None:
            ids = []
            for q in e["quotes"]:
                eid = X.evidence_id(q["cache_entry"], q["offset"], q["excerpt"])
                evs[eid] = DocsEvidence(id=eid, cache_entry=q["cache_entry"], excerpt=q["excerpt"], offset=q["offset"])
                ids.append(eid)
            h = has.get((app, cid))
            if h is None:
                has[(app, cid)] = Has(application=app, capability=cid, status="full", evidence_ids=sorted(ids))
            else:
                h.evidence_ids = sorted(set(h.evidence_ids) | set(ids))
            used_apps.add(app)

        merges = []
        for grp in acc["accepted_merges"]:
            cid = grp["into"]
            for m in grp["members"]:
                add_has(ext[m]["app"], cid, ext[m])
                caps[cid].sources = sorted(set(caps[cid].sources) | {m})
            merges.append({"into": cid, "members": grp["members"]})
            prov["merges"].append({"into": cid, "members": grp["members"], "proposed_by": grp.get("proposed_by"),
                                   "verified_by": "code (rule kind) + local model (second check)", **run})
        added = []
        for grp in acc["accepted_new"]:
            mem = [ext[m] for m in grp["members"]]
            rep = sorted(mem, key=lambda e: (-len(e["quotes"]), len(e["name"]), e["id"]))[0]
            cid = make_id("cap", rep["domain"].removeprefix("dom:"), rep["name"])
            name = rep["name"]
            if cid in caps:
                name = f"{rep['name']} {short_hash(rep['id'], n=4)}"
                cid = make_id("cap", rep["domain"].removeprefix("dom:"), name)
            exs: list[Example] = []
            for e in mem:
                for x in e["examples"]:
                    if len(exs) < 4 and all((x["input"], x["outcome"]) != (y.input, y.outcome) for y in exs):
                        exs.append(Example(input=x["input"], outcome=x["outcome"]))
            tags = sorted({t for e in mem for t in e["tags"]})
            if len(tags) > 1 and "pure" in tags:
                tags.remove("pure")
            caps[cid] = Capability(id=cid, domain_id=rep["domain"], name=name, description=rep["description"],
                                   family=rep["family"], rule=Rule(given=rep["given"], when=rep["when"],
                                                                    then=rep["then"]),
                                   examples=exs, effect_tags=tags, sources=sorted(e["id"] for e in mem))
            for e in mem:
                add_has(e["app"], cid, e)
            added.append(cid)
            first = rep["quotes"][0]
            entry = self_index(self.world).get(first["cache_entry"], {})
            who = rep.get("entered_by")  # human input: who actually typed it (C2); absent in older runs
            prov["capabilities"][cid] = {"proposed_by": who or rep.get("proposed_by", self.model_label),
                                         "verified_by": f"code (verbatim quote); entered by {who}" if who else
                                         "code (verbatim quote) + " + rep["second_check"]["by"],
                                         "source_url": entry.get("url"),
                                         "document_sha256": entry.get("sha256"), "quote": first["excerpt"][:300],
                                         "section": rep["section"], "members": [e["id"] for e in mem], **run}
            if self.s.reviewer and grp.get("decided_by") and not rep.get("proposed_by") == "person":
                prov["capabilities"][cid]["decided_by"] = f"{grp['decided_by']}: approved in review"
                prov["capabilities"][cid]["verified_by"] = "code (verbatim quote); approved in review"
        app_rows = {a["app_id"]: a for a in apps}
        for aid in sorted(set(used_apps) | set(app_rows)):
            if any(a.id == aid for a in g.applications):
                a = next(a for a in g.applications if a.id == aid)
                a.domain_ids = sorted(set(a.domain_ids) | {dom["id"]})
                continue
            r = app_rows.get(aid)
            if r is None:
                continue
            url = f"https://github.com/{r['github']}"
            from repoforge.world.fetch import raw_url
            g.applications.append(Application(id=aid, name=slug(r["name"]), domain_ids=[dom["id"]],
                                              language=r["language"], repo_url=url,
                                              docs_urls=[raw_url(url, r["sha"], p) for p in r["docs"][:5]],
                                              licence=r["licence"], version=f"{r['ref']}@{r['sha']}",
                                              package=r.get("package")))
            who = r.get("entered_by") if r["proposed_by"] == "person" else None  # C3: who named it
            prov["applications"][aid] = {"proposed_by": who or r["proposed_by"],
                                         "found_by": [who if (who and f == "person") else f for f in r["found_by"]],
                                         "verified_by": f"code ({r['confirmed_by']}; git ls-remote; licence file)",
                                         "source_url": url, "licence": r["licence"], **run}
        g.capabilities = sorted(caps.values(), key=lambda c: c.id)
        g.evidence = sorted(evs.values(), key=lambda e: e.id)
        others = [e for e in g.edges if getattr(e, "kind", "") != "has"]
        g.edges = sorted(has.values(), key=lambda e: (e.application, e.capability)) + others
        g.applications = sorted(g.applications, key=lambda a: a.id)
        g.domains = sorted(g.domains, key=lambda d: d.id)
        from repoforge.world.schema import validate

        errs = validate(g)
        if errs:
            raise UpdateError(f"the new graph does not validate: {errs[:5]}")
        g.dump(self.world / "graph")
        _w(self.world / "graph" / "provenance.json", prov)
        after = _peer_counts(g)
        diff = {"domains_added": sorted({d.id for d in g.domains} - before_ids["domains"]),
                "applications_added": sorted({a.id for a in g.applications} - before_ids["apps"]),
                "languages_added": sorted({a.language for a in g.applications} - before_ids["langs"]),
                "capabilities_added": sorted(added), "capabilities_merged": merges, "capabilities_removed": [],
                "capabilities_with_2plus_peers": {"before": sum(1 for v in before.values() if v >= 2),
                                                  "after": sum(1 for v in after.values() if v >= 2)},
                "domain_capabilities_with_2plus_peers": {
                    "before": sum(1 for k, v in before.items() if v >= 2 and caps[k].domain_id == dom["id"]),
                    "after": sum(1 for k, v in after.items() if v >= 2 and caps[k].domain_id == dom["id"])}}
        rec = {"base": self.base, "diff": diff, "version": None, "active_after": None}
        self.save(7, "version", rec)
        return rec

    def step_refit(self, ver: dict[str, Any]) -> dict[str, Any]:
        g = self.graph()
        base_graph = WorldGraph.load(_base_dir(self.store, self.base, "graph", self.dir / "base"))
        pol = RF.policy(self.world)
        out: dict[str, Any] = {}
        queue_add = []
        for name in self.s.targets:
            if name in RF.NOT_FITTABLE:
                out[name] = {"fitted": False, "reason": RF.NOT_FITTABLE[name]}
                continue
            t = RF.TARGETS[name]
            why = RF.available(t)
            old_fit = RF.load_json(self.world / "fits" / f"{name}.json")
            first = old_fit is None and name in RF.FIRST_FIT_DOMAINS
            if first:
                old_fit = RF.first_fit(t, g)
            if why or old_fit is None:
                out[name] = {"fitted": False, "reason": why or "no previous fit in the base version"}
                continue
            new_fit, study_now = RF.refit(t, old_fit, g, self.model if self.model_on else None,
                                          decided=(self.human.get("absences") or {}).get(name),
                                          carry=self.s.refit_v >= 2, reviewer=self.reviewer)
            study = RF.load_json(self.world / "studies" / f"{name}.json")
            if study is None:
                study = study_now
                _w(self.world / "studies" / f"{name}.json", study)
            old_g = RF.gap_rows(base_graph, old_fit, study, pol) if not first else []
            new_g = RF.gap_rows(g, new_fit, study, pol)
            maps = RF.load_json(self.world / "mappings" / f"{name}.json")
            gd = RF.gap_diff(old_g, new_g, maps)
            _w(self.world / "fits" / f"{name}.json", new_fit)
            for r in new_fit["map"]:
                if r["status"] == "review":
                    queue_add.append({"kind": "absence", "target": name, "capability": r["capability"],
                                      "model": r["model_status"], "model_symbols": r["model_symbols"],
                                      "mechanical": r["v1_status"], "checks": r["checks"],
                                      "why": "the model and the mechanical checks disagree (v2.0: a person decides)"})
            out[name] = {"fitted": True, "first_fit": first, "counts": new_fit["counts"],
                         "before": old_fit.get("counts", "no previous fit"),
                         "reused": new_fit["reused_verdicts"], "asked": new_fit["asked_verdicts"],
                         "selfcheck": new_fit["selfcheck"], "gaps": gd}
        for q in queue_add:
            q["id"] = "q:" + short_hash(self.s.run_id, q["target"], q["capability"], n=10)
            q["status"], q["run"] = "pending", self.s.run_id
        self.save(8, "refit", {"targets": out, "absence_queue": sorted(queue_add, key=lambda q: q["id"])})
        return self.step["refit"]

    def step_operations(self, fits: dict[str, Any]) -> dict[str, Any]:
        groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for name, r in fits["targets"].items():
            if not r.get("fitted"):
                continue
            for gp in r["gaps"]["new"] + r["gaps"]["kept"]:
                cat = gp["catalogue"]
                if cat.startswith("fits the catalogue"):
                    continue
                purpose = cat.split("operation ", 1)[1] if cat.startswith("blocked") else f"unmapped:{gp['family']}"
                groups[purpose].append({"target": name, "capability": gp["capability"], "name": gp["name"]})
        ranked = sorted(({"purpose": k, "gaps": len(v), "items": v, "stage_1c": "pending (drafting runs in "
                          "`repoforge ops draft`)"} for k, v in groups.items()), key=lambda x: (-x["gaps"], x["purpose"]))
        rec = {"groups": ranked, "counts": {"groups": len(ranked), "gaps": sum(x["gaps"] for x in ranked)}}
        self.save(9, "operations", rec)
        return rec

    def step_report(self, ver: dict[str, Any], fits: dict[str, Any], ops: dict[str, Any]) -> dict[str, Any]:
        # the queue (review items and absence disagreements), the update's record, the report: inside the version
        upd = self.world / "updates" / self.s.run_id
        queue = self.step["review"]["queue"] + fits["absence_queue"]
        _w(upd / "queue.json", queue)
        # the settings as recorded at the start (run.json): a field added to Settings later cannot change a replay
        _w(upd / "settings.json", json.loads((self.dir / "run.json").read_text(encoding="utf-8")))
        for n, name in enumerate(STEPS[:9], 1):
            shutil.copyfile(self.out / "steps" / f"{n:02d}-{name}.json", upd / f"{n:02d}-{name}.json")
        dec = self.dir / "decisions"
        if dec.is_dir():
            for f in sorted(dec.glob("*.jsonl")):
                t = upd / "decisions" / f.name
                t.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, t)
        tokens = _tokens(self.dir / "model-calls.jsonl")
        text = report_md(self.s, self.step, queue, tokens, self.frontier_note)
        (upd / "REPORT.md").write_text(text, encoding="utf-8", newline="\n")
        self.save(10, "report", {"queue": len(queue), "tokens": tokens})
        (self.out / "REPORT.md").write_text(text, encoding="utf-8", newline="\n")
        if self.mode != "live":
            return self.compare_replay()
        if self.s.experiment:  # Stage 1b: a sandbox only; `world adopt --experiment <id>` makes it a version
            res = {"experiment": True, "version": None, "active": self.store.active(), "base": self.base,
                   "adopt": f"repoforge world adopt --experiment {self.s.run_id}",
                   "counts": {k: self.step[k].get("counts") for k in self.step
                              if isinstance(self.step[k], dict) and self.step[k].get("counts")}}
            _w(self.dir / "result.json", res)
            return res
        # step 7, second half: the version (live only)
        try:
            n = self.store.snapshot_from(self.world, by="update" if not self.s.experiment else "experiment",
                                         reason=f"world update {self.s.run_id}" + (" (experiment)" if self.s.experiment
                                                                                   else ""),
                                         source={"run": self.s.run_id, "domain": self.step["domain"]["id"],
                                                 "base": self.base, "experiment": self.s.experiment,
                                                 "inputs": self.s.inputs},
                                         activate=not self.s.experiment, session=self.s.session,
                                         supersedes=self.s.supersedes)
        except VersionError as exc:
            n = None
            ver["no_version"] = str(exc)
        ver["version"], ver["active_after"] = n, self.store.active()
        _w(self.dir / "result.json", {"version": n, "no_version": ver.get("no_version"),
                                      "active": self.store.active(), "experiment": self.s.experiment,
                                      "base": self.base, "counts": {k: self.step[k].get("counts") for k in self.step
                                                                    if isinstance(self.step[k], dict)
                                                                    and self.step[k].get("counts")}})
        return json.loads((self.dir / "result.json").read_text(encoding="utf-8"))

    def compare_replay(self) -> dict[str, Any]:
        diffs = []
        live, rep = self.dir, self.out
        res_live = json.loads((live / "result.json").read_text(encoding="utf-8")) if (live / "result.json").is_file() \
            else {}
        if self.s.experiment and res_live.get("adopted"):
            # an adopted experiment: `world adopt` later ran step 9 on its fits and rewrote step 9 in place; the
            # replay repeats that step on the replayed fits, so the comparison covers it instead of flagging it
            fits = json.loads((rep / "steps" / "08-refit.json").read_text(encoding="utf-8"))
            self.step_operations(fits)
            _w(rep / "world" / "updates" / self.s.run_id / "09-operations.json",
               json.loads((rep / "steps" / "09-operations.json").read_text(encoding="utf-8")))
        for sub in ("steps", "world"):
            for p in sorted((live / sub).rglob("*")):
                if p.is_file():
                    q = rep / p.relative_to(live)
                    if not q.is_file() or not filecmp.cmp(p, q, shallow=False):
                        diffs.append(p.relative_to(live).as_posix())
            for q in sorted((rep / sub).rglob("*")):
                if q.is_file() and not (live / q.relative_to(rep)).is_file():
                    diffs.append(q.relative_to(rep).as_posix() + " (only in replay)")
        if not filecmp.cmp(live / "REPORT.md", rep / "REPORT.md", shallow=False):
            diffs.append("REPORT.md")
        res = {"run": self.s.run_id, "identical": not diffs, "differences": diffs[:50],
               "files_compared": sum(1 for p in (live / "world").rglob("*") if p.is_file()) +
               sum(1 for p in (live / "steps").rglob("*") if p.is_file()) + 1}
        _w(self.out / "replay-result.json", res)
        return res


DOMAIN_SYSTEM = ("You define a domain of software libraries for a catalogue. Answer with one JSON object that matches "
                 "the schema, nothing else. Be concrete: name the kinds of behaviour such libraries provide.")
PEERS_SYSTEM = ("You name open-source software libraries. Answer with one JSON object that matches the schema, nothing "
                "else. Name only repositories that exist on GitHub, as owner/repo.")
SUPPORT_SYSTEM = ("You check claims against quotes. A claim is supported only if its quote, read alone, states the "
                  "behaviour. Answer with one JSON object that matches the schema, nothing else. Use only listed ids.")


def _ask_groups(m: Any, comp: list[dict[str, Any]]) -> tuple[list[list[str]], int]:
    """``stage3.ask_groups``, logged under this pipeline's stage name."""
    class _Stage:
        def __init__(self, inner: Any) -> None:
            self.inner = inner

        def ask(self, **kw: Any) -> Any:
            kw["stage"] = "u5"
            return self.inner.ask(**kw)

    return S3.ask_groups(_Stage(m), comp)


def readme_profiles(world: Path, g: WorldGraph) -> D.Profiles | None:
    """The cached READMEs of the world's libraries (each checked against its recorded SHA-256)."""
    index = CacheIndex(world / "cache-index.json", P.CACHE)
    docs: dict[str, list[str]] = {}
    for k, e in sorted(index.entries.items()):
        if e["path"].lower().startswith("readme") and e["kind"] == "doc":
            try:
                docs.setdefault(e["app"], []).extend(D.words(index.read(k)[:40000]))
            except (OSError, ValueError, KeyError):
                continue
    doms = {a.id: a.domain_ids for a in g.applications}
    docs = {a: w for a, w in docs.items() if a in doms}
    return D.Profiles(docs, doms) if len(docs) >= 10 else None


def _peer_counts(g: WorldGraph) -> dict[str, int]:
    c: Counter[str] = Counter()
    for e in g.edges:
        if getattr(e, "kind", "") == "has":
            c[e.capability] += 1
    return dict(c)


def self_index(world: Path) -> dict[str, Any]:
    p = world / "cache-index.json"
    return json.loads(p.read_text(encoding="utf-8")).get("entries", {}) if p.is_file() else {}


def _base_dir(store: Store, n: int, sub: str, dest: Path) -> Path:
    """A version's sub-folder, materialised from the store (read-only use)."""
    out = dest / str(n) / sub
    if not out.exists():
        for rel, sha in store.manifest(n)["files"].items():
            if rel.startswith(sub + "/"):
                t = dest / str(n) / rel
                t.parent.mkdir(parents=True, exist_ok=True)
                t.write_bytes((store.objects / sha).read_bytes())
    return out


def _tokens(calls: Path) -> dict[str, Any]:
    tin = tout = n = 0
    if calls.is_file():
        for ln in calls.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                r = json.loads(ln)
                n += 1
                tin += r.get("tokens_in") or 0
                tout += r.get("tokens_out") or 0
    return {"calls": n, "tokens_in": tin, "tokens_out": tout, "cost_usd": 0.0, "credential": "none (local model)"}


def _env_file() -> Path | None:
    import os

    v = os.environ.get("REPOFORGE_WORLD_ENV_FILE") or os.environ.get("REPOFORGE_ENV_FILE")
    return Path(v) if v else None


def report_md(s: Settings, st: dict[str, Any], queue: list[dict[str, Any]], tokens: dict[str, Any],
              frontier: str) -> str:
    dom, disc, fetch, ext = st["domain"], st["discovery"], st["fetch"], st["extraction"]
    mer, rev, ver, ref, ops = st["merge"], st["review"], st["version"], st["refit"], st["operations"]
    L = [f"# World update `{s.run_id}`", "",
         f"- Domain: `{dom['id']}` ({'new, defined by the local model' if dom['new'] else 'existing'}); base version "
         f"{ver['base']}; sources {', '.join(s.sources)}; review `{s.review}`"
         + ("; experiment (never moves ACTIVE)" if s.experiment else "") + ".",
         f"- Frontier model: {frontier}.",
         f"- Model calls: {tokens['calls']} (tokens in {tokens['tokens_in']}, out {tokens['tokens_out']}); cost "
         f"${tokens['cost_usd']:.2f}; credential: {tokens['credential']}.", "",
         "## Counts per step", "", "| step | result |", "|---|---|",
         f"| 2 discovery | {disc['counts']['found']} candidates, {disc['counts']['kept']} kept "
         f"({', '.join(f'{k} {v}' for k, v in sorted(disc['counts']['dropped'].items()))}) |",
         f"| 3 fetch | {fetch['counts']['fetched']} fetched, {fetch['counts']['failed']} failed; sections kept "
         f"{fetch['counts']['sections_kept']}, dropped "
         f"{', '.join(f'{k} {v}' for k, v in fetch['counts']['sections_dropped'].items()) or 'none'} |",
         f"| 4 extraction | {ext['counts']['kept']} kept, {ext['counts']['dropped']} dropped "
         f"({', '.join(f'{k} {v}' for k, v in ext['counts']['dropped_by'].items()) or 'none'}); second check "
         f"supported {ext['counts']['second_check_supported']} |",
         f"| 5 merge | {mer['counts']['merges_into_existing']} into existing, {mer['counts']['new_groups']} new "
         f"groups, {mer['counts']['singles']} singles, {mer['counts']['queued']} queued |",
         f"| 6 review | {rev['counts']['merges']} merges and {rev['counts']['new']} new capabilities accepted; "
         f"{rev['counts']['queued']} queued |",
         f"| 7 version | {len(ver['diff']['applications_added'])} libraries, "
         f"{len(ver['diff']['capabilities_added'])} capabilities added; "
         f"{len(ver['diff']['capabilities_merged'])} merges; 2+ peers (domain) "
         f"{ver['diff']['domain_capabilities_with_2plus_peers']['before']} -> "
         f"{ver['diff']['domain_capabilities_with_2plus_peers']['after']} |",
         f"| 8 re-fit | " + "; ".join(
             f"{k}: " + (f"gaps {v['gaps']['before']} -> {v['gaps']['after']}, review {v['counts'].get('review', 0)}"
                         if v.get("fitted") else f"not fitted ({v['reason']})") for k, v in ref["targets"].items())
         + " |",
         f"| 9 operations | {ops['counts']['groups']} groups over {ops['counts']['gaps']} uncovered gaps |", "",
         "## Discovery", ""]
    for c in disc["candidates"]:
        if c["kept"] or c["proposed_by"] == "person":
            L.append(f"- kept `{c['full_name']}` ({c['language'] or '?'}, {c['stars']} stars; by "
                     f"{c['proposed_by']}; confirmed by {c['confirmed_by'] or '-'}; score {c['score'].get('total')}): "
                     f"{c['reason']}")
    dropped = Counter(c["reason"].split(" (")[0] for c in disc["candidates"] if not c["kept"])
    L += [f"- dropped: " + ", ".join(f"{k} ({v})" for k, v in sorted(dropped.items())), "", "## Fetch", ""]
    for a in fetch["apps"]:
        L.append(f"- `{a['github']}` {'fetched ' + a['ref'] + ', licence ' + a['licence'] if a['kept'] else 'not kept: ' + a['reason']}"
                 + (f"; sections read {len(a.get('sections_read', []))}" if a["kept"] else ""))
    L += ["", "## Extraction: dropped items", ""]
    for d in ext["dropped"][:40]:
        L.append(f"- `{d.get('id', d.get('section'))}`: {d['dropped']} {str(d.get('detail', ''))[:100]}")
    L += ["", "## World diff", "", "```json", json.dumps(ver["diff"], indent=1, sort_keys=True), "```", "",
          "## Gap diffs", ""]
    for k, v in ref["targets"].items():
        if not v.get("fitted"):
            L.append(f"- **{k}**: not fitted: {v['reason']}")
            continue
        L.append(f"- **{k}**: fit {v['before']} -> {v['counts']}; verdicts reused {v['reused']}, asked {v['asked']}; "
                 f"v1 rule reproduces the previous fit: {v['selfcheck']['v1_rule_reproduces_previous_fit']}")
        for g in v["gaps"]["new"]:
            L.append(f"  - new gap `{g['capability']}`: {g['catalogue']}")
        for g in v["gaps"]["closed"]:
            L.append(f"  - closed gap `{g['capability']}`")
    L += ["", "## Operation queue (Stage 1c input)", ""]
    for o in ops["groups"]:
        L.append(f"- `{o['purpose']}`: {o['gaps']} gaps; {o['stage_1c']}")
    L += ["", f"## Review queue: {len(queue)} items", ""]
    for k, v in sorted(Counter(q["kind"] for q in queue).items()):
        L.append(f"- {k}: {v}")
    return "\n".join(L) + "\n"
