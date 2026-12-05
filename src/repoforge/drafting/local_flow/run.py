"""``factory generate --flow local``: plan, run attempts until ``count`` are ACCEPTED or ``max_attempts``
are used, append a progress entry after every attempt, and write the report with the per-step table.

The local flow only runs on local backends: ``ollama`` (or ``replay`` of a recorded local run).
"""

from __future__ import annotations

import json
import shutil
import time
from collections import defaultdict
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from repoforge.adapters import get_adapter
from repoforge.contracts.models import RepoRef
from repoforge.drafting.chain import Drafter
from repoforge.drafting.local_flow.flow import LocalAttempt, LocalFlow
from repoforge.drafting.settings import DraftingConfigError, DraftingSettings
from repoforge.drafting.local_flow.tuning import Tuning
from repoforge.generation import planner
from repoforge.generation.generate import existing_contracts

LOCAL_BACKENDS = frozenset({"ollama", "replay"})
STEPS = ("B-idea", "C1-api", "C2-rules", "C3-cases", "C3-guards", "C3-gap", "D-reference", "E1-setup",
         "E3-arbitrate", "F1-wrong")


def require_local(s: DraftingSettings) -> None:
    """The local flow refuses to start with any backend other than ollama or replay (STEP3B rules)."""
    names = set(s.chain) | {n for c in s.role_chains.values() for n in c}
    bad = sorted(names - LOCAL_BACKENDS)
    if bad:
        raise DraftingConfigError("the local flow only runs on local backends (ollama, or replay of a local run); "
                                  f"remove {bad} from REPOFORGE_DRAFTER / REPOFORGE_DRAFTER_<ROLE>",
                                  chain=sorted(names))


def append_progress(path: Path, r: LocalAttempt, run_id: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    c = r.brief["cell"]
    tried = r.tried[-1] if r.tried else {}
    lines = [f"## {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')} — {run_id} {r.attempt_id}: **{r.verdict}**", "",
             f"- Cell: {c['task_type']} / {c['area']} / {c['rule_kind']} / {c['api_surface']} / {c['rule_count']} rule(s)",
             f"- Distinct ideas passing the filters: {len(r.ideas)} (candidates rejected by code: {r.ideas_rejected}); tried: "
             + (", ".join(f"`{t['idea']['name']}` (stopped at {t['step'] or 'end'})" for t in r.tried) or "none"),
             f"- Ended at: {r.stage}" + (f" — {r.reasons[0][:400]}" if r.reasons else ""),
             f"- Arbitrations: {r.arbitrations}; gap fills: {r.gap_fills}; wrong patches: "
             f"{sum(1 for w in tried.get('wrong', []) if w['status'] == 'caught')} targeted caught, "
             f"{sum(1 for m in tried.get('mutants', []) if m['result'] == 'killed')} mechanical killed",
             f"- Model calls: {len(r.calls)}; wall time {r.stage_seconds.get('total', 0) / 60:.1f} min", ""]
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")


def step_table(step_logs: list[dict[str, Any]]) -> list[str]:
    """Per step: calls, first-try pass rate, pass rate after retries, average retries, context use, latency
    (and how much of it was the server loading the model, which another client's model can force)."""
    by: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for e in step_logs:
        by[e.get("step", "?")].append(e)
    out = ["| Step | Calls | Gaps | First-try pass | Pass after retries | Avg tries per gap | Avg context use | Avg latency s | of which model load s | Infra retries |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for step in [*STEPS, *sorted(set(by) - set(STEPS))]:
        everything = by.get(step, [])
        es = [e for e in everything if not e.get("infra_retry")]  # re-sent after a timeout: not a try
        infra = len(everything) - len(es)
        if not es:
            continue
        gaps: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
        for e in es:
            gaps[(e.get("attempt"), e.get("gap"), e.get("candidate", 0), e.get("gap_seq", 0))].append(e)
        first = sum(1 for g in gaps.values() if g[0].get("ok"))
        after = sum(1 for g in gaps.values() if any(x.get("ok") for x in g))
        ctx = [((e.get("context") or {}).get("used_fraction")) for e in es if (e.get("context") or {}).get("used_fraction")]
        lat = [e.get("seconds") or e.get("wall_s") or 0 for e in es]
        load = [e.get("load_s") or 0 for e in es]
        out.append(f"| {step} | {len(es)} | {len(gaps)} | {first}/{len(gaps)} ({first / len(gaps):.0%}) | "
                   f"{after}/{len(gaps)} ({after / len(gaps):.0%}) | {len(es) / len(gaps):.2f} | "
                   f"{(sum(ctx) / len(ctx)) if ctx else 0:.1%} | {sum(lat) / len(lat):.1f} | {sum(load) / len(load):.1f} | {infra} |")
    return out


def load_step_logs(run_dir: Path) -> list[dict[str, Any]]:
    out = []
    for p in sorted(Path(run_dir).glob("a[0-9]*/steps.jsonl")):
        seq: dict[tuple[Any, ...], int] = defaultdict(int)
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                e = json.loads(line)
                e.setdefault("attempt", p.parent.name)
                key = (e.get("step"), e.get("gap"), e.get("candidate", 0))
                if e.get("try", 1) == 1:
                    seq[key] += 1
                e["gap_seq"] = seq[key]
                out.append(e)
    return out


def report_markdown(results: list[LocalAttempt], drafter: Drafter, total_s: float, count: int, max_attempts: int,
                    seed: int) -> str:
    accepted = [r for r in results if r.verdict == "ACCEPTED"]
    calls = sum(len(r.calls) for r in results)
    lines = [f"# Local flow report ({datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')})", "",
             f"Run `{drafter.run_id}`, chain `{','.join(drafter.chain_names)}`, seed {seed}, target {count} ACCEPTED in "
             f"at most {max_attempts} attempts. No paid model calls (the local flow refuses other backends).", "",
             f"**{len(accepted)} of {len(results)} attempts ACCEPTED.** Wall time {total_s / 60:.1f} min; model calls "
             f"{calls}" + (f"; per accepted task: {calls / len(accepted):.0f} calls, {total_s / 60 / len(accepted):.1f} min"
                           if accepted else "") + ".", "",
             "| Attempt | Cell | Task | Verdict | Ended at | Ideas ok / tried | Arbitrations | Gap fills | "
             "Wrong (targeted / mechanical) | Calls | Min |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        c = r.brief["cell"]
        t = r.tried[-1] if r.tried else {}
        tw = sum(1 for w in t.get("wrong", []) if w["status"] == "caught")
        mw = sum(1 for m in t.get("mutants", []) if m["result"] == "killed")
        lines.append(f"| {r.attempt_id} | {c['task_type']}/{c['area']}/{c['rule_kind']}/{c['api_surface']}/{c['rule_count']} "
                     f"| `{r.task_id or '-'}` | **{r.verdict}** | {r.stage} | {len(r.ideas)} / {len(r.tried)} | "
                     f"{r.arbitrations} | {r.gap_fills} | {tw} / {mw} | {len(r.calls)} | "
                     f"{r.stage_seconds.get('total', 0) / 60:.1f} |")
    lines += ["", "## Per step", "", *step_table(load_step_logs(drafter.run_dir)), "", "## Reasons", ""]
    for r in results:
        if r.verdict != "ACCEPTED":
            lines.append(f"- **{r.attempt_id}** ({r.stage}): " + " | ".join(x[:500] for x in r.reasons[:3]))
        for t in r.tried:
            if t["step"]:
                lines.append(f"  - idea `{t['idea']['name']}` stopped at {t['step']}: {t['reason'][:300]}")
    return "\n".join(lines) + "\n"


def run_local(*, adapter_name: str, repo: RepoRef, clone: Path, study: dict[str, Any], drafter: Drafter, count: int,
              max_attempts: int, seed: int, contracts_root: Path, tasks_out: Path, evidence: Path, data_dir: Path,
              report_path: Path, progress_path: Path, task_types: tuple[str, ...] = ("feature", "change"),
              validate: bool = True, plan_from: Path | None = None, code_model: str | None = None,
              idea_candidates: int = 8, tuning: Tuning | None = None) -> list[LocalAttempt]:
    tuning = tuning or Tuning()
    adapter = get_adapter(adapter_name)
    generated = contracts_root / "generated"
    generated.mkdir(parents=True, exist_ok=True)
    covered, listing, ids = existing_contracts([contracts_root])
    if plan_from is not None:
        plan_file = Path(plan_from) / "plan.json" if Path(plan_from).is_dir() else Path(plan_from)  # a run dir or its plan
        briefs = [b for b in json.loads(plan_file.read_text(encoding="utf-8"))
                  if b["cell"]["task_type"] in task_types][:max_attempts]  # bugfix cells: not in this flow
    else:
        briefs = planner.plan(max_attempts, seed=seed, areas={a: list(f) for a, f in adapter.areas.items()},
                              covered=covered, existing=listing, task_types=task_types)
    (drafter.run_dir / "plan.json").write_text(json.dumps(briefs, indent=2, sort_keys=True) + "\n", encoding="utf-8",
                                               newline="\n")
    (drafter.run_dir / "settings.json").write_text(json.dumps(
        {"flow": "local", "code_model": code_model, "idea_candidates": idea_candidates, "tuning": tuning.as_dict(),
         "plan_from": Path(plan_from).as_posix() if plan_from else None}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    flow = LocalFlow(adapter=adapter, repo=repo, clone=clone, study=study, drafter=drafter,
                     work=data_dir / "generate" / drafter.run_id, contracts_out=generated, tasks_out=tasks_out,
                     evidence=evidence, data_dir=data_dir, contract_roots=[contracts_root], existing_ids=ids,
                     validate=validate, code_model=code_model, seed=seed, idea_candidates=idea_candidates,
                     tuning=tuning)
    if tuning.keep_alive:
        for b in _ollama_backends(drafter):
            b.keep_alive = tuning.keep_alive  # bounded: the GPU server is shared
    started = time.monotonic()
    results: list[LocalAttempt] = []
    try:
        _attempts(flow, briefs, results, drafter, count, max_attempts, seed, progress_path, report_path, started)
    finally:
        if tuning.keep_alive:
            unloaded = [u for b in _ollama_backends(drafter) for u in b.unload()]
            (drafter.run_dir / "unload.json").write_text(json.dumps(unloaded, indent=2) + "\n", encoding="utf-8",
                                                          newline="\n")
    return results


def require_endpoint(drafter: Drafter) -> None:
    """Before any work: a chain that can only go to Ollama must have a reachable server (EndpointError otherwise).
    A chain with a fallback backend, or a replay, is left to the chain itself."""
    for chain in [drafter.backends, *drafter.role_backends.values()]:
        if all(getattr(b, "name", "") == "ollama" and hasattr(b, "preflight") for b in chain):
            chain[0].preflight()


def _ollama_backends(drafter: Drafter) -> list[Any]:
    seen: dict[int, Any] = {}
    for b in [*drafter.backends, *(x for bs in drafter.role_backends.values() for x in bs)]:
        if getattr(b, "name", "") == "ollama":
            seen[id(b)] = b
    return list(seen.values())


def _attempts(flow: LocalFlow, briefs: list[dict[str, Any]], results: list[LocalAttempt], drafter: Drafter, count: int,
              max_attempts: int, seed: int, progress_path: Path, report_path: Path, started: float) -> None:
    for i, brief in enumerate(briefs):
        if sum(r.verdict == "ACCEPTED" for r in results) >= count:
            break
        t0 = time.monotonic()
        r = flow.attempt(brief, f"a{i + 1:02d}")
        r.stage_seconds["total"] = round(time.monotonic() - t0, 1)
        if r.verdict != "ACCEPTED":
            for attr, name in (("contract_dir", "contract"), ("package_dir", "package")):
                src = getattr(r, attr)
                if src and Path(src).exists() and not Path(src).is_relative_to(drafter.run_dir):
                    dest = drafter.run_dir / r.attempt_id / name
                    if dest.exists():
                        shutil.rmtree(dest)
                    shutil.move(src, dest)
                    setattr(r, attr, dest.as_posix())
        if r.task_id:
            flow.existing_ids.add(r.task_id)
        if r.verdict == "ACCEPTED":
            flow._existing = None  # the next ideas must not duplicate the task just accepted
        (drafter.run_dir / r.attempt_id / "attempt.json").write_text(
            json.dumps(asdict(r), indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8", newline="\n")
        results.append(r)
        append_progress(progress_path, r, drafter.run_id)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(report_markdown(results, drafter, round(time.monotonic() - started, 1), count,
                                               max_attempts, seed), encoding="utf-8", newline="\n")
