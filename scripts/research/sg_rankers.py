"""Model vs heuristic vs random on the same code-produced lists.

For each attempt of a counted run, the cell and the shape list it was offered (``attempts.json`` ``survivors``, in
order) are rebuilt in code with the same novelty pruning, and each ranker answers the same questions (shape, then
every slot). The model is asked through the factory's ``AdvisorClient`` (local model, JSON-schema enums, one call log).

    python scripts/research/sg_rankers.py <run dir> <out.json> [--budget N]
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from repoforge.specgen import choose as C
from repoforge.specgen import enumerate as E
from repoforge.specgen import filters as F
from repoforge.specgen.replay import _candidates, _cell


def main() -> None:
    run_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
    budget = int(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else 60
    from repoforge.advisor.rankers import AdvisorClient

    work = out.with_suffix("")
    work.mkdir(parents=True, exist_ok=True)
    calls_log = work / "model-calls.jsonl"
    client = AdvisorClient(None, work / "drafts", calls_log, budget=budget,
                           lock=E.ROOT / "workspace" / "specgen-model.lock")
    ctx = F.Context()
    attempts = json.loads((run_dir / "attempts.json").read_text(encoding="utf-8"))
    rows = []
    t0 = time.monotonic()
    for a in attempts:
        cell = _cell(a["cell"])
        row = {"attempt": a["n"], "listed": a["survivors"], "counted_run": {"shape": a["shape"], "choices": a["choices"]}}
        for name, ranker in (("model", C.Model(client)), ("heuristic", C.Heuristic()), ("random", C.Random(E.SEED))):
            cands = _candidates(ctx, cell, a["survivors"])
            before = sum(1 for _ in calls_log.open(encoding="utf-8")) if calls_log.is_file() else 0
            ch = C.choose(cell, cands, ranker)
            after = sum(1 for _ in calls_log.open(encoding="utf-8")) if calls_log.is_file() else 0
            row[name] = {"shape": ch.shape_id, "choices": ch.choices,
                         "invalid": sum(d.invalid for d in ch.decisions),
                         "fallbacks": sum(1 for d in ch.decisions if getattr(d, "fallback", False)),
                         "questions": sum(1 for d in ch.decisions if d.calls), "calls": after - before}
        rows.append(row)
        print(json.dumps({k: (v["shape"], v["choices"]) if isinstance(v, dict) and "shape" in v else v
                          for k, v in row.items() if k != "listed"}), flush=True)

    def agree(x: str, y: str) -> dict[str, float]:
        shape = sum(r[x]["shape"] == r[y]["shape"] for r in rows)
        slots = [(r[x]["choices"].get(k) == v) for r in rows if r[x]["shape"] == r[y]["shape"]
                 for k, v in r[y]["choices"].items()]
        return {"shape": f"{shape}/{len(rows)}", "slots_when_same_shape": f"{sum(slots)}/{len(slots)}"}

    summary = {
        "attempts": len(rows),
        "model_calls": sum(r["model"]["calls"] for r in rows),
        "model_questions": sum(r["model"]["questions"] for r in rows),
        "model_invalid": sum(r["model"]["invalid"] for r in rows),
        "model_fallbacks": sum(r["model"]["fallbacks"] for r in rows),
        "model_vs_counted_run": agree("model", "counted_run"),
        "model_vs_heuristic": agree("model", "heuristic"),
        "model_vs_random": agree("model", "random"),
        "heuristic_vs_random": agree("heuristic", "random"),
        "seconds": round(time.monotonic() - t0),
    }
    out.write_text(json.dumps({"summary": summary, "rows": rows}, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
