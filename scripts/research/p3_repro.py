"""Phase 3 Stage 1.7: reproducibility of the code rung. Each spec's model-only rung runs twice from scratch (a fresh
client each time); the accepted patches are compared byte for byte. No Docker: acceptance is the rung's own
(interpreter-derived tests).

Usage: python scripts/research/p3_repro.py <out.json> <spec.ir.yaml> ...
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from p3_common import model  # noqa: E402

from repoforge.ir import load_feature  # noqa: E402
from repoforge.synth import replay as R  # noqa: E402
from repoforge.synth.compile import compile_feature  # noqa: E402


def main(argv: list[str]) -> int:
    out: dict = {}
    for s in argv[1:]:
        f = load_feature(s)
        p = R.parent(R.full_sha(f.repo.commit))
        co = R.checkout(p)
        runs = []
        for k in (1, 2):
            res = compile_feature(f, co, R.WORK / "scratch" / p[:12], ladder=("llm",), model=model(),
                                  llm_opts={"stage": "1-repro", "attempt": f"repro{k}-{f.repo.commit[:8]}",
                                            "forbidden": R.leak_lines(p, R.full_sha(f.repo.commit))})
            runs.append({"accepted": res.patch is not None, "rounds": (res.llm or {}).get("rounds"),
                         "prompts": (res.llm or {}).get("prompt_sha256"),
                         "patch_sha256": hashlib.sha256(res.patch.encode()).hexdigest() if res.patch else None})
        same = runs[0]["patch_sha256"] == runs[1]["patch_sha256"] and runs[0]["accepted"]
        out[f.repo.commit[:8]] = {"runs": runs, "identical_accepted_patch": same,
                                  "identical_prompts": runs[0]["prompts"] == runs[1]["prompts"]}
        print(f.repo.commit[:8], same, runs, flush=True)
    out["rate"] = f"{sum(1 for v in out.values() if isinstance(v, dict) and v['identical_accepted_patch'])}/{len(argv) - 1}"
    Path(argv[0]).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(out["rate"])
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
