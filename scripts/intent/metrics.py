"""The pre-registered metrics (docs/research/intent/PREREG.md), computed from the committed run folders.

usage: metrics.py <out.json>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INTENT = ROOT / "docs" / "research" / "intent"
RUNS = ("eval-intent", "eval-enum", "eval-freeform", "eval-zod")
STEPS = ("candidates", "spec", "valid", "grounded", "novel", "distinct", "certified", "chosen", "coded",
         "distinct_code", "validated")


def read(path: Path):  # noqa: ANN201
    return json.loads(path.read_text(encoding="utf-8"))


def cell(record: dict) -> str:
    return f"{record['cell']['family']} x {record['cell']['interacting']}"


def main() -> None:
    out = {}
    for name in RUNS:
        run = INTENT / "runs" / name
        summary, records = read(run / "summary.json"), read(run / "intents.json")
        model = read(INTENT / "model" / summary["repo"] / "repo-model.json")
        counted = set(model["coverage"]["counted_cells"])
        families = {c.rsplit(" x ", 1)[0] for c in counted}
        by_pid = {r["pid"]: r for r in records}
        certified = [r for r in records if r["steps"].get("certified", {}).get("ok")]
        validated = [by_pid[v["pid"]] for v in summary["validated"]]
        row = {"funnel": {s: summary["counts"][s] for s in STEPS}, "stops": summary["stops"],
               "grounded_in_peer_evidence": summary["grounded_in_peer_evidence"]}
        for label, group in (("certified", certified), ("validated", validated)):
            new = sorted({cell(r) for r in group} - counted)
            distances = [r["steps"]["distinct"]["ir_distance_to_counted"] for r in group]
            row[label] = {"n": len(group), "cells": sorted({cell(r) for r in group}), "new_cells": new,
                          "new_families": sorted({c.rsplit(" x ", 1)[0] for c in new} - families),
                          "mean_ir_distance_to_counted": round(sum(distances) / len(distances), 3)
                          if distances else None}
        calls_log = run / "log" / "calls.jsonl"
        calls = [json.loads(x) for x in calls_log.read_text(encoding="utf-8").splitlines() if x.strip()] \
            if calls_log.is_file() else []
        seconds = round(sum(read(run / "stage-timings.json").values()))
        row["model_calls"] = len(calls)
        row["model_tokens_in_out"] = [sum(c["response"].get("tokens_in") or 0 for c in calls),
                                      sum(c["response"].get("tokens_out") or 0 for c in calls)]
        row["stage_seconds"] = seconds
        n = len(validated)
        row["calls_per_validated"] = round(len(calls) / n, 1) if n else None
        row["minutes_per_validated"] = round(seconds / 60 / n, 1) if n else None
        out[name] = row
    Path(sys.argv[1]).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
