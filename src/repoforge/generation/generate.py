"""``repoforge factory generate``: plan, draft, check, build and validate until enough tasks are accepted.

Stops after ``count`` ACCEPTED tasks or ``max_attempts`` attempts, whichever comes first. The plan
for all attempts is made up front from the seed (so it is reproducible), and attempts run in order.
Accepted contracts stay in ``contracts/<adapter>/generated/`` and their packages in
``tasks/generated/``. A rejected attempt's contract and package (if it got that far) are moved into
its draft directory, next to its call records and ``attempt.json``.
"""

from __future__ import annotations

import json
import shutil
import time
import tomllib
from collections import Counter
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from repoforge.adapters import get_adapter
from repoforge.contracts.models import RepoRef
from repoforge.drafting.chain import Drafter
from repoforge.generation import planner
from repoforge.generation.pipeline import AttemptResult, Generator
from repoforge.packaging.factory import find_contracts


def existing_contracts(roots: list[Path]) -> tuple[list[dict[str, list[Any]]], list[dict[str, Any]], set[str]]:
    covered, listing, ids = [], [], set()
    for root in roots:
        for d in find_contracts(root) if root.is_dir() else []:
            data = tomllib.loads((d / "contract.toml").read_text(encoding="utf-8"))
            t = data["task"]
            v = t["variation"]
            covered.append(planner.contract_axes(t["type"], v["area"], v["rule_kinds"], v["api_surface"]))
            listing.append({"id": t["id"], "title": t["title"], "type": t["type"], "area": v["area"]})
            ids.add(t["id"])
    return covered, listing, ids


def attempt_backend(r: AttemptResult) -> str:
    used = sorted({c["backend"] for c in r.calls if c["status"] == "ok"})
    return used[0] if len(used) == 1 else ("+".join(used) if used else "none")


def run_generate(*, adapter_name: str, repo: RepoRef, clone: Path, study: dict[str, Any], drafter: Drafter,
                 count: int, max_attempts: int, seed: int, contracts_root: Path, tasks_out: Path, evidence: Path,
                 data_dir: Path, report_path: Path, task_types: tuple[str, ...] = ("feature", "change"),
                 validate: bool = True, best_of: int = 1, sample_temperature: float = 0.7,
                 plan_from: Path | None = None) -> list[AttemptResult]:
    adapter = get_adapter(adapter_name)
    generated = contracts_root / "generated"
    generated.mkdir(parents=True, exist_ok=True)
    covered, listing, ids = existing_contracts([contracts_root])
    areas = {a: list(f) for a, f in adapter.areas.items()}
    if plan_from is not None:
        # the exact briefs of an earlier run, for a before/after comparison on the same cells
        briefs = json.loads(Path(plan_from).read_text(encoding="utf-8"))[:max_attempts]
    else:
        briefs = planner.plan(max_attempts, seed=seed, areas=areas, covered=covered, existing=listing,
                              task_types=task_types)
    (drafter.run_dir / "plan.json").write_text(json.dumps(briefs, indent=2, sort_keys=True) + "\n",
                                               encoding="utf-8", newline="\n")
    gen = Generator(adapter=adapter, repo=repo, clone=clone, study=study, drafter=drafter,
                    work=data_dir / "generate" / drafter.run_id, contracts_out=generated, tasks_out=tasks_out,
                    evidence=evidence, data_dir=data_dir, existing_ids=ids, validate=validate, best_of=best_of,
                    sample_temperature=sample_temperature, contract_roots=[contracts_root])
    (drafter.run_dir / "settings.json").write_text(json.dumps(
        {"best_of": best_of, "best_of_roles": gen.best_of_roles, "sample_temperature": sample_temperature,
         "plan_from": Path(plan_from).as_posix() if plan_from else None}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    started = time.monotonic()
    results: list[AttemptResult] = []
    for i, brief in enumerate(briefs):
        if sum(r.verdict == "ACCEPTED" for r in results) >= count:
            break
        t0 = time.monotonic()
        r = gen.attempt(brief, f"a{i + 1:02d}")
        r.stage_seconds["total"] = round(time.monotonic() - t0, 1)
        if r.verdict != "ACCEPTED":
            _park(r, drafter.run_dir / r.attempt_id)
        elif r.task_id:
            gen.existing_ids.add(r.task_id)
        if r.task_id:
            gen.existing_ids.add(r.task_id)
        (drafter.run_dir / r.attempt_id / "attempt.json").write_text(
            json.dumps(asdict(r), indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8", newline="\n")
        results.append(r)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(report_markdown(results, drafter, round(time.monotonic() - started, 1), count,
                                               max_attempts, seed, best_of=gen.best_of_roles), encoding="utf-8", newline="\n")
    return results


def _park(r: AttemptResult, adir: Path) -> None:
    """Move a rejected attempt's contract and package out of the accepted locations."""
    for attr, name in (("contract_dir", "contract"), ("package_dir", "package")):
        src = getattr(r, attr)
        if src and Path(src).exists():
            dest = adir / name
            if dest.exists():
                shutil.rmtree(dest)
            shutil.move(src, dest)
            setattr(r, attr, dest.as_posix())


def _money(x: float) -> str:
    return f"${x:.4f}"


def report_markdown(results: list[AttemptResult], drafter: Drafter, total_s: float, count: int, max_attempts: int,
                    seed: int, best_of: dict[str, int] | int = 1) -> str:
    accepted = [r for r in results if r.verdict == "ACCEPTED"]
    cost = sum(r.cost_usd for r in results)
    lines = [
        f"# Factory generate report ({datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')})", "",
        f"Run `{drafter.run_id}`, chain `{','.join(drafter.chain_names)}`, seed {seed}, target {count} accepted in at "
        f"most {max_attempts} attempts. Candidates per first draft: "
        f"{', '.join(f'{r} {n}' for r, n in best_of.items()) if isinstance(best_of, dict) else best_of}.", "",
        f"**{len(accepted)} of {len(results)} attempts ACCEPTED** "
        f"(acceptance rate {len(accepted) / len(results):.0%}). Total wall time {total_s / 60:.1f} min; paid model "
        f"cost {_money(cost)}." if results else "No attempts.", "",
        "Every verdict below is the unchanged Step 2 validator's (Harbor oracle, nop, drafted wrong patches, oracle "
        "repeat). Models only drafted.", "",
        "| Attempt | Planned cell (type / area / rule kind / surface / rules) | Task | Verdict | Stage | Repairs "
        "| Weak-test feedback | Wrong caught / drafted | Calls (ok / all) | Backend | Cost | Draft min | Local min "
        "| Build min | Validate min | Total min |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        c = r.brief["cell"]
        s = r.stage_seconds
        draft_s = sum(s.get(k, 0.0) for k in ("spec", "tests", "implement", "adversary"))
        ok = sum(1 for x in r.calls if x["status"] == "ok")
        rep = ", ".join(f"{k} {v}" for k, v in sorted(r.repairs.items())) or "0"
        lines.append(
            f"| {r.attempt_id} | {c['task_type']} / {c['area']} / {c['rule_kind']} / {c['api_surface']} / "
            f"{c['rule_count']} | `{r.task_id or '-'}` | **{r.verdict}** | {r.stage} | {rep} | "
            f"{', '.join(r.weak_test_feedback) or '-'} | {r.wrong_caught} / {r.wrong_drafted} | {ok} / {len(r.calls)} "
            f"| {attempt_backend(r)} | {_money(r.cost_usd)} | {draft_s / 60:.1f} | {s.get('local_runs', 0) / 60:.1f} | "
            f"{s.get('build', 0) / 60:.1f} | {s.get('validate', 0) / 60:.1f} | {s.get('total', 0) / 60:.1f} |")

    lines += ["", "## Totals", ""]
    minutes = sum(r.stage_seconds.get("total", 0.0) for r in results) / 60
    lines += [
        f"- Acceptance: {len(accepted)}/{len(results)}.",
        f"- Cost per accepted task: {_money(cost / len(accepted)) if accepted else 'n/a (none accepted)'} "
        f"(paid spend {_money(cost)} in total; Ollama calls cost $0; claude-cli runs on the subscription, notional "
        f"cost {_money(sum(c.get('notional_cost_usd') or 0 for r in results for c in r.calls))}, not spend).",
        f"- Minutes per accepted task: {minutes / len(accepted):.1f}" if accepted else
        f"- Minutes per accepted task: n/a ({minutes:.1f} min spent)",
    ]
    all_calls = [c for r in results for c in r.calls]
    fb = [c for c in all_calls if c.get("fallback")]
    reasons = Counter((c.get("fallback_reason") or "").split(";")[0] for c in fb)
    lines.append(f"- Fallback calls: {len(fb)}" + (": " + "; ".join(f"{k} (x{v})" for k, v in reasons.items()) if fb else "."))
    lines += ["", "### Per backend", "",
              "| Backend | Attempts drafted | Accepted | Calls ok / all | Tokens in / out | Cost | Call minutes |",
              "|---|---|---|---|---|---|---|"]
    by_attempt = Counter(attempt_backend(r) for r in results)
    acc_by = Counter(attempt_backend(r) for r in accepted)
    for b in sorted({c["backend"] for c in all_calls} | set(by_attempt)):
        cs = [c for c in all_calls if c["backend"] == b]
        tin = sum(c.get("tokens_in") or 0 for c in cs)
        tout = sum(c.get("tokens_out") or 0 for c in cs)
        lines.append(f"| {b} | {by_attempt.get(b, 0)} | {acc_by.get(b, 0)} | "
                     f"{sum(1 for c in cs if c['status'] == 'ok')} / {len(cs)} | {tin} / {tout} | "
                     f"{_money(sum(c.get('cost_usd') or 0 for c in cs))} | "
                     f"{sum(c.get('seconds') or 0 for c in cs) / 60:.1f} |")
    lines += ["", "### Per role", "", *role_table_markdown({"this run": [asdict(r) for r in results]})]
    lines += ["", "## Reasons", ""]
    for r in results:
        if r.verdict != "ACCEPTED":
            lines.append(f"- **{r.attempt_id}** ({r.stage}): " + " | ".join(x[:600] for x in r.reasons[:4]))
        if r.wrong_dropped:
            lines.append(f"  - {r.attempt_id} wrong patches dropped: " + "; ".join(r.wrong_dropped)[:800])
        if r.upstream_later:
            lines.append(f"  - {r.attempt_id} upstream_later: {r.upstream_later}")
        if r.disputed_tests_removed:
            lines.append(f"  - {r.attempt_id} disputed tests removed (the independent reference failed them after "
                         f"both repairs): {', '.join(r.disputed_tests_removed)}")
        if r.auto_exports:
            lines.append(f"  - {r.attempt_id} exports added by code: {'; '.join(r.auto_exports)}")
    lines += ["", "## Where things are", ""]
    for r in results:
        lines.append(f"- {r.attempt_id}: drafts `{(drafter.run_dir / r.attempt_id).as_posix()}`, contract "
                     f"`{r.contract_dir or '-'}`, package `{r.package_dir or '-'}`, validation "
                     f"`{(r.validation or {}).get('evidence_dir', '-')}`")
    return "\n".join(lines) + "\n"


# --- per-role table (before/after comparisons) -----------------------------------------------

ROLES = ("spec", "tests", "implement", "adversary")
STAGES = ("spec", "tests", "implement", "local", "adversary", "weak-tests", "contract", "build", "validate")
_IMPL_LOCAL = ("reference patch does not apply", "the reference patch breaks", "the reference breaks",
               "reference fails its own tests")


def _passed(rec: dict[str, Any], role: str) -> bool:
    """Did the attempt get past the checks that judge this role's output? Same rule for old and new
    records (stage reached and the rejection reason), so runs before and after a change compare."""
    stage = rec.get("stage") or ""
    at = STAGES.index(stage) if stage in STAGES else len(STAGES)
    reason = " ".join(rec.get("reasons") or [])
    local_blames_impl = stage == "local" and any(k in reason for k in _IMPL_LOCAL)
    if role == "spec":
        return at > 0
    if role == "tests":
        return at > 1 and not (stage == "local" and not local_blames_impl)
    if role == "implement":
        return at > 2 and not local_blames_impl
    return at > STAGES.index("weak-tests") or rec.get("verdict") == "ACCEPTED"


def role_table(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for role in ROLES:
        reached = [r for r in records if any(c["role"] == role for c in r.get("calls") or [])]
        passed = [r for r in reached if _passed(r, role)]
        first_try = [r for r in passed if not (r.get("repairs") or {}).get(role)]
        cands = [c for r in reached for c in r.get("candidates") or [] if c["role"] == role]
        backends = sorted({c["backend"] for r in reached for c in r.get("calls") or []
                           if c["role"] == role and c["status"] == "ok"})
        rows.append({"role": role, "reached": len(reached), "passed": len(passed), "first_try": len(first_try),
                     "candidates": len(cands), "candidates_ok": sum(1 for c in cands if c["ok"]),
                     "accepted": sum(1 for r in reached if r.get("verdict") == "ACCEPTED"),
                     "calls": sum(1 for r in reached for c in r.get("calls") or [] if c["role"] == role),
                     "backends": "+".join(backends) or "-"})
    return rows


def _pct(a: int, b: int) -> str:
    return f"{a}/{b} ({a / b:.0%})" if b else "-"


def role_table_markdown(groups: dict[str, list[dict[str, Any]]]) -> list[str]:
    """``groups``: label -> attempt records (``attempt.json`` contents)."""
    lines = ["Local-check pass: the attempt got past the code checks that judge the role's output (spec: brief, "
             "novelty, leaks; tests: static checks and the nop run; implement: edits apply, the package imports, "
             "the reference passes its own tests and the repository suite; adversary: at least 2 wrong patches "
             "caught). Candidates: best-of-N drafts checked (passing all checks / drafted). ACCEPTED: the attempt's "
             "final verdict from Harbor validation.", "",
             "| Run | Role | Served by | Reached | Local-check pass | Pass without repair | Candidates ok / drafted "
             "| Calls | ACCEPTED |", "|---|---|---|---|---|---|---|---|---|"]
    for label, records in groups.items():
        for row in role_table(records):
            lines.append(f"| {label} | {row['role']} | {row['backends']} | {row['reached']} | "
                         f"{_pct(row['passed'], row['reached'])} | {_pct(row['first_try'], row['reached'])} | "
                         f"{_pct(row['candidates_ok'], row['candidates']) if row['candidates'] else 'n/a'} | "
                         f"{row['calls']} | {_pct(row['accepted'], row['reached'])} |")
    return lines


def load_attempts(run_dir: Path) -> list[dict[str, Any]]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(run_dir).glob("a[0-9]*/attempt.json"))]
