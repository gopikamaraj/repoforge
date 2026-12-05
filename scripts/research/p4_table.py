"""Phase 4: per-item tables from the advisor run records (Stage 3 dev, Stage 5 held-out).

Usage: python scripts/research/p4_table.py <stage> <E1|E2|E3|E4> [--rankers model,heuristic,random]
Prints a markdown table: one row per item, per ranker the verdict (E1/E2: the replay's; E3/E4: the oracle's),
compiles and questions, and the Phase 3 baseline; then totals per ranker.
"""

from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EV = ROOT / "docs" / "research" / "phase4" / "evidence"


def opt(argv: list[str], name: str, default: str) -> str:
    return argv[argv.index(name) + 1] if name in argv else default


def rows_of(stage: str, ranker: str, which: str) -> dict[str, dict]:
    out = {}
    for f in sorted(glob.glob(str(EV / stage / ranker / f"{which}-*.json"))):
        if f.endswith(".replay.json"):  # E4 decision-log replays sit beside the run records
            continue
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        r = d.get("row", d)
        key = r.get("id") or Path(f).stem[len(which) + 1:]
        out[key] = r
    return out


def ok(r: dict, which: str) -> bool:
    if which in ("E1", "E2"):
        return r.get("verdict") == "encodable"
    return bool(r.get("accepted"))


def base(r: dict, which: str) -> str:
    b = r.get("baseline") or {}
    if which in ("E1", "E2"):
        return f"{b.get('verdict', '?')} ({b.get('rung', '?')}, {b.get('calls', '?')} calls)"
    if which == "E3":
        return b.get("reference_rung") or b.get("phase3", "?")[:40]
    return f"det {b.get('det_compiled')}, accepted {b.get('accepted')}"


def main(argv: list[str]) -> int:
    stage, which = argv[0], argv[1]
    rankers = opt(argv, "--rankers", "model,heuristic,random").split(",")
    data = {r: rows_of(stage, r, which) for r in rankers}
    ids = sorted({i for d in data.values() for i in d})
    head = "| Item | " + " | ".join(rankers) + " | Phase 3 |"
    print(head)
    print("|" + "---|" * (len(rankers) + 2))
    for i in ids:
        cells = []
        for rk in rankers:
            r = data[rk].get(i)
            if r is None:
                cells.append("not run")
                continue
            mark = "**accepted**" if ok(r, which) else (r.get("verdict") or ("oracle-only" if r.get("oracle_accepted")
                                                                            else "no"))
            cells.append(f"{mark} · {r.get('compiles')}c/{r.get('questions')}q")
        any_r = next((data[rk][i] for rk in rankers if i in data[rk]), {})
        print(f"| {i} | " + " | ".join(cells) + f" | {base(any_r, which)} |")
    print()
    for rk in rankers:
        rs = list(data[rk].values())
        if not rs:
            continue
        acc = sum(ok(r, which) for r in rs)
        calls = sum(r.get("calls") or 0 for r in rs)
        inv = sum(r.get("invalid") or 0 for r in rs)
        qs = sum(r.get("questions") or 0 for r in rs)
        cap = sum(r.get("cap_hits") or 0 for r in rs)
        print(f"- {rk}: {acc}/{len(rs)} accepted; {qs} questions, {calls} model calls, {inv} invalid answers, "
              f"{cap} output-cap hits; {sum(r.get('compiles') or 0 for r in rs)} compiles")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
