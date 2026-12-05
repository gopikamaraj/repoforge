"""Phase 4 Stage 3 (E3): advisor-guided search alone on factory specs at the pin (click 8.5.1).

Acceptance here is the oracle's (the spec's interpreter-derived tests); Stage 4 runs the full ladder through
pipeline.py --advisor and the Harbor matrix.

Usage: python scripts/research/p4_factory.py <dev|heldout> <model|heuristic|random> [id ...] [--stage 03]
Writes docs/research/phase4/evidence/<stage>/<ranker>/E3-<id>.json (+ .diff) and <stage>/<ranker>-E3-<split>.json.
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from repoforge.advisor.controller import Budget  # noqa: E402
from repoforge.advisor.rankers import AdvisorClient, HeuristicRanker, ModelRanker, RandomRanker  # noqa: E402
from repoforge.ir import load_feature  # noqa: E402
from repoforge.synth.compile import compile_feature  # noqa: E402
from repoforge.synth.model import SEED  # noqa: E402

EV = ROOT / "docs" / "research" / "phase4" / "evidence"
PIN = ROOT / "workspace" / "click-pin"
SCRATCH = ROOT / "workspace" / "click-synth"


def opt(argv: list[str], name: str, default: str) -> str:
    return argv[argv.index(name) + 1] if name in argv else default


def main(argv: list[str]) -> int:
    import subprocess

    split, rname = argv[0], argv[1]
    stage = opt(argv, "--stage", "03")
    ids = [a for i, a in enumerate(argv[2:], 2) if not a.startswith("--")
           and argv[i - 1] not in ("--stage", "--calls", "--env-file", "--model-name")]
    sets = json.loads((ROOT / "docs" / "research" / "phase4" / "sets.json").read_text(encoding="utf-8"))["sets"]
    out_dir = EV / stage / rname
    out_dir.mkdir(parents=True, exist_ok=True)
    client = None
    if rname == "model":
        client = AdvisorClient(opt(argv, "--env-file", None),
                               ROOT / "workspace" / "p4-drafts", ROOT / "runs" / "model" / "phase4" / stage / "model-calls.jsonl",
                               budget=int(opt(argv, "--calls", "1000")), lock=ROOT / "workspace" / "p4-model.lock")
    pin = subprocess.run(["git", "-C", str(PIN), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    rows = []
    for item_id in ids or sets["E3"][split]:
        item = sets["E3"]["items"][item_id]
        f = load_feature(ROOT / item["spec"])
        seed = SEED ^ int(hashlib.sha1(item_id.encode()).hexdigest()[:8], 16)
        ranker = (ModelRanker(client) if rname == "model" else RandomRanker(seed) if rname == "random"
                  else HeuristicRanker())
        t0 = time.monotonic()
        res = compile_feature(f, PIN, SCRATCH, ladder=("advisor",),
                              llm_opts={"ranker": ranker, "budget": Budget(compiles=25, questions=12),
                                        "context": {"spec": item["spec"], "commit": pin, "parent": pin}})
        adv = res.advisor or {}
        row = {"id": item_id, "set": "E3", "ranker": rname, "accepted": res.patch is not None,
               **{k: adv.get(k) for k in ("compiles", "questions", "invalid", "cap_hits", "calls", "tokens_in",
                                         "tokens_out", "model_seconds", "stopped", "winner", "patch_sha256",
                                         "candidates", "sites", "failing_public")},
               "seconds": round(time.monotonic() - t0, 1), "baseline": item.get("baseline")}
        (out_dir / f"E3-{item_id}.json").write_text(json.dumps({"row": row, "advisor": adv}, indent=1, default=str)
                                                    + "\n", encoding="utf-8", newline="\n")
        if res.patch:
            (out_dir / f"E3-{item_id}.diff").write_text(res.patch, encoding="utf-8", newline="\n")
        rows.append(row)
        print(json.dumps({k: row[k] for k in ("id", "accepted", "compiles", "questions", "invalid", "calls",
                                              "seconds", "stopped")}), flush=True)
    sp = EV / stage / f"{rname}-E3-{split}.json"
    prev = json.loads(sp.read_text(encoding="utf-8"))["rows"] if sp.is_file() and ids else []
    rows = [x for x in prev if x["id"] not in {y["id"] for y in rows}] + rows
    summ = {"set": "E3", "split": split, "ranker": rname, "items": len(rows), "accepted": sum(x["accepted"] for x in rows)}
    sp.write_text(json.dumps({"summary": summ, "rows": rows}, indent=1, default=str) + "\n", encoding="utf-8",
                  newline="\n")
    print(json.dumps(summ))
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script

    raise SystemExit(run_script(__file__, main))
