"""Phase 2 Stage 0.3: the new dev set = Phase 1 dev (30) + Phase 1 held-out (14, opened in Phase 1 Stage 8).

Each commit carries its Phase 1 verdict (read from the Phase 1 replay records, else "not attempted") and its
failure class. The classes are copied from Phase 1's evidence, never re-judged here:
  * held-out: evidence/08-heldout.md (IR gap / spec error / binding gap, primary class);
  * dev faithful-only: evidence/05-help.md and the replay record's completeness reason;
  * dev not attempted: evidence/05-help.md and evidence/06-library.md.
Writes docs/research/phase2/evidence/dev-set.json.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P1 = ROOT / "docs" / "research" / "phase1" / "evidence"
OUT = ROOT / "docs" / "research" / "phase2" / "evidence" / "dev-set.json"

# Failure classes as recorded in Phase 1 evidence (file named per entry).
CLASS = {
    # held-out (08-heldout.md)
    "06847da9": ("binding gap", "08-heldout.md: activate sentinel anchor missing at the parent", "flag-activation"),
    "8967b81b": ("binding gap", "08-heldout.md: one-site help template (show_default order)", "help"),
    "2cc7244b": ("spec error", "08-heldout.md: era-dependent activation (click 8.0) (+ binding gap)", "help"),
    "1a4d8c1b": ("spec error", "08-heldout.md: message misread (+ IR gap: metavar from choice types)", "help"),
    "c53d3732": ("spec error", "08-heldout.md: omitted required extra (+ IR gap: envvar as a list)", "help"),
    "1c20dc6e": ("spec error", "08-heldout.md: merge policy row (+ binding gap: arbitration too broad)", "merge"),
    "3d029e03": ("IR gap", "08-heldout.md: count option value domain", "help"),
    "9caedb92": ("IR gap", "08-heldout.md: activation rule flag_value = default if default else True",
                 "flag-activation"),
    "607316f9": ("IR gap", "08-heldout.md: prompts not modelled", "singleton:prompt"),
    "06b15883": ("IR gap", "08-heldout.md: no filesystem predicates", "singleton:fs-predicate"),
    "28082793": ("IR gap", "08-heldout.md: no callable values", "singleton:callable-default"),
    "662a30e4": ("IR gap", "08-heldout.md: no ctx.invoke path", "singleton:ctx-invoke"),
    "ffebd597": ("IR gap", "08-heldout.md: command-level declaration check", "singleton:command-declaration"),
    "bb7be1f6": (None, "", "flag-activation"),
    # dev, faithful-only (05-help.md, coverage.md)
    "144f3701": ("binding gap", "05-help.md: two-site change (Option.show_default over Context.show_default)", "help"),
    "684b3f5b": ("binding gap", "05-help.md: help keyword on Argument", "help"),
    "b64ea071": ("binding gap", "coverage.md: no-binding-for-difference (903 f2p: whole-suite rewrite)",
                 "absent-vs-none"),
    # dev, not attempted (05-help.md, 06-library.md)
    "405a5481": ("binding gap", "05-help.md: help moves to Parameter (same gap as 684b3f5b)", "help"),
    "047adef2": ("IR gap", "05-help.md: implicit --help option (name order)", "help-option"),
    "0b7a9acc": ("IR gap", "05-help.md: implicit --help option (customisable from its decorator)", "help-option"),
    "70c673d3": ("IR gap", "06-library.md: eager order of the generated help option", "help-option"),
    "f2ae6799": ("IR gap", "05-help.md: Enum choices not in the value domain", "help"),
    "a6e0d293": ("IR gap", "06-library.md: prompts not modelled", "singleton:prompt"),
    "546f2851": ("IR gap", "06-library.md: callable flag_value (lazy defaults)", "singleton:callable-default"),
    "f82ee1ff": ("IR gap", "06-library.md: get_default introspection API", "singleton:introspection"),
    "d2e4a42f": ("IR gap", "06-library.md: type inference from defaults", "singleton:type-inference"),
}
FAMILY_ENCODABLE = {
    "271effb3": "help", "00393594": "help", "0f71fe77": "merge", "c653ec82": "flag-activation",
    "6c4a77ba": "flag-activation", "1b0e19f5": "conditional-error-field", "4271fe28": "choice-message",
    "17874977": "flag-activation", "bf1e8be9": "help", "61f8101f": "help", "b36e3ede": "flag-activation",
    "daa2d8e4": "declaration-check", "2c70a0c1": "help", "aa6f3601": "flag-activation",
    "8f300853": "flag-activation", "a2456134": "flag-activation", "26aa7bf3": "help-option", "f40631ba": "fs-predicate",
}


def main() -> int:
    split = json.loads((P1 / "split.json").read_text(encoding="utf-8"))
    meta = {c["sha"]: c for c in split["commits"]}
    rows = []
    for origin, shas in (("phase1-dev", split["dev"]), ("phase1-held-out", split["held_out"])):
        for sha in shas:
            rec_path = P1 / "replay" / f"{sha}.json"
            verdict, reason = "not attempted", ""
            if rec_path.is_file():
                rec = json.loads(rec_path.read_text(encoding="utf-8"))
                verdict = rec.get("verdict", "?")
                reason = (rec.get("complete") or {}).get("reason", "") or rec.get("reason", "")
            cls, why, fam = CLASS.get(sha, (None, "", FAMILY_ENCODABLE.get(sha, "?")))
            if verdict in ("encodable", "behaviour-preserving"):
                cls, why = None, ""
            rows.append({"sha": sha, "full": meta[sha]["full"], "subject": meta[sha]["subject"], "origin": origin,
                         "phase1_verdict": verdict, "phase1_reason": reason, "failure_class": cls,
                         "failure_note": why, "family": fam})
    summary: dict[str, dict[str, int]] = {}
    for r in rows:
        summary.setdefault(r["origin"], {})
        summary[r["origin"]][r["phase1_verdict"]] = summary[r["origin"]].get(r["phase1_verdict"], 0) + 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"note": "Phase 2 dev set: Phase 1 dev (30) + Phase 1 held-out (14, opened in Phase 1 "
                                       "Stage 8, therefore dev). Out of scope as before: 831c8f09 (command dispatch), "
                                       "f2e579ab (completion).",
                               "size": len(rows), "summary": summary, "commits": rows}, indent=1) + "\n",
                   encoding="utf-8", newline="\n")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
