"""v1.9 Stage 7: variety of the accepted v1.9 tasks against set A (tasks/) and set B (examples/factory-set/).

    python scripts/v19/stage7.py v19-e1-code v19-e5-code ... [--portfolio v19-mix-code v19-mix]   # -> docs/v19/STAGE7.md

``--portfolio``: runs made through the portfolio only (ready, Lean-certified specs, not built); shown apart.

Read from committed and run records only (no model, no Docker). One measure for every set, so the sets compare:
* family: ``packaging.cards.family_of`` on the IR spec (the family `repoforge variation cards` uses); set A's family is
  the one recorded in docs/v19/cards-v19.json (run scripts/v19/collect.py first);
* the factory cell: ``irloop.brief.cell_of`` (family x interacting rules), the grid the code chooser fills;
* distance: 1 - Jaccard of the IR operation elements (``cards.op_elements``). Set A's elements come from its cards
  with the contract's ``rule:`` entries left out, since set B and v1.9 specs have no contract rule list.
Descriptive only: the code-site gate that binds counting is unchanged.
"""

from __future__ import annotations

import itertools
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from repoforge.ir import load_feature  # noqa: E402
from repoforge.irloop import brief as BR  # noqa: E402
from repoforge.packaging.cards import family_of, op_elements  # noqa: E402

RUNS = ROOT / "docs" / "research" / "factory-set" / "runs"
SET_B = ROOT / "examples" / "factory-set"


def kinds(elements: set[str] | None) -> set[str]:
    """The operations with their grammar, predicate or function (``parse(value_map)``), without the plumbing that
    every spec shares (sources, precedence, error formatting)."""
    return {e for e in elements or () if not e.startswith(("read_source(", "resolve_precedence(", "format_error(",
                                                              "record_state("))}


def jdist(a: set[str], b: set[str]) -> float:
    return 1.0 - (len(a & b) / len(a | b) if a | b else 1.0)


def set_a() -> list[dict]:
    # the current set A (tasks/set.json, 18 click tasks since v1.6), carded by scripts/v19/collect.py; the older
    # docs/variation/cards.json predates v1.6 and still lists the removed tasks
    cards = json.loads((ROOT / "docs" / "v19" / "cards-v19.json").read_text(encoding="utf-8"))["cards"]
    out = []
    for c in cards:
        if not c.get("counted"):
            continue
        st = c.get("structure")
        out.append({"set": "A", "id": c["id"], "family": c["family"], "target": c["surface"],
                    "elements": None if st is None else {e for e in st if not e.startswith("rule:")}, "cell": None})
    return out


def set_b() -> list[dict]:
    out = []
    for it in json.loads((SET_B / "set.json").read_text(encoding="utf-8")):
        f = load_feature(ROOT / it["contract"] / "spec.ir.yaml")
        fam, n = BR.cell_of(f)
        out.append({"set": "B", "id": it["id"], "family": family_of(f), "target": "-", "elements": op_elements(f),
                    "cell": f"{fam} x {n}"})
    return out


def v19(runs: list[str]) -> list[dict]:
    out = []
    for run in runs:
        base = RUNS / run
        for path in sorted((base / "code").glob("*/build.json")):
            b = json.loads(path.read_text(encoding="utf-8"))
            if not b.get("accepted"):
                continue
            c = json.loads((base / "candidates" / f"{b['pid']}.json").read_text(encoding="utf-8"))
            f = load_feature(base / "specs" / f"{b['pid']}.ir.yaml")
            fam, n = BR.cell_of(f)
            out.append({"set": "v1.9", "id": b["task"], "run": run, "family": family_of(f), "target": c["target"],
                        "rules": c.get("rules") or [], "chooser": c.get("chooser"), "elements": op_elements(f),
                        "cell": f"{fam} x {n}", "gap": (c.get("gap") or {}).get("gap_id", "-")})
    return out


def summarise(pairs: list[tuple[dict, dict]]) -> str:
    ds = sorted((round(jdist(a["elements"], b["elements"]), 3), a["id"], b["id"]) for a, b in pairs)
    if not ds:
        return "| 0 | - | - | - |"
    return (f"| {len(ds)} | {ds[0][0]} | {statistics.median(d for d, _, _ in ds):.3f} | "
            f"`{ds[0][1]}` / `{ds[0][2]}` |")


def portfolio(run: str, old_cells: set[str]) -> list[str]:
    base = RUNS / run
    s = json.loads((base / "summary.json").read_text(encoding="utf-8"))
    ready = []
    for path in sorted((base / "candidates").glob("*.json")):
        c = json.loads(path.read_text(encoding="utf-8"))
        if c.get("status") != "ready":
            continue
        f = load_feature(base / "specs" / f"{c['pid']}.ir.yaml")
        fam, n = BR.cell_of(f)
        ready.append((c, f"{fam} x {n}"))
    cells = Counter(cell for _, cell in ready)
    out = [f"### `{run}` (chooser `{s['chooser']}`)", "",
           f"{s['candidates']} ideas, {s['ready']} ready and Lean-certified; rejected choices by gate "
           f"{json.dumps(s.get('stops') or {})}. Not built (BLOCKERS B8).", "",
           f"- attach points: {dict(sorted(Counter(c['target'] for c, _ in ready).items()))}",
           f"- rules used: {dict(sorted(Counter(r for c, _ in ready for r in c.get('rules') or []).items()))}",
           f"- factory cells: {len(cells)} ({sum(c not in old_cells for c in cells)} not filled by set B or the "
           f"accepted v1.9 tasks): {dict(sorted(cells.items()))}", ""]
    return out


def main(runs: list[str], ports: list[str]) -> None:
    a, b, new = set_a(), set_b(), v19(runs)
    fam_a, fam_b = {t["family"] for t in a}, {t["family"] for t in b}
    old_kinds = set().union(*(kinds(t["elements"]) for t in a + b))
    lines = ["# v1.9 Stage 7: variety and yield", "",
             f"Generated by `scripts/v19/stage7.py` from the accepted tasks of {', '.join(f'`{r}`' for r in runs)}. "
             "Do not edit. Descriptive only; the code-site gate that binds counting is unchanged.", "",
             f"- v1.9 accepted tasks: **{len(new)}**; set A counted: {len(a)}; set B: {len(b)}.",
             f"- v1.9 tasks in a family that neither set A nor set B has: "
             f"**{sum(t['family'] not in fam_a | fam_b for t in new)}** "
             f"(families: {', '.join(sorted({t['family'] for t in new} - fam_a - fam_b)) or 'none'}).",
             f"- v1.9 tasks using an operation (kind with its grammar, predicate or function) that no set A or set B spec has: "
             f"**{sum(bool(kinds(t['elements']) - old_kinds) for t in new)}** (operations: "
             f"{', '.join(sorted(set().union(*(kinds(t['elements']) for t in new)) - old_kinds)) or 'none'}). "
             "The card family above has no entry for these operations, so it files each such task under its other "
             "operations; both measures are shown.",
             f"- v1.9 tasks in a factory cell (family x interacting rules) that set B did not fill: "
             f"**{sum(t['cell'] not in {x['cell'] for x in b} for t in new)}**.", "",
             "## Accepted v1.9 tasks", "",
             "| task | run | chooser | attach point | rules | family | new operation | factory cell | gap |",
             "|---|---|---|---|---|---|---|---|---|"]
    lines += [f"| `{t['id']}` | {t['run']} | {t['chooser']} | {t['target']} | {', '.join(t['rules'])} | {t['family']} "
              f"| {', '.join(sorted(kinds(t['elements']) - old_kinds)) or '-'} | {t['cell']} | `{t['gap']}` |" for t in new]
    lines += ["", "## Accepted per family", "", "| family | set A | set B | v1.9 | before (A+B) | after |",
              "|---|---|---|---|---|---|"]
    ca, cb, cn = Counter(t["family"] for t in a), Counter(t["family"] for t in b), Counter(t["family"] for t in new)
    for fam in sorted(set(ca) | set(cb) | set(cn)):
        lines.append(f"| {fam} | {ca[fam]} | {cb[fam]} | {cn[fam]} | {ca[fam] + cb[fam]} | "
                     f"{ca[fam] + cb[fam] + cn[fam]} |")
    lines += ["", f"Families before: {len(set(ca) | set(cb))}; after: {len(set(ca) | set(cb) | set(cn))}.", "",
              "## Accepted per attach point (v1.9)", "", "| attach point | tasks |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in sorted(Counter(t["target"] for t in new).items())]
    lines += ["", "## Coverage grid: factory cells (family x interacting rules), set B before, with v1.9 after", "",
              "| cell | set B | v1.9 | after |", "|---|---|---|---|"]
    gb, gn = Counter(t["cell"] for t in b), Counter(t["cell"] for t in new)
    for cell in sorted(set(gb) | set(gn)):
        lines.append(f"| {cell} | {gb[cell]} | {gn[cell]} | {gb[cell] + gn[cell]} |")
    lines += ["", f"Cells before: {len(gb)}; after: {len(set(gb) | set(gn))}.", "",
              "## Pairwise distances (1 - Jaccard of IR operation elements)", "",
              "| pairs | number | minimum | median | closest pair |", "|---|---|---|---|---|"]
    ia = [t for t in a if t["elements"] is not None]
    lines.append("| v1.9 with v1.9 " + summarise(list(itertools.combinations(new, 2))))
    lines.append("| v1.9 with set A " + summarise([(x, y) for x in new for y in ia]))
    lines.append("| v1.9 with set B " + summarise([(x, y) for x in new for y in b]))
    lines.append("| set B with set B (for scale) " + summarise(list(itertools.combinations(b, 2))))
    lines += ["", f"Set A tasks without an IR spec are left out of the distance ({len(a) - len(ia)}).", ""]
    if ports:
        lines += ["## Mix runs made through the portfolio (ready specs, not built)", ""]
        for run in ports:
            lines += portfolio(run, set(gb) | set(gn))
    out = ROOT / "docs" / "v19" / "STAGE7.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(new)} accepted v1.9 tasks -> {out.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    args = sys.argv[1:]
    cut = args.index("--portfolio") if "--portfolio" in args else len(args)
    main(args[:cut], args[cut + 1:])
