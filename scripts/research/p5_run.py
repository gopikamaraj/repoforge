"""Phase 5 Stage 5: Phase 4's evaluation sets re-measured with the Phase 5 advisor (kinds that create code, stacking,
40 compiles, the strict gate in the loop), one ranker, full replay acceptance. A copy of ``p4_run.py`` (kept as it
was, so Phase 4 stays reproducible) with the Phase 5 budget, gate and evidence folder; the held-out sets were used
once in Phase 4, so their numbers here are "re-measured, not blind".

For each item the replay compiles the spec onto the commit's parent with the advisor alone (bindings off, as Phase 3's
model-only calibration) and accepts the patch only by the replay's checks (spec tests, upstream fail-to-pass, parent
suite without regressions; Docker). Records per item: verdict, compiles, questions, invalid answers, output-cap hits,
tokens, time, and the Phase 3 baseline.

Usage: python scripts/research/p5_run.py <E1|E2> <dev|heldout> <model|heuristic|random> [id ...]
       [--env-file FILE] [--calls 800] [--stage 05] [--model-name NAME]
Writes docs/research/phase5/evidence/<stage>/<ranker>/<set>-<id>.json (+ .diff) and <stage>/<ranker>-<set>-<split>.json.
Model calls go to one log, runs/model/phase5/model-calls.jsonl (git-ignored; the committed one is
docs/research/phase5/evidence/model-calls.jsonl, P5-D7).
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
from repoforge.synth.model import SEED  # noqa: E402
from repoforge.synth.replay import replay  # noqa: E402

EV = ROOT / "docs" / "research" / "phase5" / "evidence"


def opt(argv: list[str], name: str, default: str | None) -> str | None:
    return argv[argv.index(name) + 1] if name in argv else default


def main(argv: list[str]) -> int:
    which, split, rname = argv[0], argv[1], argv[2]
    flags = {"--env-file", "--calls", "--stage", "--model-name"}
    ids = [a for i, a in enumerate(argv[3:], 3) if not a.startswith("--") and argv[i - 1] not in flags]
    stage = opt(argv, "--stage", "05")
    sets = json.loads((ROOT / "docs" / "research" / "phase4" / "sets.json").read_text(encoding="utf-8"))["sets"]  # P4
    out_dir = EV / stage / rname
    out_dir.mkdir(parents=True, exist_ok=True)
    client = None
    if rname == "model":
        client = AdvisorClient(opt(argv, "--env-file", None),
                               ROOT / "workspace" / "p4-drafts", ROOT / "runs" / "model" / "phase5" / "model-calls.jsonl",
                               budget=int(opt(argv, "--calls", "800")), lock=ROOT / "workspace" / "p4-model.lock",
                               model=opt(argv, "--model-name", None))
    rows = []
    for item_id in ids or sets[which][split]:
        item = sets[which]["items"][item_id]
        seed = SEED ^ int(hashlib.sha1(item_id.encode()).hexdigest()[:8], 16)
        ranker = (ModelRanker(client) if rname == "model" else RandomRanker(seed) if rname == "random"
                  else HeuristicRanker())
        t0 = time.monotonic()
        rec = replay(ROOT / item["spec"], ladder=("advisor",), stage=f"p5-{stage}",
                     advisor_opts={"ranker": ranker, "budget": Budget(compiles=40, questions=12), "strict": True})
        adv = (rec.get("complete") or {}).get("compile", {}).get("advisor") or {}
        row = {"id": item_id, "set": which, "ranker": rname, "verdict": rec.get("verdict"),
               "accepted": rec.get("verdict") == "encodable",
               "oracle_accepted": bool(adv.get("accepted")),
               "reason": (rec.get("complete") or {}).get("reason"),
               **{k: adv.get(k) for k in ("compiles", "questions", "invalid", "cap_hits", "calls", "tokens_in",
                                         "tokens_out", "model_seconds", "stopped", "winner", "patch_sha256",
                                         "candidates", "sites", "failing_public")},
               "seconds": round(time.monotonic() - t0, 1), "baseline": item.get("baseline"),
               "bundle": bool(adv.get("winner")) and adv["winner"].get("template") == "bundle",
               "gate": (rec.get("strict_gate") or {}).get("log")}
        (out_dir / f"{which}-{item_id}.json").write_text(json.dumps({"row": row, "replay": rec}, indent=1, default=str)
                                                         + "\n", encoding="utf-8", newline="\n")
        diff = (ROOT / "workspace" / "replay" / "artifacts" / f"{rec['commit'][:12]}-advisor-{rname}" / "compiled.diff")
        if row["oracle_accepted"] and diff.is_file():
            (out_dir / f"{which}-{item_id}.diff").write_text(diff.read_text(encoding="utf-8"), encoding="utf-8",
                                                             newline="\n")
        rows.append(row)
        print(json.dumps({k: row[k] for k in ("id", "verdict", "oracle_accepted", "compiles", "questions", "invalid",
                                              "cap_hits", "calls", "seconds", "reason")}), flush=True)
    summ = {"set": which, "split": split, "ranker": rname, "items": len(rows),
            "encodable": sum(r["accepted"] for r in rows), "oracle_accepted": sum(r["oracle_accepted"] for r in rows),
            "questions": sum(r["questions"] or 0 for r in rows), "invalid": sum(r["invalid"] or 0 for r in rows),
            "calls": sum(r["calls"] or 0 for r in rows), "cap_hits": sum(r["cap_hits"] or 0 for r in rows),
            "tokens_in": sum(r["tokens_in"] or 0 for r in rows), "tokens_out": sum(r["tokens_out"] or 0 for r in rows)}
    print(json.dumps(summ))
    sp = EV / stage / f"{rname}-{which}-{split}.json"
    prev = json.loads(sp.read_text(encoding="utf-8"))["rows"] if sp.is_file() and ids else []
    rows = [r for r in prev if r["id"] not in {x["id"] for x in rows}] + rows
    sp.write_text(json.dumps({"summary": summ, "rows": rows}, indent=1, default=str) + "\n", encoding="utf-8",
                  newline="\n")
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script

    raise SystemExit(run_script(__file__, main))
