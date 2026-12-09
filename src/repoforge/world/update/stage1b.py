"""v2.0 Stage 1b: adopt an experiment, the demo base and reset, and compare runs.

* ``adopt``: a finished experiment's sandbox becomes the next world version (parent: the experiment's base) and
  ``ACTIVE`` moves to it; only then does step 9 (the operation queue) run, on the adopted world.
* ``demo-base``: records, per domain, the version a demo starts from (``world/DEMO_BASE``, untracked by versions).
* ``reset-demo``: marks the domain's unadopted experiments as discarded (a ``DISCARDED`` file in the run folder: the
  run's records stay readable; nothing is deleted) and points ``ACTIVE`` back to the recorded base, then checks every
  working file's hash against the base's manifest.
* ``compare``: the Stage 1b table and JSON over finished runs.
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import UTC, datetime
from itertools import combinations
from pathlib import Path
from typing import Any

from repoforge.world import paths as P
from repoforge.world.schema import WorldGraph, canonical_json
from repoforge.world.update.pipeline import RUNS, Settings, UpdateError, UpdateRun, _tokens, _w
from repoforge.world.versions import Store, VersionError


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _run(run_id: str, runs: Path = RUNS) -> tuple[Path, Settings, dict[str, Any]]:
    d = runs / run_id
    if not (d / "run.json").is_file() or not (d / "result.json").is_file():
        raise UpdateError(f"no finished run {run_id}")
    s = Settings(**json.loads((d / "run.json").read_text(encoding="utf-8")))
    return d, s, json.loads((d / "result.json").read_text(encoding="utf-8"))


def adopt(run_id: str, *, reason: str = "", session: str = "cli", store: Store | None = None,
          runs: Path = RUNS) -> dict[str, Any]:
    d, s, res = _run(run_id, runs)
    if not s.experiment:
        raise UpdateError(f"{run_id} is an update, not an experiment (it already wrote version {res.get('version')})")
    if res.get("adopted"):
        raise UpdateError(f"{run_id} was adopted already as version {res['adopted']}")
    if (d / "DISCARDED").exists():
        raise UpdateError(f"{run_id} was discarded by reset-demo")
    st = store or Store(P.WORLD)
    # step 9 on the adopted world: the operation queue
    ur = UpdateRun.__new__(UpdateRun)
    ur.s, ur.mode, ur.dir, ur.out, ur.step, ur.timing = s, "live", d, d, {}, {}
    import time

    ur._t = time.monotonic()
    fits = json.loads((d / "steps" / "08-refit.json").read_text(encoding="utf-8"))
    ops = UpdateRun.step_operations(ur, fits)
    upd = d / "world" / "updates" / run_id
    _w(upd / "09-operations.json", ops)
    try:
        n = st.snapshot_from(d / "world", by="adopt", reason=reason or f"adopt experiment {run_id}",
                             source={"run": run_id, "domain": s.domain, "base": s.base, "experiment": True,
                                     "inputs": s.inputs}, activate=True, session=session)
    except VersionError as exc:
        raise UpdateError(str(exc)) from None
    res["adopted"] = n
    _w(d / "result.json", res)
    return {"run": run_id, "version": n, "active": st.active(), "operation_groups": ops["counts"]}


def _demo_path(st: Store) -> Path:
    return st.root / "DEMO_BASE"


def demo_bases(st: Store) -> dict[str, int]:
    p = _demo_path(st)
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def set_demo_base(domain: str, version: int | None, *, st: Store, reason: str = "", session: str = "cli") -> int:
    n = version if version is not None else st.active()
    if n is None:
        raise UpdateError("no world version")
    st.manifest(n)
    b = demo_bases(st)
    before = b.get(domain)
    b[domain] = n
    _demo_path(st).write_text(canonical_json(b), encoding="utf-8", newline="\n")
    st.audit("demo-base", domain, reason or f"demo base for {domain}", session=session, before=before, after=n)
    return n


def reset_demo(domain: str, *, st: Store, runs: Path = RUNS, reason: str = "", session: str = "cli") -> dict[str, Any]:
    b = demo_bases(st)
    if domain not in b:
        raise UpdateError(f"no demo base recorded for {domain}: run `repoforge world demo-base --domain {domain}`")
    base = b[domain]
    discarded = []
    for d in sorted(runs.glob("*/run.json")):
        s = json.loads(d.read_text(encoding="utf-8"))
        res_p = d.parent / "result.json"
        res = json.loads(res_p.read_text(encoding="utf-8")) if res_p.is_file() else {}
        if s.get("experiment") and s.get("domain") == domain and not res.get("adopted") \
                and not (d.parent / "DISCARDED").exists():
            (d.parent / "DISCARDED").write_text(f"{_now()} reset-demo {domain}\n", encoding="utf-8", newline="\n")
            discarded.append(s["run_id"])
    before = st.active()
    if before != base:
        st.check_clean()
        st.materialise(base)
        st._set_active(base)
    ok = st.tracked() == st.manifest(base)["files"]
    st.audit("reset-demo", domain, reason or "reset to the demo base", session=session, before=before, after=base,
             discarded=discarded)
    return {"domain": domain, "base": base, "was": before, "discarded": discarded, "hash_check": ok}


# --- compare ---------------------------------------------------------------------------------------------------

def _summary(run_id: str, runs: Path) -> dict[str, Any]:
    d, s, res = _run(run_id, runs)
    step = {p.stem.split("-", 1)[1]: json.loads(p.read_text(encoding="utf-8")) for p in sorted((d / "steps").glob("*.json"))}
    dom = step["domain"]["id"]
    g = WorldGraph.load(d / "world" / "graph")
    in_dom = [a for a in g.applications if dom in a.domain_ids]
    caps = [c for c in g.capabilities if c.domain_id == dom]
    peers = Counter(e.capability for e in g.edges if getattr(e, "kind", "") == "has")
    diff = step["version"]["diff"]
    found = set(diff["capabilities_added"]) | {m["into"] for m in diff["capabilities_merged"]}
    ext = step["extraction"]
    gaps = {}
    for k, v in step["refit"]["targets"].items():
        if v.get("fitted"):
            rows = v["gaps"]["new"] + v["gaps"]["kept"]
            gaps[k] = {"gaps": len(rows), "covered": sum(1 for r in rows if r["catalogue"].startswith("fits")),
                       "review": v["counts"].get("review", 0)}
        else:
            gaps[k] = {"fitted": False, "reason": v["reason"]}
    timing = json.loads((d / "timing.json").read_text(encoding="utf-8")) if (d / "timing.json").is_file() else {}
    return {"run": run_id, "inputs": s.inputs or ",".join(s.sources), "domain": dom, "base": s.base,
            "libraries": len(in_dom), "languages": len({a.language for a in in_dom}),
            "libraries_added": diff["applications_added"], "capabilities": len(caps),
            "capabilities_added": len(diff["capabilities_added"]), "merges": len(diff["capabilities_merged"]),
            "caps_2plus_peers": sum(1 for c in caps if peers[c.id] >= 2),
            "dropped": {"discovery": step["discovery"]["counts"]["dropped"],
                        "sections": step["fetch"]["counts"]["sections_dropped"],
                        "extraction": ext["counts"]["dropped_by"]},
            "review_pending": step["review"]["counts"]["queued"] + len(step["refit"].get("absence_queue", [])),
            "gaps": gaps, "found": sorted(found), "time_s": timing, "model": _tokens(d / "model-calls.jsonl")}


def compare(run_ids: list[str], *, runs: Path = RUNS, out: Path | None = None) -> dict[str, Any]:
    rows = [_summary(r, runs) for r in run_ids]
    sets = {r["run"]: set(r["found"]) for r in rows}
    unique = {r: sorted(v - set().union(*(sets[o] for o in sets if o != r))) for r, v in sets.items()}
    pair = {f"{a} vs {b}": round(len(sets[a] & sets[b]) / len(sets[a] | sets[b]), 3) if sets[a] | sets[b] else None
            for a, b in combinations(sets, 2)}
    res = {"runs": rows, "unique_contributions": unique, "pairwise_jaccard": pair}
    out = out or (runs / ("compare-" + "-".join(run_ids))[:120])
    out.mkdir(parents=True, exist_ok=True)
    _w(out / "compare.json", res)
    (out / "COMPARE.md").write_text(compare_md(res), encoding="utf-8", newline="\n")
    res["written"] = out.as_posix()
    return res


def compare_md(res: dict[str, Any]) -> str:
    L = ["# World experiments compared", "",
         "| run | inputs | libraries (langs) | +libs | capabilities | +caps | merges | 2+ peers | review pending | "
         "model calls | tokens in/out | seconds |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in res["runs"]:
        L.append(f"| {r['run']} | {r['inputs']} | {r['libraries']} ({r['languages']}) | {len(r['libraries_added'])} | "
                 f"{r['capabilities']} | {r['capabilities_added']} | {r['merges']} | {r['caps_2plus_peers']} | "
                 f"{r['review_pending']} | {r['model']['calls']} | {r['model']['tokens_in']}/{r['model']['tokens_out']} "
                 f"| {round(sum(r['time_s'].values()))} |")
    L += ["", "## Gaps per repository (gaps / covered by the catalogue / disagreements in review)", ""]
    for r in res["runs"]:
        L.append(f"- {r['run']}: " + "; ".join(f"{k} " + (f"{v['gaps']}/{v['covered']}/{v['review']}" if "gaps" in v
                                                            else f"not fitted ({v['reason']})")
                                                for k, v in r["gaps"].items()))
    L += ["", "## Dropped items by reason", ""]
    for r in res["runs"]:
        L.append(f"- {r['run']}: discovery {r['dropped']['discovery']}; sections {r['dropped']['sections']}; "
                 f"extraction {r['dropped']['extraction']}")
    L += ["", "## Unique contributions (capabilities only that run found or extended)", ""]
    for k, v in res["unique_contributions"].items():
        L.append(f"- {k}: {len(v)}" + (f" ({', '.join(v[:6])}{', ...' if len(v) > 6 else ''})" if v else ""))
    L += ["", "## Pairwise overlap (Jaccard of the capability sets each run found or extended)", ""]
    for k, v in res["pairwise_jaccard"].items():
        L.append(f"- {k}: {v}")
    return "\n".join(L) + "\n"


def queue(run_id: str, runs: Path = RUNS) -> list[dict[str, Any]]:
    """A finished run's review queue (step 6), each item with its members' evidence."""
    d, _, _ = _run(run_id, runs)
    rev = json.loads((d / "steps" / "06-review.json").read_text(encoding="utf-8"))
    ext = {e["id"]: e for e in json.loads((d / "steps" / "04-extraction.json").read_text(encoding="utf-8"))["kept"]}
    out = []
    for q in rev["queue"]:
        members = q["item"].get("members") or []
        out.append({**q, "evidence": [ext[m] for m in members if m in ext], "decidable": bool(members)})
    fit = json.loads((d / "steps" / "08-refit.json").read_text(encoding="utf-8")) if (d / "steps" /
                                                                                       "08-refit.json").is_file() else {}
    for q in fit.get("absence_queue", []):
        out.append({**q, "evidence": [], "decidable": True})
    return out


VERDICTS = ("full", "partial", "absent", "undetermined")


def review(run_id: str, *, approve: list[str] = (), reject: list[str] = (), session: str = "cli",
           store: Store | None = None, runs: Path = RUNS, model: Any = None, http: Any = None,
           verdict: dict[str, str] | None = None, by: str = "") -> dict[str, Any]:
    """A person's decisions on a finished run's queue (``q:`` ids) become a review run ``<run>-r<k>``: the same
    settings and base, the source run's recorded answers (so no question is asked again) and the decisions as
    human input. An update's review may replace the update's own version while that version is active; an
    experiment's review is another experiment. Every decision goes in the audit log."""
    import shutil

    st = store or Store(P.WORLD)
    d, s, res = _run(run_id, runs)
    items = {q["id"]: q for q in queue(run_id, runs)}
    verdict = dict(verdict or {})
    unknown = [i for i in [*approve, *reject, *verdict] if i not in items]
    if unknown:
        raise UpdateError(f"not in {run_id}'s queue: {unknown}")
    if set(approve) & set(reject) or (set(approve) | set(reject)) & set(verdict):
        raise UpdateError("an item can have only one decision (approve, reject or a stated verdict)")
    bad = {i: v for i, v in verdict.items() if items[i]["kind"] != "absence" or v not in VERDICTS}
    if bad:
        raise UpdateError(f"{bad}: a stated verdict is for absence items only, one of {', '.join(VERDICTS)}")
    undecidable = [i for i in [*approve, *reject] if not items[i]["decidable"]]
    if undecidable:
        raise UpdateError(f"{undecidable}: these merges join two existing capabilities; edit them with a new run")
    human = json.loads(s.human) if s.human else {}
    for key, ids in (("approve", approve), ("reject", reject)):
        ids = [i for i in ids if items[i]["kind"] != "absence"]
        human[key] = sorted({*human.get(key, []), *(m for i in ids for m in items[i]["item"]["members"])})
    for key, ids in (("model", approve), ("mechanical", reject)):  # absences: approve = the model's verdict
        for i in ids:
            if items[i]["kind"] == "absence":
                human.setdefault("absences", {}).setdefault(items[i]["target"], {})[items[i]["capability"]] = key
    # V20-D31: a person may state the verdict when both sides are wrong (e.g. the code has the feature in full).
    for i, status in verdict.items():
        human.setdefault("absences", {}).setdefault(items[i]["target"], {})[items[i]["capability"]] = status
    k = 1
    while (runs / f"{run_id}-r{k}").exists():
        k += 1
    new_id = f"{run_id}-r{k}"
    nd = runs / new_id
    nd.mkdir(parents=True)
    if (d / "decisions").is_dir():
        shutil.copytree(d / "decisions", nd / "decisions")
    (nd / "human.json").write_text(canonical_json(human), encoding="utf-8", newline="\n")
    fields = {**json.loads((d / "run.json").read_text(encoding="utf-8")), "run_id": new_id,
              "human": str(nd / "human.json"), "review_of": run_id, "session": session, "started": "",
              "supersedes": None if s.experiment else res.get("version"), "reviewer": by}
    ns = Settings(**fields)
    for i in approve:
        st.audit("review", i, f"approved by {by or 'a person'}", session=session, run=new_id, source_run=run_id)
    for i in reject:
        st.audit("review", i, f"rejected by {by or 'a person'}", session=session, run=new_id, source_run=run_id)
    for i, v in verdict.items():
        st.audit("review", i, f"verdict stated by {by or 'a person'}: {v}", session=session, run=new_id,
                 source_run=run_id)
    kw = {k2: v for k2, v in (("model", model), ("http", http)) if v is not None}
    out = UpdateRun(ns, mode="live", runs=runs, store=st, **kw).run()
    return {"run": new_id, "review_of": run_id, "approved": list(approve), "rejected": list(reject),
            "verdicts": verdict, **out}
