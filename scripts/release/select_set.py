"""Release Stage 2.1: choose the submission set with one rule, applied in the order tasks were first accepted.

Walk every accepted contract in acceptance order (``ORDER``: Step 2, Step 3, then research Phases 0–5 and specgen
round 2, each as recorded in its results file). A task **joins the set** when:

1. it can be rebuilt from its spec (or, for contract-only tasks, from its contract) by the current code with no
   model (``docs/release/evidence/rebuild/*.json``); and
2. its strict score ``S_site`` (``scripts/release/nearest.py``, the round-2 strict gate) is below 0.5 against every
   task already in the set, the Step 2 reference examples included.

Step 2's hand-written contracts are **reference examples**: they ship and are validated, and they are in the
comparison base, but they are not counted as factory output. A task that fails a condition is excluded, with the
reason; its contract stays in ``contracts/`` as history and is not shipped as a package.

    python scripts/release/select_set.py docs/release/evidence/nearest.json docs/release/set-selection.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# (contract key under contracts/, tier, where it was first accepted)
ORDER = [
    ("click/conflicts-with", "reference example", "Step 2"),
    ("click/duration", "reference example", "Step 2"),
    ("click/envvar-error-hint", "reference example", "Step 2"),
    ("click/invoke-parameter-source", "reference example", "Step 2"),
    ("click/metavar-ellipsis", "reference example", "Step 2"),
    ("click/generated/format-test-result", "generated (LLM-first flow)", "Step 3 run 3"),
    ("click/generated/missing-prerequisite-error", "generated (LLM-first flow)", "Step 3 run 3"),
    ("click/generated/pass-meta-key-factory", "generated (LLM-first flow)", "Step 3 run 4"),
    ("click/generated/format-help-list", "generated (LLM-first flow)", "Step 3b"),
    ("click/generated-step3c/format-help-list", "generated (LLM-first flow)", "Step 3c"),
    ("research-ir/conflicts-with", "spec-compiled (hand-specced)", "Phase 0 golden"),
    ("research-ir/duration", "spec-compiled (hand-specced)", "Phase 0 golden"),
    ("research-ir/all-or-none", "spec-compiled (hand-specced)", "Phase 0"),
    ("research-ir/max-uses", "spec-compiled (hand-specced)", "Phase 0"),
    ("research-ir/key-value", "spec-compiled (hand-specced)", "Phase 0"),
    ("research-ir/together-with", "spec-compiled (hand-specced)", "Phase 0"),
    ("research-ir/env-presence", "spec-compiled (hand-specced)", "Phase 1"),
    ("research-ir/envvar-default", "spec-compiled (hand-specced)", "Phase 1"),
    ("research-ir/envvar-first", "spec-compiled (hand-specced)", "Phase 1"),
    ("research-ir/option-example", "spec-compiled (hand-specced)", "Phase 1"),
    ("research-ir/count-range", "spec-compiled (hand-specced)", "Phase 2"),
    ("research-ir/default-context", "spec-compiled (hand-specced)", "Phase 2"),
    ("research-ir/argument-hint", "spec-compiled (hand-specced)", "Phase 3"),
    ("research-ir/argument-envvar-help", "spec-compiled (hand-specced)", "Phase 3"),
    ("research-ir/option-hint", "spec-compiled (hand-specced)", "Phase 3"),
    ("research-ir/variadic-min", "Phase 5 (advisor)", "Phase 5"),
    ("research-ir/count-cap", "Phase 5 (advisor)", "Phase 5"),
    ("research-ir/value-pattern", "Phase 5 (advisor)", "Phase 5"),
    ("research-ir/max-value", "Phase 5 (advisor)", "Phase 5"),
    ("research-ir/strip-length", "Phase 5 (advisor)", "Phase 5"),
    ("research-ir/argument-lowercase", "Phase 5 (advisor)", "Phase 5"),
    ("click/specgen/trim-value-min-size-value-regex", "generated (specgen round 2)", "specgen round 2"),
    ("click/specgen/trim-whitespace", "generated (specgen round 2)", "specgen round 2"),
    ("click/specgen/strip-value", "generated (specgen round 2)", "specgen round 2"),
]


def rebuilt() -> dict[str, str | None]:
    """Spec-compiled contracts rebuilt by the release (key -> None), or the reason they were not."""
    tries: dict[str, list[dict]] = {}
    for f in sorted((ROOT / "docs" / "release" / "evidence" / "rebuild").glob("rebuild*.json")):
        for rec in json.loads(f.read_text(encoding="utf-8")).values():
            tries.setdefault(rec["contract"].removeprefix("contracts/"), []).extend(rec["tries"])
    out: dict[str, str | None] = {}
    for key, ts in tries.items():
        if any(t["contract_made"] for t in ts):
            out[key] = None
        else:
            budgets = sorted({t["advisor"].get("compiles") for t in ts if t["advisor"].get("compiles")})
            out[key] = (f"its shipped reference was model-written (Phase 3 writer rung) and the current code cannot "
                        f"rebuild it without a model: unresolved in {len(ts)} tries (advisor with the heuristic ranker, "
                        f"compile budgets {budgets}); a model run was not permitted in this session")
    return out


def main() -> None:
    near = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["tasks"]
    rb = rebuilt()
    kept: list[str] = []
    walk = []
    for key, tier, origin in ORDER:
        rows = {r["against"]: r for r in near[key]["rows"]}
        spec_compiled = key.startswith("research-ir/") or key.startswith("click/specgen/")
        reason = rb.get(key) if spec_compiled else None
        clash = sorted(((rows[k]["s_site"], k) for k in kept if rows[k]["strict_duplicate"]), reverse=True)
        if clash:  # the duplicate reason comes first: it holds whatever the rebuild would give
            s, k = clash[0]
            reason = f"strict duplicate of {k} (S_site {s:.3f} >= 0.5)" + (
                "; not rebuilt (excluded as a duplicate since its own phase)" if spec_compiled and key not in rb else "")
        elif spec_compiled and key not in rb:
            reason = "not rebuilt: not in the release rebuild plan"
        if reason is None:
            kept.append(key)
        walk.append({"contract": key, "tier": tier, "origin": origin, "in_set": reason is None,
                     "counted": reason is None and tier != "reference example", "excluded_because": reason,
                     "nearest_overall": near[key]["nearest"]})
    for w in walk:  # nearest task in the final set (every member, not only the ones before it)
        rows = {r["against"]: r for r in near[w["contract"]]["rows"]}
        best = max((rows[k] for k in kept if k != w["contract"]), key=lambda r: (r["s_site"], r.get("s_behav") or 0))
        w["nearest_in_set"] = {"task": best["against"], "s_site": best["s_site"],
                               "function_level": best["function_level"], "changed_line": best["changed_line"],
                               "s_struct": best.get("s_struct"), "s_behav": best.get("s_behav")}
    Path(sys.argv[2]).write_text(json.dumps({"rule": __doc__.split("\n\n")[1], "walk": walk}, indent=1) + "\n",
                                 encoding="utf-8", newline="\n")
    for w in walk:
        print(f"{'IN ' if w['in_set'] else 'out'} {w['contract']:48s} {w['tier']:30s} "
              f"{w['excluded_because'] or 'nearest in set: %s %.3f' % (w['nearest_in_set']['task'], w['nearest_in_set']['s_site'])}")
    print("counted:", sum(w["counted"] for w in walk), "reference examples:",
          sum(w["in_set"] and not w["counted"] for w in walk))


if __name__ == "__main__":
    main()
