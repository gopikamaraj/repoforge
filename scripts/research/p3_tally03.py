"""Phase 3 Stage 3: tally the model-written mutant patches against the deterministic ones.

  python scripts/research/p3_tally03.py docs/research/phase3/evidence/03/tasks [more dirs] > out.json

Reads every <task>/<mutant>.json record written by p3_mutants.py and prints the counts as JSON (per task and
overall): model accepted, deterministic compiled/accepted, agreement, rounds, calls, tokens, round outcomes.
"""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path


def tally(dirs: list[Path]) -> dict:
    per: dict[str, dict] = {}
    outcomes: collections.Counter = collections.Counter()
    rounds_acc: collections.Counter = collections.Counter()
    tot = collections.Counter()
    for root in dirs:
        for task in sorted(p for p in root.iterdir() if p.is_dir()):
            t = per.setdefault(task.name, collections.Counter())
            for f in sorted(task.glob("*.json")):
                r = json.loads(f.read_text(encoding="utf-8"))
                if r.get("mutant") is None:
                    continue
                m, d = r["model"], r["deterministic"]
                c = collections.Counter(
                    mutants=1, model_accepted=int(bool(m["accepted"])), calls=m["calls"] or 0,
                    tokens_in=m["tokens_in"] or 0, tokens_out=m["tokens_out"] or 0,
                    det_compiled=int(bool(d.get("compiled"))), det_accepted=int(bool(d.get("accepted"))),
                    either_accepted=int(bool(m["accepted"] or d.get("accepted"))),
                    both_accepted=int(bool(m["accepted"] and d.get("accepted"))),
                    model_only=int(bool(m["accepted"] and not d.get("accepted"))),
                    det_only=int(bool(d.get("accepted") and not m["accepted"])),
                    identical_patch=int(bool((r.get("agreement") or {}).get("identical_patch"))),
                    model_passes_mutant_but_not_failing_original=int(
                        bool(m.get("passes_mutant_tests") and not m.get("fails_original"))))
                t.update(c)
                tot.update(c)
                for x in m["log"]:
                    outcomes[x["outcome"]] += 1
                    if x.get("cut_at_output_cap"):
                        outcomes["(of those: cut at the output cap)"] += 1
                if m["accepted"]:
                    rounds_acc[m["rounds"]] += 1
    return {"per_task": {k: dict(v) for k, v in per.items()}, "total": dict(tot),
            "round_outcomes": dict(outcomes), "rounds_when_accepted": dict(sorted(rounds_acc.items()))}


def main(argv: list[str]) -> int:
    print(json.dumps(tally([Path(a) for a in argv]), indent=1))
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
