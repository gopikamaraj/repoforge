"""Backfill importers: ``repoforge trace import --flow <flow> --root <worktree>`` and ``--all``.

``--all`` follows docs/trace/INVENTORY.md: which worktree (relative to the folder holding the worktrees) has each
flow's files. Importers only read those worktrees; they write nothing outside the trace root.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

# flow -> worktree folder name, per docs/trace/INVENTORY.md
INVENTORY: dict[str, str] = {
    "step1": "repo-forge",
    "step2": "repo-forge",
    "step3": "repoforge-localflow",
    "localflow": "repoforge-localflow",
    "localflow-tuned": "repoforge-localflow",
    "phase0": "repoforge-research-p2",
    "phase1": "repoforge-research-p2",
    "phase2": "repoforge-research-p2",
    "phase3": "repoforge-research-p2",
    "wave1": "repoforge-research-w1",
}
# worktrees whose gitignored repoforge-data/research-validations hold each phase's Harbor runs
VALIDATION_ROOTS = ["repoforge-research", "repoforge-research-p1", "repoforge-research-p2"]
PHASE_CALLS = {"phase3": ("docs/research/phase3/evidence/model-calls.jsonl", "workspace/p3-drafts")}


def _draft_runs(root: Path) -> list[Path]:
    d = root / "drafts"
    out = [p for p in sorted(d.glob("2*")) if p.is_dir()] + [p for p in sorted((d / "dev").glob("2*")) if p.is_dir()]
    return out


def import_flow(flow: str, root: Path, trace_root: Path | str | None, *, run_id: str | None = None,
                base: Path | None = None, log: Callable[[str], None] = print) -> list[dict[str, Any]]:
    from repoforge.trace.importers.drafts import DraftsImporter
    from repoforge.trace.importers.others import Step1Importer, Step2Importer, Wave1Importer
    from repoforge.trace.importers.research import CallRegistry, attach_calls, research_runs

    root = Path(root)
    results: list[dict[str, Any]] = []
    if flow == "step1":
        results.append(Step1Importer(root, run_id or "step1", trace_root).run())
    elif flow == "step2":
        results.append(Step2Importer(root, run_id or "step2-factory", trace_root).run())
    elif flow == "wave1":
        results.append(Wave1Importer(root, run_id or "wave1", trace_root).run())
    elif flow in ("step3", "localflow", "localflow-tuned"):
        for rd in _draft_runs(root):
            if DraftsImporter.detect_flow(rd) != flow or (run_id and f"{flow}-{rd.name}" != run_id):
                continue
            imp = DraftsImporter(root, rd, trace_root)
            log(f"  importing {imp.run_id}")
            results.append(imp.run())
    elif flow.startswith("phase"):
        base = base or root.parent
        vroots = [base / v for v in VALIDATION_ROOTS if (base / v).is_dir()] + [root]
        reg = CallRegistry()
        runs = research_runs(root, flow, trace_root, vroots, reg, only=run_id)
        extra = []
        if flow in PHASE_CALLS and not run_id:
            logp, drafts = PHASE_CALLS[flow]
            orphan = attach_calls(root / logp, root / drafts, runs, reg, root, flow, trace_root)
            if orphan is not None:
                extra.append(orphan)
        for r in runs + extra:
            results.append(r.finish())
    else:
        raise ValueError(f"unknown flow {flow!r}; known: {sorted(INVENTORY)}")
    return results


def import_all(base: Path, trace_root: Path | str | None, log: Callable[[str], None] = print) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for flow, wt in INVENTORY.items():
        root = base / wt
        if not root.is_dir():
            log(f"skip {flow}: {root} not found")
            continue
        log(f"{flow} <- {root}")
        out += import_flow(flow, root, trace_root, base=base, log=log)
    return out


def report(results: list[dict[str, Any]]) -> str:
    """Per run: units, step events, model calls, artefacts, completeness, unclassified (top 10 texts), redactions."""
    from collections import Counter

    lines = ["| run | flow | units | steps | model calls | artefacts | completeness | failures | unclassified | "
             "redactions |", "|---|---|---|---|---|---|---|---|---|---|"]
    tot_f = tot_u = 0
    texts: Counter = Counter()
    for r in results:
        c = r["counts"]
        tot_f += c["failures"]
        tot_u += c["unclassified"]
        for t, n in r.get("unclassified_top") or []:
            texts[t] += n
        lines.append(f"| {r['run_id']} | {r['flow']} | {c['units']} | {c['steps']} | {c['model_calls']} | "
                     f"{c['artifacts']} | {r['completeness']:.2f} | {c['failures']} | {c['unclassified']} | "
                     f"{r['redactions']} |")
    share = (tot_u / tot_f * 100) if tot_f else 0.0
    lines.append("")
    lines.append(f"unclassified: {tot_u} of {tot_f} failures ({share:.1f}%)")
    for t, n in texts.most_common(10):
        lines.append(f"  {n:4d}  {t}")
    return "\n".join(lines)
