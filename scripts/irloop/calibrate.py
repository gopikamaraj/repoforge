"""Calibrate the funnel's thresholds on the counted specs, before any proposal is judged (IL-D4, IL-D5)."""

from __future__ import annotations

import itertools

from repoforge.irloop import common as K
from repoforge.irloop import funnel as F
from repoforge.stepper.flows.spec_compiled import load_pipeline


def main() -> None:
    env, pipe = F.Env("click"), load_pipeline()
    pin = {}
    for name, f in env.counted.items():
        r = F.pin_run(env, F.render_tests(pipe, f))
        pin[name] = {k: r[k] for k in ("feature_tests", "feature_failing")}
        pin[name]["failing_share"] = round(r["feature_failing"] / r["feature_tests"], 3) if r["feature_tests"] else None
        print(name, pin[name], flush=True)
    pairs = sorted(((round(F.struct_sim(a, b), 3), x, y) for (x, a), (y, b) in
                    itertools.combinations(env.counted.items(), 2)), reverse=True)
    print("struct pairs (top 12):", pairs[:12])
    over = sum(1 for p in pairs if p[0] >= F.STRUCT_T)
    K.write(K.RESEARCH / "evidence" / "03-calibration.json",
            K.dumps({"pin_runs_of_counted_specs": pin, "struct_pairs_top": pairs[:20], "pairs": len(pairs),
                     "pairs_at_or_over_threshold": over, "threshold": F.STRUCT_T}))
    print("pairs at/over", F.STRUCT_T, ":", over, "of", len(pairs))


if __name__ == "__main__":
    main()
