"""``repoforge world correct``: a recorded, code-only correction of the active world (V20-D33).

A correction never rewrites history. It starts from the active version, applies a spec kept in the run folder
(``runs/world/<id>/correction.json``) and writes the result as a new version whose parent is the active one. The runs it
corrects keep their original records; the spec names them and says what was wrong. No model and no network.

What a spec can do:

* ``relabel_applications`` / ``relabel_capabilities``: entries recorded as ``proposed_by: person`` that no person
  entered get ``label`` instead (and ``found_by`` likewise);
* ``approved_in_review``: capabilities a review approved get ``decided_by: <label>: approved in review`` and an
  honest ``verified_by`` (the model's separate check did not support them);
* ``relabel_fit_decisions``: absence rows decided in review (``decided_by: person (...)``) get the label;
* ``set_verified_by``: ``[{"id", "was", "now"}]``: a capability's ``verified_by`` text is replaced, only if it is
  exactly ``was`` in this version (C2: the two s36-d capabilities that still said "person");
* ``recompute_coverage``: ``[target, ...]``: rewrite ``mappings/<target>.json`` from the factory's rules and the
  catalogue's operations (V20-D35, ``repoforge.world.update.coverage``); the spec's ``by`` names the version
  ("coverage", not "correction");
* ``remove_applications``: libraries that should not be in the world, each with a reason. Their edges go, and so do
  capabilities left with no library; the removed entries are kept in ``provenance.removed`` with the reason. A removal
  that would touch a target's fit or gaps is refused (that needs a re-fit, not a correction).

``audit_only`` with an ``audit`` block (C3): no new version. Old audit lines are never edited; the spec says which
lines the Versions page shows with corrected wording (``repoforge.world.audit_view``). The selection must hold exactly
``expected_entries`` lines, and one audit line records the correction.

``--mode replay`` rebuilds the version from its base and the spec and compares every file with the recorded version
(an audit-only correction: counts the selected lines again and compares them with the recorded ones).
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from repoforge.world import paths as P
from repoforge.world.schema import WorldGraph, canonical_json
from repoforge.world.versions import Store

RUNS = P.ROOT / "runs" / "world"
AGENT = "Claude Code session (at the owner's request)"


class CorrectionError(RuntimeError):
    pass


def _w(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(canonical_json(obj), encoding="utf-8", newline="\n")


def _materialise(st: Store, n: int, dest: Path) -> None:
    for rel, sha in st.manifest(n)["files"].items():
        t = dest / rel
        t.parent.mkdir(parents=True, exist_ok=True)
        t.write_bytes((st.objects / sha).read_bytes())


def apply(world: Path, spec: dict[str, Any]) -> dict[str, Any]:
    """Apply ``spec`` to the world folder ``world`` in place; returns what changed. Refuses anything unexpected."""
    label, cid = spec["label"], spec["id"]
    rep: dict[str, Any] = {"id": cid, "label": label}
    pp = world / "graph" / "provenance.json"
    prov = json.loads(pp.read_text(encoding="utf-8"))

    for key, section in (("relabel_applications", "applications"), ("relabel_capabilities", "capabilities")):
        done = []
        for i in spec.get(key, []):
            e = prov[section].get(i)
            if e is None or e.get("proposed_by") != "person":
                raise CorrectionError(f"{i}: not recorded as proposed_by person in this version")
            e["proposed_by"] = label
            if "found_by" in e:
                e["found_by"] = [label if x == "person" else x for x in e["found_by"]]
            e["correction"] = cid
            done.append(i)
        rep[key] = done

    approved = []
    for i in spec.get("approved_in_review", []):
        e = prov["capabilities"].get(i)
        if e is None:
            raise CorrectionError(f"{i}: no provenance entry in this version")
        e["decided_by"] = f"{label}: approved in review"
        e["verified_by"] = ("code (verbatim quote); the local model's separate check did not support it, so it was "
                            "approved in review")
        e["correction"] = cid
        approved.append(i)
    rep["approved_in_review"] = approved

    reworded = []
    for r in spec.get("set_verified_by", []):
        e = prov["capabilities"].get(r["id"])
        if e is None or e.get("verified_by") != r["was"]:
            raise CorrectionError(f"{r['id']}: verified_by is not {r['was']!r} in this version")
        e["verified_by"] = r["now"]
        e["correction"] = cid
        reworded.append(r["id"])
    if reworded:  # only when the spec asks: older corrections' results keep their recorded keys
        rep["set_verified_by"] = reworded

    fits: dict[str, int] = {}
    if spec.get("relabel_fit_decisions"):
        for f in sorted((world / "fits").glob("*.json")):
            data = json.loads(f.read_text(encoding="utf-8"))
            n = 0
            for r in data.get("map", []):
                d = r.get("decided_by")
                if isinstance(d, str) and d.startswith("person"):
                    r["decided_by"] = label + d[len("person"):]
                    n += 1
            if n:
                _w(f, data)
                fits[f.stem] = n
    rep["fit_decisions_relabelled"] = fits

    rm = {r["id"]: r["reason"] for r in spec.get("remove_applications", [])}
    if rm:
        g = WorldGraph.load(world / "graph")
        unknown = set(rm) - {a.id for a in g.applications}
        if unknown:
            raise CorrectionError(f"not in this version: {sorted(unknown)}")
        before_caps = {e.capability for e in g.edges if getattr(e, "application", None) in rm}
        edges = [e for e in g.edges if getattr(e, "application", None) not in rm]
        held = {e.capability for e in edges if getattr(e, "kind", "") == "has"}
        orphan = sorted(before_caps - held)
        touched = [f.name for d in ("fits", "gaps") for f in sorted((world / d).glob("*.json"))
                   if any(x in f.read_text(encoding="utf-8") for x in [*rm, *orphan])]
        if touched:
            raise CorrectionError(f"removing these would change {touched}: re-fit instead of correcting")
        used_before = {i for e in g.edges for i in getattr(e, "evidence_ids", [])} | \
                      {i for s in g.scenarios for i in s.evidence_ids}
        edges = [e for e in edges if e.capability not in orphan]
        scen = [s for s in g.scenarios if s.capability_id not in orphan]
        used_after = {i for e in edges for i in getattr(e, "evidence_ids", [])} | {i for s in scen for i in s.evidence_ids}
        gone_ev = used_before - used_after
        g = WorldGraph(domains=g.domains, applications=[a for a in g.applications if a.id not in rm],
                       capabilities=[c for c in g.capabilities if c.id not in orphan],
                       evidence=[e for e in g.evidence if e.id not in gone_ev], scenarios=scen, edges=edges)
        g.dump(world / "graph")
        removed = prov.setdefault("removed", [])
        for i, why in sorted(rm.items()):
            removed.append({"id": i, "reason": why, "correction": cid, "was": prov["applications"].pop(i, None)})
        for i in orphan:
            removed.append({"id": i, "reason": "its only library was removed", "correction": cid,
                            "was": prov["capabilities"].pop(i, None)})
        rep["removed"] = {"applications": sorted(rm), "capabilities": orphan, "evidence": len(gone_ev)}
    _w(pp, prov)
    if spec.get("recompute_coverage"):
        from repoforge.world.update import coverage as CV

        rep["coverage"] = CV.recompute(world, list(spec["recompute_coverage"]))
    return rep


def correct(spec_path: Path, run_id: str, *, runs: Path = RUNS, store: Store | None = None,
            session: str = "cli") -> dict[str, Any]:
    st = store or Store(P.WORLD)
    st.check_clean()
    d = runs / run_id
    if d.exists():
        raise CorrectionError(f"run {run_id} exists; replay it with --mode replay or pick a new id")
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    base = st.active()
    if spec.get("audit_only"):
        return _audit_correction(st, spec, run_id, d, session)
    d.mkdir(parents=True)
    _w(d / "correction.json", spec)
    _w(d / "run.json", {"run_id": run_id, "kind": "correction", "base": base, "session": session})
    sandbox = d / "world"
    _materialise(st, base, sandbox)
    rep = apply(sandbox, spec)
    n = st.snapshot_from(sandbox, by=spec.get("by", "correction"), reason=spec["reason"],
                         source={"run": run_id, "base": base, "correction": spec["id"]}, activate=True, session=session)
    rep.update(version=n, base=base, active=st.active())
    _w(d / "result.json", rep)
    return rep


def _audit_correction(st: Store, spec: dict[str, Any], run_id: str, d: Path, session: str) -> dict[str, Any]:
    from repoforge.world import audit_view as AV

    a = spec.get("audit") or {}
    if not a.get("select") or not a.get("replace"):
        raise CorrectionError("an audit-only correction needs audit.select and audit.replace")
    sel = AV.selected(st.audit_log(), spec)
    if len(sel) != a.get("expected_entries"):
        raise CorrectionError(f"the selection holds {len(sel)} audit lines, the spec expects {a.get('expected_entries')}")
    d.mkdir(parents=True)
    _w(d / "correction.json", spec)
    _w(d / "run.json", {"run_id": run_id, "kind": "audit-correction", "base": st.active(), "session": session})
    rep = {"id": spec["id"], "label": spec["label"], "audit_entries": len(sel), "version": None,
           "active": st.active(), "selected": [{k: e.get(k) for k in ("time", "run", "target", "reason")} for e in sel]}
    _w(d / "result.json", rep)
    st.audit("correction", "audit log", spec["reason"], session=session, run=run_id, correction=spec["id"],
             entries=len(sel))
    return {k: v for k, v in rep.items() if k != "selected"}


def replay(run_id: str, *, runs: Path = RUNS, store: Store | None = None) -> dict[str, Any]:
    st = store or Store(P.WORLD)
    d = runs / run_id
    run, res = (json.loads((d / f).read_text(encoding="utf-8")) for f in ("run.json", "result.json"))
    spec = json.loads((d / "correction.json").read_text(encoding="utf-8"))
    if spec.get("audit_only"):
        from repoforge.world import audit_view as AV

        now = [{k: e.get(k) for k in ("time", "run", "target", "reason")} for e in AV.selected(st.audit_log(), spec)]
        return {"run": run_id, "audit_entries": len(now), "identical": now == res["selected"],
                "differs": [] if now == res["selected"] else ["selected audit lines"]}
    out = d / "replay" / "world"
    if out.exists():
        shutil.rmtree(out)
    _materialise(st, run["base"], out)
    apply(out, spec)
    want = st.manifest(res["version"])["files"]
    got = Store(out).tracked()
    diff = sorted(set(want.items()) ^ set(got.items()))
    return {"run": run_id, "files_compared": len(want), "identical": not diff, "differs": sorted({k for k, _ in diff})}
