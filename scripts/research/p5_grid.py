"""Phase 5 Stage 4: the planner's coverage grid for the new tasks (``repoforge.generation.planner``).

Coverage is counted from every existing contract's ``[task.variation]`` axes (task type, area, rule kinds, API surface,
rule count = number of rule kinds, capped at 3), as the planner counts it. For each new contract, every cell it
occupies (one per rule kind) is reported with the number of existing contracts in exactly that cell and the planner's
score (lower = less covered). A new task fills an empty cell when one of its cells has no existing contract.

Usage: python scripts/research/p5_grid.py <out.md> <new contract dir> [...]
"""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path

from repoforge.generation.planner import Cell, contract_axes, score

ROOT = Path(__file__).resolve().parents[2]
BASES = ("contracts/click", "contracts/research-ir", "contracts/click/generated")


def axes(cdir: Path) -> dict:
    t = tomllib.loads((cdir / "contract.toml").read_text(encoding="utf-8"))["task"]
    v = t["variation"]
    return contract_axes(t["type"], v["area"], list(v["rule_kinds"]), v["api_surface"])


def main() -> None:
    new = [Path(x) for x in sys.argv[2:]]
    new_names = {p.name for p in new}
    existing = [d for b in BASES for d in sorted((ROOT / b).iterdir())
                if (d / "contract.toml").is_file() and d.name not in new_names]
    covered = [axes(d) for d in existing]
    rows = ["| New task | Task type | Area | API surface | Rules | Rule kind | Existing contracts in this exact cell | "
            "Planner score |", "|---|---|---|---|---|---|---|---|"]
    for d in new:
        a = axes(d)
        for k in a["rule_kind"]:
            cell = Cell(a["task_type"][0], a["area"][0], k, a["api_surface"][0], a["rule_count"][0])
            exact = sum(1 for c in covered if c["task_type"] == [cell.task_type] and c["area"] == [cell.area]
                        and k in c["rule_kind"] and c["api_surface"] == [cell.api_surface]
                        and c["rule_count"] == [cell.rule_count])
            rows.append(f"| {d.name} | {cell.task_type} | {cell.area} | {cell.api_surface} | {cell.rule_count} | {k} | "
                        f"{exact}{' (empty)' if exact == 0 else ''} | {score(cell, covered)} |")
    text = (f"# Coverage grid cells of the new tasks\n\nExisting contracts counted: {len(existing)} "
            f"({', '.join(d.name for d in existing)}).\n\n" + "\n".join(rows) + "\n")
    Path(sys.argv[1]).write_text(text, encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()
