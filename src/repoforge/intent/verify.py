"""Stage 4: verification, all code, the same for every source of candidates.

Steps: valid (the spec is well formed, the interpreter runs every derived input, and every rule changes something a
test observes) -> grounded -> novel (new names; derived tests fail on the unmodified package) -> distinct (IR
structure and predicted code sites) -> certified (Lean). A record carries no time or date, so a replay writes the
same bytes.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from repoforge.irloop import common as K
from repoforge.irloop import funnel as F

STEPS = ("valid", "grounded", "novel", "distinct", "certified")


def new_record(pid: str, source: str, **extra: Any) -> dict[str, Any]:
    return {"pid": pid, "source": source, "steps": {}, "stopped_at": None, "stop_reason": None, **extra}


def ground(env: F.Env, model: dict[str, Any], rec: dict[str, Any], idea: dict[str, Any] | None,
           gap_ids: list[str]) -> tuple[bool, str | None, dict[str, Any]]:
    """An intent cites one anchor (a gap, or ``extend:<capability>``) and evidence ids of that anchor. A candidate
    from another source is grounded when it cites a real gap id."""
    if idea is None:
        real = [g for g in gap_ids if g in env.gap_ids]
        return bool(real), None if real else "no_real_gap_id", {
            "kind": "gap", "ids": real, "evidence": sorted({e for g in real for e in env.evidence[g]})}
    anchor = idea.get("anchor") or ""
    cited = set(idea.get("evidence") or [])
    if anchor.startswith("extend:"):
        cap = next((c for c in model["capabilities"] if c["id"] == anchor[7:]), None)
        have = set(cap["evidence"]) if cap and cap["status"] in ("full", "partial") and cap["peers"] else set()
        kind = "extend"
    else:
        have = set(env.evidence.get(anchor) or ())
        kind = "gap"
    both = sorted(cited & have)
    why = None if both else ("anchor_unknown" if not have else "evidence_of_another_capability")
    return bool(both), why, {"kind": kind, "ids": [anchor], "evidence": both}


def static_checks(env: F.Env, rec: dict[str, Any], spec: dict[str, Any], others: dict[str, Any],
                  work: Path) -> Any:
    """valid, novel and distinct (the repairable steps). Returns the feature when all three pass."""
    from repoforge.specgen import filters as SF
    from repoforge.stepper.flows.spec_compiled import load_pipeline

    f = F.check_valid(env, rec, spec)
    if f is None:
        return None
    ok, why, detail = SF.f_reachability(env.ctx, spec)
    if not ok:
        F.step(rec, "valid", False, why, **detail)
        return None
    tests = F.render_tests(load_pipeline(), f)
    K.write(work / "test_feature.py", tests)
    if not F.check_novel(env, rec, f, tests):
        return None
    if not F.check_distinct(env, rec, f, others):
        return None
    return f


def verify(env: F.Env, model: dict[str, Any], rec: dict[str, Any], spec: dict[str, Any] | None,
           others: dict[str, Any], out: Path, *, idea: dict[str, Any] | None = None,
           gap_ids: list[str] | None = None, gate_grounded: bool = True) -> Any:
    """The whole chain for one candidate. Returns the certified feature, else None; ``rec`` says where it stopped."""
    if spec is None:
        F.step(rec, "valid", False, rec.get("no_spec_reason") or "no_spec")
        return None
    path = out / "specs" / f"{rec['pid']}.ir.yaml"
    K.write(path, f"# Candidate {rec['pid']} ({rec['source']}); counted = false. Do not edit: regenerate.\n"
            + yaml.safe_dump(spec, sort_keys=False, allow_unicode=True, width=110, default_flow_style=None))
    rec["spec"] = path.relative_to(out).as_posix()  # relative to the run: a replay elsewhere is equal
    rec["spec_id"] = spec.get("id")
    f = F.check_valid(env, rec, spec)
    if f is None:
        return None
    from repoforge.intent import brief_cell

    rec["cell"] = brief_cell(f)
    grounded, why, detail = ground(env, model, rec, idea, gap_ids or [])
    rec["grounding"] = detail
    F.step(rec, "grounded", grounded, why)
    if not grounded:
        if gate_grounded:
            return None
        rec["steps"]["grounded"]["gating"] = False
        rec["stopped_at"] = rec["stop_reason"] = None
    work = out / "work" / rec["pid"]
    f = static_checks(env, rec, spec, others, work)
    if f is None:
        return None
    tests = (work / "test_feature.py").read_text(encoding="utf-8")
    if not F.check_certified(rec, f, path, tests, work / "lean"):
        return None
    return f
