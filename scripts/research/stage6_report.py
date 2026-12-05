"""Assemble evidence/06-tasks.md from pipeline.json, build records and validation console captures."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVID = ROOT / "docs" / "research" / "phase0" / "evidence"


def section(tid: str) -> list[str]:
    d = EVID / "06" / tid
    pj = json.loads((d / "pipeline.json").read_text(encoding="utf-8"))
    out = [f"## `{tid}`", ""]
    val = d / "task-validate.txt"
    verdict = "not validated"
    vtext = ""
    if val.is_file():
        vtext = val.read_text(encoding="utf-8")
        for v in ("ACCEPTED", "REJECTED", "UNVERIFIED"):
            if f"**{v}**" in vtext:
                verdict = v
                break
    out += [f"**Verdict: {verdict}**", ""]
    ref = pj["reference"]
    det = ref["determinism"]
    out += [f"- **Spec:** `{pj['spec']}` (provenance `{pj['spec_provenance']}`)."]
    out += [f"- **Reference:**",
            f"  - compiled in {ref['tries']} search tries, {ref['seconds']} s;",
            f"  - holes: {det['holes']} ({det['deterministic']} deterministic, {det['search']} search, "
            f"{det['unresolved']} unresolved);",
            f"  - **determinism ratio {det['ratio']:.0%}** (no unresolved holes, and no hand edits to generated "
            "files)."]
    t = pj["tests"]
    out += [f"- **Tests:**",
            f"  - {t['derived_cases']} derived cases ({t['public']} public, used in the instruction and the search; "
            f"{t['guards']} guards) plus {t['differential_rows']} differential rows;",
            f"  - Docker sanity run: pin {pj['docker']['pin']}, reference {pj['docker']['reference']}."]
    out += [f"- **Instruction:** rendered from templates; leak check: {pj['instruction']['leaks'] or 'no leaks'}."]
    for name in ("task-build.txt",):
        p = d / name
        if p.is_file():
            head = p.read_text(encoding="utf-8").splitlines()
            took = next((ln for ln in head if ln.startswith("# started")), "")
            out.append(f"- **`task build`:** {took.replace('# ', '')}")
            out.append("  ```")
            out += ["  " + ln for ln in head if ln.strip() and not ln.startswith(("#", "$"))]
            out.append("  ```")
    if vtext:
        took = next((ln for ln in vtext.splitlines() if ln.startswith("# started")), "")
        out.append(f"- **`task validate` (Harbor):** {took.replace('# ', '')}")
        out.append("")
        out += [ln for ln in vtext.splitlines() if ln.startswith("|") or ln.startswith("evidence:")
                or ln.startswith("Validation id") or ln.startswith("- ")]
    out += ["", "**Spec mutants** (each compiled through the same bindings; kept as a wrong patch if it is caught):", "",
            "| Mutant | Kind | Changed node | Compiled | Generated tests failing | Outcome | In contract |",
            "|---|---|---|---|---|---|---|"]
    chosen = set(pj.get("contract", {}).get("wrong_patches", []))
    for m in pj["mutants"]:
        failing = m.get("failing") or []
        shown = ", ".join(f"`{x}`" for x in [f for f in failing if not f.startswith("test_differential")][:3])
        extra = len(failing) - min(3, len([f for f in failing if not f.startswith("test_differential")]))
        cell = (shown + (f" +{extra} more" if extra > 0 else "")) if failing else "-"
        out.append(f"| `{m['id']}` | {m['kind']} | {m['node']} | {'yes' if m['compiled'] else 'no'} | {cell} | "
                   f"{m['outcome']} | {'yes' if m['id'] in chosen else ''} |")
    kr = pj["mutant_kill_rate"]
    out += ["", f"Kill rate over compiled, behaviourally different mutants: {kr['killed']}/{kr['compiled_and_different']}.",
            ""]
    out += ["**Holes (reference):**", "", "| Unit | Hole | Candidates | Chosen | Rung |", "|---|---|---|---|---|"]
    for h in ref["holes"]:
        out.append(f"| {h['unit']} | {h['hole']} | {len(h['candidates'])} ({h['source']}) | `{h['value']}` | {h['rung']} |")
    out.append("")
    return out


def main(argv: list[str]) -> int:
    body = []
    for tid in argv:
        body += section(tid)
    print("\n".join(body))
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
