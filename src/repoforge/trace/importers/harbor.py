"""Harbor validation results (``validation.json`` written by ``repoforge task validate``) as ``validate`` steps."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from repoforge.trace.importers.common import Importer, try_json


def _run_reason(label: str, run: dict[str, Any]) -> tuple[str, str | None]:
    """(status, reason_code) for one Harbor run, from its label and reward alone."""
    reward = (run.get("reward") or {}).get("reward") if isinstance(run.get("reward"), dict) else run.get("reward")
    infra = run.get("infrastructure")
    if infra:
        return "error", "infra_error"
    lab = label.lower()
    if lab.startswith("oracle-repeat") or lab.startswith("repeat"):
        return ("pass", None) if reward == 1 else ("fail", "repeat_disagree")
    if lab.startswith("oracle"):
        return ("pass", None) if reward == 1 else ("fail", "harbor_oracle_fail")
    if lab.startswith("nop"):
        return ("pass", None) if reward == 0 else ("fail", "harbor_nop_pass")
    if lab.startswith("wrong"):
        return ("pass", None) if reward == 0 else ("fail", "wrong_patch_pass")
    if lab.startswith("baseline"):
        return ("pass", None) if not run.get("checks") else ("fail", "harbor_baseline_fail")
    return ("pass" if not run.get("checks") else "fail"), None


def import_validation(imp: Importer, unit_id: str | None, report: dict[str, Any], vdir: Path | None = None,
                      attempt: int | None = None) -> str:
    """One step per Harbor run plus a summary step. Returns the verdict."""
    verdict = report.get("verdict") or "?"
    summary = None
    if vdir is not None:
        summary = imp.art(vdir / "summary.md", "text") or imp.art(vdir / "validation.json", "json")
    for run in report.get("runs") or []:
        label = run.get("label") or "?"
        status, code = _run_reason(label, run)
        reward = run.get("reward")
        metrics = dict(reward) if isinstance(reward, dict) else {"reward": reward}
        for k in ("harbor_runtime", "wall_seconds", "verifier_seconds"):
            if run.get(k) is not None:
                metrics[k] = run[k]
        text = "; ".join(run.get("checks") or run.get("problems") or []) or None
        if status != "pass" and not text:
            text = f"{label}: reward {metrics.get('reward')}"
        imp.step(unit_id, "validate", status, substep=f"harbor:{label}", rung="harbor", reason_code=code,
                 reason_text=text, metrics=metrics, round=attempt,
                 duration_ms=int(run["wall_seconds"] * 1000) if isinstance(run.get("wall_seconds"), (int, float))
                 else None, expected=False)
    reasons = "; ".join(report.get("reasons") or [])[:2000] or None
    imp.step(unit_id, "validate", "pass" if verdict == "ACCEPTED" else "fail", substep="verdict", rung="harbor",
             reason_text=reasons if verdict != "ACCEPTED" else None, outputs=[summary],
             metrics={"verdict": verdict, "total_wall_seconds": report.get("total_wall_seconds"),
                      "validation_id": report.get("validation_id")}, round=attempt)
    return verdict


def validations_for(package: str, roots: list[Path]) -> list[tuple[Path, dict[str, Any]]]:
    """Every ``validation.json`` for ``package`` under the given validation roots, oldest first."""
    out = []
    for r in roots:
        d = r / package
        if not d.is_dir():
            continue
        for v in sorted(d.iterdir()):
            rep = try_json(v / "validation.json")
            if isinstance(rep, dict):
                out.append((v, rep))
    return out
