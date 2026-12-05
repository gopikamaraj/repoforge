"""Variety Stage 7 numbers: ``docs/research/variety/evidence/07-results.json`` and ``07-tables.md``.

    python scripts/research/var_results.py

Reads ``tasks/variety/set.json``, each task's ``validation.json``, the Lean report, and the before and after cards.
Writes tables only; the prose of ``VARIETY_RESULTS.md`` quotes them. One post-hoc measure is added and labelled so
(M2c: distances inside one repository), because the pre-registered pooled minimum is 0 for a reason the pooled number
hides; the pre-registered measures are reported unchanged beside it.
"""

from __future__ import annotations

import itertools
import json
import statistics
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EV = ROOT / "docs" / "research" / "variety" / "evidence"


def load(path: Path):  # noqa: ANN201
    return json.loads(path.read_text(encoding="utf-8"))


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a | b else 1.0


def dist_stats(cards: list[dict]) -> dict:
    ds = [(1 - jaccard(set(a["structure"]), set(b["structure"])), a["id"], b["id"])
          for a, b in itertools.combinations([c for c in cards if c.get("structure") is not None], 2)]
    if not ds:
        return {"pairs": 0}
    low = min(ds)
    return {"pairs": len(ds), "min": round(low[0], 3), "median": round(statistics.median(d for d, _, _ in ds), 3),
            "closest": [low[1], low[2]]}


def matrix(report: dict) -> dict:
    runs = report["runs"]
    wrong = [r for r in runs if r["label"].startswith("wrong")]
    oracle = [r for r in runs if r["agent"] == "oracle" and r["patch"] == "reference"]
    nop = [r for r in runs if r["agent"] == "nop"]
    return {"verdict": report["verdict"], "runs": len(runs),
            "oracle": [r["reward"]["reward"] for r in oracle], "nop": [r["reward"]["reward"] for r in nop],
            "wrong": {r["patch"]: r["reward"]["reward"] for r in wrong},
            "feature_tests": oracle[0]["reward"]["feature_total"], "behaviour": oracle[0].get("behaviour_total"),
            "guards": oracle[0].get("guards_total"), "regression": oracle[0]["reward"]["regression_passed"],
            "wall_minutes": round(report.get("total_wall_seconds", 0) / 60)}


def main() -> None:
    items = load(ROOT / "tasks" / "variety" / "set.json")
    after = load(EV / "05-variation-cards-after.json")
    before = load(EV / "01-variation-cards-before.json")
    lean = load(EV / "04-lean" / "certify.json")
    cards = {c["id"]: c for c in after["cards"]}
    rows, out = [], {"tasks": {}}
    for it in items:
        rep = load(ROOT / it["evidence"] / "validation.json")
        m = matrix(rep)
        c = cards[it["id"]]
        others = [1 - jaccard(set(c["structure"]), set(o["structure"])) for o in after["cards"]
                  if o["id"] != it["id"] and o["counted"] and o.get("structure") is not None and c.get("structure")]
        nearest = round(min(others), 3) if others else None
        key = it["task"]
        lrow = lean.get(key)
        status = ", ".join(f"{k} {v.get('status')}" + (f" {v['checked_by_kind']}" if v.get("checked_by_kind") else "")
                           for k, v in (lrow or {}).items() if isinstance(v, dict))
        if not status:
            status = ("certificate reused unchanged from the click task (reuse.json)" if it.get("shares_spec_with")
                      else "uncertified: the existing task has no certificate (reuse.json)")
        out["tasks"][it["id"]] = {**m, "tier": it["tier"], "nearest_ir_distance": nearest, "lean": status,
                                  "counted": it["counted"], "family": c["family"], "type": c["task_type"],
                                  "repo": c["repo"], "shares_spec_with": it.get("shares_spec_with")}
        wrong_ok = all(v == 0 for v in m["wrong"].values())
        rows.append(f"| `{it['id']}` | {c['repo']} {c['task_type']} | {c['family']} | {m['verdict']} | "
                    f"oracle {m['oracle']}, nop {m['nop']}, {len(m['wrong'])} wrong "
                    f"{'all 0' if wrong_ok else m['wrong']} | {m['feature_tests']} ({m['behaviour']} behaviour, "
                    f"{m['guards']} guards) | {it['tier']} | {status} | {nearest} | "
                    f"{it.get('shares_spec_with') or ''} |")
    click_after = [c for c in after["cards"] if c["counted"] and c["repo"] == "click"]
    out["distance"] = {
        "before_all": before["distance"]["all_pairs"], "after_all": after["distance"]["all_pairs"],
        "after_without_cross_repo_shared_spec": after["distance"]["without_cross_repo_shared_spec"],
        "M2c_post_hoc_click_only_after": dist_stats(click_after),
        "M2c_post_hoc_click_only_before": dist_stats([c for c in before["cards"] if c["counted"]
                                                      and c["repo"] == "click"])}

    def grid(cards_: list[dict]) -> Counter:
        return Counter((c["task_type"], c["repo"]) for c in cards_ if c["counted"])

    out["by_type_repo"] = {"before": {f"{k[1]} {k[0]}": v for k, v in sorted(grid(before["cards"]).items())},
                           "after": {f"{k[1]} {k[0]}": v for k, v in sorted(grid(after["cards"]).items())}}
    out["families"] = {"before": len({c["family"] for c in before["cards"] if c["counted"]}),
                       "after": len({c["family"] for c in after["cards"] if c["counted"]})}
    out["cells"] = {"before": len({(c["family"], c["task_type"], c["repo"]) for c in before["cards"] if c["counted"]}),
                    "after": len({(c["family"], c["task_type"], c["repo"]) for c in after["cards"] if c["counted"]})}
    bug_fams = sorted({t["family"] for t in out["tasks"].values() if t["type"] == "bugfix" and t["counted"]})
    out["targets"] = {
        "T1": {"bugfix_accepted_and_counted": sum(1 for t in out["tasks"].values() if t["type"] == "bugfix"
                                                  and t["counted"] and t["verdict"] == "ACCEPTED"),
               "families": bug_fams, "needed": "4 tasks, 3 families"},
        "T2a": {"zod_accepted": sum(1 for t in out["tasks"].values() if t["repo"] == "zod"
                                    and t["verdict"] == "ACCEPTED"), "needed": 2},
        "T2b": {"zod_tasks_sharing_spec_with_click": [k for k, t in out["tasks"].items() if t["shares_spec_with"]],
                "needed": 1}}
    (EV / "07-results.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    md = ["| Task | Repo, type | Family | Verdict | Harbor matrix | Feature tests | Tier | Lean | Nearest IR distance | Shares spec with |",
          "|---|---|---|---|---|---|---|---|---|---|", *rows, ""]
    (EV / "07-tables.md").write_text("\n".join(md), encoding="utf-8", newline="\n")
    print(json.dumps(out["targets"], indent=1))
    print(json.dumps(out["distance"], indent=1))
    print(out["by_type_repo"], out["families"], out["cells"])


if __name__ == "__main__":
    main()
