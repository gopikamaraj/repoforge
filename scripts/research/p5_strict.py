"""Phase 5 Stage 3: the strict gate on Phase 4's two oracle-accepted, replay-rejected patches (3d029e03, bb7be1f6).

For each item: the Phase 4 run's accepted candidate is rebuilt from its decision log at the parent checkout (code
only: the regenerated candidate list and the recorded winner id), then checked by ``advisor.gate.StrictGate`` with
the commit's fail-to-pass tests (from the commit's changed test files) and the guard modules of the files it changes.
Control: the upstream fix itself (the commit's source files) goes through the same gate, which must pass it.

Usage: python scripts/research/p5_strict.py <out.json>
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from repoforge.adapters.click_bindings import advisor as A
from repoforge.advisor.gate import StrictGate
from repoforge.advisor.run import generate
from repoforge.advisor.templates import materialize
from repoforge.ir import load_feature
from repoforge.synth import replay as R

ROOT = Path(__file__).resolve().parents[2]
ITEMS = {"3d029e03": "docs/research/phase4/evidence/03/model/E1-3d029e03.json",
         "bb7be1f6": "docs/research/phase4/evidence/05/model/E1-bb7be1f6.json"}


def main() -> None:
    out: dict = {}
    for item, rec_path in ITEMS.items():
        t0 = time.monotonic()
        rec = json.loads((ROOT / rec_path).read_text(encoding="utf-8"))["replay"]
        f = load_feature(Path(rec["spec"]))
        c, p = rec["commit"], rec["parent"]
        co = R.checkout(p)
        changed = R.changed_test_files(p, c)
        overlay = {x: R.file_at(c, x) for x in changed}
        f2p = rec["upstream"]["fail_to_pass"]
        winner = rec["complete"]["compile"]["advisor"]["winner"]
        index, sites, cands = generate(f, co, A)
        cand = next((x for x in cands if x.id == winner["id"]), None)
        row: dict = {"commit": c, "parent": p, "f2p": f2p, "phase4_winner": winner["id"],
                     "phase4_replay": rec["complete"].get("reason"),
                     "phase4_regressions": len(rec["complete"].get("parent_suite", {}).get("regressions", []))}
        gate = StrictGate(co, A.guard_modules, f2p=f2p, overlay=overlay)
        try:
            if cand is None or materialize(index, cand) is None:
                row["candidate"] = "not regenerated"
            else:
                ok, why = gate(cand.files())
                row["candidate"] = {"gate_ok": ok, "why": why, "log": gate.log[-1]}
            up_paths = [x for x in R.git("diff", "--name-only", p, c, "--", "src/").splitlines() if x.endswith(".py")]
            up_files = {x: R.file_at(c, x).decode("utf-8") for x in up_paths}
            ok_u, why_u = gate(up_files)
            row["upstream_fix_control"] = {"gate_ok": ok_u, "why": why_u, "files": up_paths, "log": gate.log[-1]}
        finally:
            gate.close()
        row["seconds"] = round(time.monotonic() - t0, 1)
        out[item] = row
        print(item, "candidate:", (row["candidate"] if isinstance(row["candidate"], str) else
                                   ("REJECTED" if not row["candidate"]["gate_ok"] else "passed") + " "
                                   + row["candidate"]["why"][:160]),
              "| upstream fix:", "passed" if row["upstream_fix_control"]["gate_ok"] else
              "REJECTED " + row["upstream_fix_control"]["why"][:160], flush=True)
    Path(sys.argv[1]).parent.mkdir(parents=True, exist_ok=True)
    Path(sys.argv[1]).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
