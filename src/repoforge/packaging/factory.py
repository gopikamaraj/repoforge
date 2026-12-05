"""``repoforge factory run``: build and validate every contract in a directory, then write one report."""

from __future__ import annotations

import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from repoforge.contracts.loader import CONTRACT_FILE
from repoforge.core.exceptions import RepoForgeError
from repoforge.packaging.builder import build_package
from repoforge.packaging.render import FACTORY_VERSION
from repoforge.packaging.validate import describe_split, validate_package


def find_contracts(root: Path) -> list[Path]:
    return sorted(p.parent for p in root.rglob(CONTRACT_FILE))


def run_factory(contracts: Path, out: Path, evidence: Path, data_dir: Path, report_path: Path,
                *, clone: Path | None = None) -> list[dict[str, Any]]:
    started = time.monotonic()
    rows: list[dict[str, Any]] = []
    for contract_dir in find_contracts(contracts):
        row: dict[str, Any] = {"contract": contract_dir.as_posix()}
        t0 = time.monotonic()
        try:
            built = build_package(contract_dir, out, data_dir, clone=clone)
            row["package"] = built.package_dir.as_posix()
            row["build_seconds"] = round(time.monotonic() - t0, 1)
            rec = built.record
            cal = rec["calibration"]
            row["prior"] = rec["public_prior_attempt"]["kind"]
            row["guard_note"] = rec.get("guard_note")
            row["wrong_patches"] = rec["wrong_patches"]
            repro = cal.get("reproduction")
            row["repro"] = (f"exit {repro['at_pin']['exit_code']} -> {repro['with_reference']['exit_code']}"
                            if repro else "-")
            t1 = time.monotonic()
            report = validate_package(built.package_dir, evidence, data_dir)
            row["validate_seconds"] = round(time.monotonic() - t1, 1)
            row.update(verdict=report["verdict"], reasons=report["reasons"], runs=report["runs"],
                       evidence=report["evidence_dir"], task_type=report["task_type"])
        except RepoForgeError as exc:
            row.update(verdict="BUILD_FAILED" if "build_seconds" not in row else "UNVERIFIED",
                       reasons=[f"{exc.code}: {exc.message}"], runs=[])
        row["total_seconds"] = round(time.monotonic() - t0, 1)
        rows.append(row)
    total = round(time.monotonic() - started, 1)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(_markdown(rows, total), encoding="utf-8", newline="\n")
    return rows


def _run(runs: list[dict[str, Any]], label: str) -> dict[str, Any] | None:
    return next((r for r in runs if r["label"] == label), None)


def _cell(run: dict[str, Any] | None) -> str:
    """Reward plus the behaviour/guard split, e.g. '0 (behaviour 0/6 pass, guards 7/7 pass)'."""
    if run is None:
        return "-"
    reward = run["reward"].get("reward", "-")
    return f"{reward} ({describe_split(run)})" if "behaviour_total" in run else str(reward)


def _markdown(rows: list[dict[str, Any]], total: float) -> str:
    lines = [
        f"# Factory report ({FACTORY_VERSION}, {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')})", "",
        f"{len(rows)} contract(s), {sum(r['verdict'] == 'ACCEPTED' for r in rows)} accepted, "
        f"total wall time {total} s ({total / 60:.1f} min).", "",
        "Feature tests are split into **behaviour** tests (must fail without the change) and **guard** tests "
        "(already pass at the pin; must pass with and without the change). The validator enforces both "
        "groups in the oracle and nop runs, not only the reward.", "",
        "| Contract | Type | Prior attempt | Verdict | Oracle | Nop | Wrong patches (derived from public PRs) "
        "| Wrong-patch rewards | Oracle repeat | Repro pin -> ref | Build s | Validate s | Total s |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        runs = r.get("runs", [])
        wrong = r.get("wrong_patches") or []
        derived = sum(1 for w in wrong if w["label"] != "authored")
        rewards = ",".join(str(x["reward"].get("reward", "-")) for x in runs if x["label"].startswith("wrong-")) or "-"
        lines.append(
            f"| `{Path(r['contract']).name}` | {r.get('task_type', '-')} | {r.get('prior', '-')} | **{r['verdict']}** "
            f"| {_cell(_run(runs, 'oracle'))} | {_cell(_run(runs, 'nop'))} "
            f"| {len(wrong) if wrong else '-'} ({derived}) | {rewards} | {_cell(_run(runs, 'oracle-repeat'))} "
            f"| {r.get('repro', '-')} | {r.get('build_seconds', '-')} | {r.get('validate_seconds', '-')} "
            f"| {r.get('total_seconds', '-')} |")
    lines += ["", "## What the guard tests protect", ""]
    for r in rows:
        nop = _run(r.get("runs", []), "nop")
        n = nop["guards_total"] if nop and "guards_total" in nop else 0
        lines.append(f"- `{Path(r['contract']).name}` ({n} guards): "
                     f"{r.get('guard_note') or 'no guards; every feature test needs the change.'}")
    lines += ["", "## Wrong patches", ""]
    for r in rows:
        for w in r.get("wrong_patches") or []:
            lines.append(f"- `{Path(r['contract']).name}` / `{w['id']}` ({w['label']}): {w['breaks']}")
    lines += ["", "## Evidence", "", *[f"- `{Path(r['contract']).name}`: `{r.get('evidence', '-')}`" for r in rows]]
    problems = [(r["contract"], x) for r in rows for x in r.get("reasons", [])]
    if problems:
        lines += ["", "## Reasons", *[f"- `{Path(c).name}`: {x}" for c, x in problems]]
    return "\n".join(lines) + "\n"
