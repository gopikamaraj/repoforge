"""Phase 2: the numbers of one blind batch (Stages 3, 6, 8).

Usage: python scripts/research/p2_batch_report.py <evidence-dir> <batch-name>

Reads <evidence-dir>/meta.json (written by this session before the first round, from the messages only):
  {"commits": {"<sha8>": {"spec": "<path or null>", "in_family_by_message": bool, "not_written": "<reason>"}},
   "classes": {"<sha8>": {"class": "...", "in_family_after_opening": bool, "note": "..."}}}   # classes: after opening
and the replay records of each round (<evidence-dir>/{first,repair1,repair2}/<sha8>.json).
A commit with no spec counts as not encodable in every round (its first-attempt and repaired verdict is "no spec").
The repaired verdict is the last round's verdict for that commit (a commit not re-run keeps its earlier verdict).
Behaviour-preserving commits (empty upstream fail-to-pass set and spec not faithful because nothing fails at P) are
reported, not silently dropped; the denominator excludes them only if the record says so.
Writes <evidence-dir>/summary.json and prints a markdown table.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def verdict(path: Path) -> tuple[str, str]:
    if not path.is_file():
        return "", ""
    r = json.loads(path.read_text(encoding="utf-8"))
    reason = (r.get("complete") or {}).get("reason", "")
    if r["verdict"] == "not-yet" and r.get("lint"):
        reason = "platform-lint"
    return r["verdict"], reason


def main(argv: list[str]) -> int:
    ev, name = Path(argv[0]), argv[1]
    meta = json.loads((ev / "meta.json").read_text(encoding="utf-8"))
    rows = []
    for sha, m in meta["commits"].items():
        rounds = {}
        for rnd in ("first", "repair1", "repair2"):
            v, why = verdict(ev / rnd / f"{sha}.json")
            if v:
                rounds[rnd] = (v, why)
        first = rounds.get("first", ("no spec", m.get("not_written", "")))
        last = rounds[[r for r in ("first", "repair1", "repair2") if r in rounds][-1]] if rounds else first
        cl = meta.get("classes", {}).get(sha, {})
        rows.append({"sha": sha, "first": first, "repaired": last, "rounds": list(rounds),
                     "in_family_by_message": m.get("in_family_by_message", False),
                     "in_family_after_opening": cl.get("in_family_after_opening"),
                     "class": cl.get("class", ""), "note": cl.get("note", "")})
    n = len(rows)
    fam = [r for r in rows if r["in_family_by_message"]]
    fam_open = [r for r in rows if r["in_family_after_opening"]] if any(
        r["in_family_after_opening"] is not None for r in rows) else None

    def enc(rs: list, key: str) -> int:
        return sum(r[key][0] == "encodable" for r in rs)
    summary = {
        "batch": name, "commits": n,
        "first_attempt_encodable": enc(rows, "first"), "repaired_encodable": enc(rows, "repaired"),
        "in_family_by_message": len(fam), "in_family_first": enc(fam, "first"), "in_family_repaired": enc(fam, "repaired"),
        "in_family_after_opening": None if fam_open is None else len(fam_open),
        "in_family_after_opening_repaired": None if fam_open is None else enc(fam_open, "repaired"),
        "classes": {}, "rows": rows,
    }
    for r in rows:
        if r["repaired"][0] != "encodable" and r["class"]:
            summary["classes"][r["class"]] = summary["classes"].get(r["class"], 0) + 1
    (ev / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"| commit | in family (message) | first attempt | repaired | rounds | class (after opening) |")
    print("|---|---|---|---|---|---|")
    for r in rows:
        f = r["first"][0] + (f" ({r['first'][1]})" if r["first"][1] and r["first"][0] != "encodable" else "")
        p = r["repaired"][0] + (f" ({r['repaired'][1]})" if r["repaired"][1] and r["repaired"][0] != "encodable" else "")
        print(f"| {r['sha']} | {'yes' if r['in_family_by_message'] else 'no'} | {f} | {p} | {', '.join(r['rounds']) or '-'} "
              f"| {r['class']} |")
    print()
    print(f"overall: first-attempt {summary['first_attempt_encodable']}/{n}, repaired {summary['repaired_encodable']}/{n}; "
          f"in-family (by message): first {summary['in_family_first']}/{len(fam)}, repaired "
          f"{summary['in_family_repaired']}/{len(fam)}")
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
