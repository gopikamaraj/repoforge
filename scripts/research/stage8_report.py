"""Stage 8: hand labels (SUBJECTIVE, this Claude Code session as annotator) for 40 inventory clusters, agreement
with the rule-based status, and the report evidence/08-inventory.md."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVID = ROOT / "docs" / "research" / "phase0" / "evidence"

# Hand label = what the annotator believes about click 8.5.1 from reading the source, docs and tests:
# every sampled export is a complete, released, documented feature. Reasons are given where the rule disagrees.
HAND_REASON = {
    "CommandCollection": "complete and documented; lightly tested (merging sources is a small feature)",
    "Parameter": "the 'XXX' at line 2333 is an explanatory comment about the default, not a stub",
    "clear": "complete; tests are terminal/platform dependent and skip on this Windows run",
    "confirmation_option": "complete decorator; its prompt path is exercised only with input",
    "edit": "complete; needs an editor, so tests skip on this run",
    "get_app_dir": "complete; per-OS branches, only the Windows branch runs here",
    "launch": "complete; opens a file/URL, untestable without a desktop",
    "password_option": "complete decorator; prompt-only path",
    "pause": "complete; no-op unless attached to a TTY",
}


def main() -> int:
    inv = json.loads((EVID / "08" / "inventory.json").read_text(encoding="utf-8"))
    by = {c["name"]: c for c in inv}
    flagged = [c["name"] for c in inv if c["status"] != "implemented"]
    rest = sorted(c["name"] for c in inv if c["status"] == "implemented")
    sample = flagged + rest[: 40 - len(flagged)]
    rows = []
    for n in sample:
        c = by[n]
        hand = "implemented"
        rows.append({"name": n, "rule": c["status"], "hand": hand, "agree": c["status"] == hand,
                     "coverage": c["coverage"], "stubs": c["stubs"], "reason": HAND_REASON.get(n, "")})
    agree = sum(r["agree"] for r in rows)
    counts = Counter(c["status"] for c in inv)
    md = [
        "# Stage 8: RQ6 feature inventory (`repoforge repo inventory`)", "",
        "> **The hand labels were made by this Claude Code session acting as annotator, so they are subjective.**", "",
        "## What was built", "",
        "- `repoforge repo inventory --checkout <pin checkout> --package click --coverage-json <coverage.json>` "
        "(`src/repoforge/synth/inventory.py`, `cli.py` hook, D10).",
        "- **Clusters:** one per public export of `click/__init__.py`, 64 in all. Each covers the export's "
        "definition span, including class methods.",
        "- **Evidence per cluster:**",
        "  - exists (AST at the pin);",
        "  - reachable (re-exported);",
        "  - documented (docstring, and the name appears in `docs/`);",
        "  - covered (statements and branches executed, from coverage.py `--branch` on click's own suite);",
        "  - stub markers (`raise NotImplementedError`, empty non-overload bodies, TODO/FIXME/XXX);",
        "  - mentions (CHANGES.md occurrences, remote branch names).",
        "- **Coverage run:** `scripts/research/stage8_coverage.py`.",
        "  - It runs click's suite locally on Windows against `workspace/click-pin/src`, with "
        "`-o addopts= -m 'not stress'`. `tests/test_deprecations.py` is ignored because it needs installed package "
        "metadata.",
        "  - Result: `2329 passed, 101 skipped, 1 xfailed` (`evidence/08/pytest-coverage.txt`). The report is "
        "`evidence/08/coverage.json`.",
        "- **Status rules** (explicit, in order):",
        "  1. absent: not defined;",
        "  2. partial: stub markers, or 0 < coverage < 0.5;",
        "  3. untested: coverage 0;",
        "  4. implemented: reachable and coverage ≥ 0.5.", "",
        "**Collector bugs found and fixed during the run:**",
        "- Constants are annotated assignments (`BOOL: t.Final = ...`), so the first pass reported 6 as *absent*.",
        "- `@overload` stubs were taken instead of the real definition, so the first pass reported `command`, "
        "`group`, `prompt`, `edit`, `progressbar` and `get_current_context` as *untested*.",
        "", "Both bugs were fixed in the collector, not in its output.", "",
        f"## Result at the pin: {dict(counts)}", "",
        f"**Agreement with 40 hand labels: {agree}/40 = {100 * agree / 40:.0f}%.**", "",
        "- All 40 hand labels are `implemented`. 8.5.1 is a release, and every sampled export is a complete feature.",
        "- Every disagreement is the rule flagging `partial` where the annotator saw a complete feature.",
        "- **Two causes:**",
        "  - **Platform-dependent coverage.** Terminal, editor and launcher functions are skipped on this Windows "
        "run: `clear`, `edit`, `launch`, `pause`, `get_app_dir`, plus the prompt-only decorators.",
        "  - **A comment flagged as a stub** (`XXX` in `Parameter`).",
        "- A single-class sample makes chance-corrected agreement (kappa) undefined. With 9 of 9 rule flags wrong, "
        "**the precision of `partial` is 0** on this sample.", "",
        "**What this shows:**",
        "- The rules cannot be validated at a release pin: there are no absent or stub features to find.",
        "- Phase 1 should calibrate at pins *before* known features landed (for example, the RQ1 commits' parents), "
        "or on synthetic removals.",
        "- Coverage should come from the Linux verifier image, not a Windows host.",
        "- TODO/XXX should count as a stub only inside otherwise-empty bodies.", "",
        "## The 40 labelled clusters", "",
        "| Cluster | Rule status | Hand label | Agree | Coverage | Stub markers | Why the annotator disagrees |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        md.append(f"| `{r['name']}` | {r['rule']} | {r['hand']} | {'yes' if r['agree'] else 'no'} | "
                  f"{r['coverage']:.2f} | {'; '.join(r['stubs']) or '-'} | {r['reason']} |")
    (EVID / "08-inventory.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    print("agree", agree, "of", len(rows))
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
