"""Write docs/debugger/STEPS.md from the step contracts in code (repoforge.stepper.flows) and the wrapped functions'
current locations. Re-run after changing a flow:  python scripts/debugger/steps_doc.py
"""

from __future__ import annotations

import importlib
import inspect
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from repoforge.stepper.flows import localflow, spec_compiled  # noqa: E402
from repoforge.trace.steps import HELP  # noqa: E402

# where each name in a step's "wraps" lives (module, attribute path)
WHERE = {
    "LocalFlow": ("repoforge.drafting.local_flow.flow", "LocalFlow"),
    "StepRunner": ("repoforge.drafting.local_flow.step", "StepRunner"),
    "grounding": ("repoforge.drafting.local_flow.grounding", None),
    "ideation": ("repoforge.drafting.local_flow.ideation", None),
    "spec": ("repoforge.drafting.local_flow.spec", None),
    "structured": ("repoforge.drafting.local_flow.structured", None),
    "reference": ("repoforge.drafting.local_flow.reference", None),
    "reference3c": ("repoforge.drafting.local_flow.reference3c", None),
    "render": ("repoforge.drafting.local_flow.render", None),
    "wrong": ("repoforge.drafting.local_flow.wrong", None),
    "LocalChecker": ("repoforge.generation.localcheck", "LocalChecker"),
    "checks": ("repoforge.generation.checks", None),
    "generation": ("repoforge.generation", None),
    "contracts": ("repoforge.contracts", None),
    "packaging": ("repoforge.packaging", None),
    "ir": ("repoforge.ir", None),
    "synth": ("repoforge.synth", None),
    "adapters": ("repoforge.adapters", None),
    "dockerrun": ("repoforge.adapters.click_bindings.dockerrun", None),
}


def locate(name: str) -> str:
    """'LocalFlow.s_c1' -> 'src/repoforge/drafting/local_flow/flow.py:296'; text in parentheses is kept as a note."""
    head = name.split(" (")[0].split("(")[0].strip()
    parts = head.split(".")
    if parts[0] == "pipeline":
        obj = getattr(spec_compiled.load_pipeline(), parts[1], None)
        if obj is None:
            return f"`{name}`"
        return f"`{name}` ({_where(obj)})"
    mod_name, attr = WHERE.get(parts[0], (None, None))
    if mod_name is None:
        return f"`{name}`"
    try:
        if attr is None:
            path = mod_name + "".join("." + p for p in parts[1:-1])
            mod = importlib.import_module(path) if len(parts) > 2 else importlib.import_module(mod_name)
            obj = getattr(mod, parts[-1]) if len(parts) > 1 else mod
            if len(parts) > 2 and not hasattr(mod, parts[-1]):
                mod = importlib.import_module(mod_name + "." + ".".join(parts[1:]))
                obj = mod
        else:
            obj = getattr(importlib.import_module(mod_name), attr)
            for p in parts[1:]:
                obj = getattr(obj, p)
        return f"`{name}` ({_where(obj)})"
    except (ImportError, AttributeError):
        return f"`{name}`"


def _where(obj: object) -> str:
    try:
        f = Path(inspect.getsourcefile(obj) or "")  # type: ignore[arg-type]
        rel = f.resolve().relative_to(ROOT).as_posix()
        if inspect.ismodule(obj):
            return rel
        line = inspect.getsourcelines(obj)[1]  # type: ignore[arg-type]
        return f"{rel}:{line}"
    except (TypeError, OSError, ValueError):
        return "?"


def flow_section(flow, title: str, intro: str) -> list[str]:
    out = [f"## {title}", "", intro, ""]
    model_steps = [s for s in flow.steps if s.model]
    out += [f"**{len(flow.steps)} steps, {len(model_steps)} of which may call a model:** "
            + ", ".join(s.id for s in model_steps) + ".", ""]
    out += ["| # | Step | Canonical | Model | Reads | Writes |", "|---|---|---|---|---|---|"]
    for i, s in enumerate(flow.steps, 1):
        out.append(f"| {i} | **{s.id}**: {s.name} | {s.canonical} | {'yes' if s.model else 'no'} | "
                   f"{', '.join(s.reads) or '–'} | {', '.join(s.writes) or '–'} |")
    out.append("")
    for i, s in enumerate(flow.steps, 1):
        out += [f"### {i}. `{s.id}`: {s.name}", "",
                f"- **Canonical step:** `{s.canonical}` ({HELP[s.canonical]['plain']})",
                f"- **What it does:** {s.explain}",
                "- **Wraps:** " + "; ".join(locate(w) for w in s.wraps),
                f"- **Reads:** {', '.join(f'`{k}`' for k in s.reads) or 'nothing'}. "
                f"**Writes:** {', '.join(f'`{k}`' for k in s.writes) or 'nothing'}"
                + (f". **Editable in the debug view:** {', '.join(f'`{k}`' for k in s.editable)}" if s.editable else ""),
                f"- **Calls a model:** {'yes, through the gate' if s.model else 'no'}"
                + ("; **long** (Docker / Harbor / many calls: the debug view tails its logs)" if s.long else "")
                + ("; **validation** (a debug session can skip it)" if s.harbor else "")
                + ("; **always runs last** (the original code's `finally`)" if s.finally_ else ""),
                f"- **Loops:** {s.loops or 'none'}",
                f"- **Pass / fail:** {s.passes}", ""]
    out += ["### Loops and routing", ""]
    for lp in flow.loops:
        out.append(f"- **{lp.label}** (`{lp.id}`): steps {', '.join(f'`{x}`' for x in lp.steps)}; limit: "
                   f"{lp.limit}; decided by `{lp.driver}`.")
    out.append("")
    return out


def main() -> None:
    lines = [
        "# Step contracts: the two flows as the debugger runs them",
        "",
        "Generated by `scripts/debugger/steps_doc.py` from the step definitions in "
        "`src/repoforge/stepper/flows/{localflow,spec_compiled}.py`. Each wrapped function is located in the code "
        "as it is now (file:line). Regenerate it after changing a flow.",
        "",
        "Each step has an id, the canonical step it maps to (one of the trace tool's 15: "
        "`repo, study, plan, idea, spec, oracle, tests, code, mutants, instruction, build, validate, variety, "
        "replay, agents`), the functions it wraps, the state keys it reads and writes (a debug session refuses any "
        "other key), whether it can call a model, its internal loops, and what counts as pass or fail. Reason codes "
        "come from `src/repoforge/trace/reasons.py`. A failure's free text is mapped to a code by "
        "`reasons.classify`.",
        "",
        "**Loops round by round.** Inside a step, every round of a loop is recorded as a sub-step of that step's "
        "run (`substeps.jsonl` in the session, shown nested under the step in the Debug view). The rounds are:",
        "",
        "- each model try: step, try number, candidate (best-of-N), temperature, ok or the exact failed checks;",
        "- each local test run;",
        "- each E settle round;",
        "- each spec mutant.",
        "",
        "A step that runs more than once, such as the local flow's C1 for a backup idea, gets one entry per run.",
        "",
        "**One code path.** `factory generate --flow local` calls `LocalFlow.attempt`, which runs these steps "
        "through `repoforge.stepper.core.Engine` in batch mode. `scripts/research/pipeline.py` runs its steps the "
        "same way, through `run_pipeline`. A debug session runs the same steps one at a time, with checkpoints and "
        "the model gate.",
        "",
    ]
    lines += flow_section(
        localflow.FLOW, "Flow 1: LLM-first local flow (Step 3b/3c): one attempt per grid cell",
        "Code: `src/repoforge/drafting/local_flow/flow.py` (the `s_*` methods are the former `_attempt` and "
        "`_realise`, cut at their stages). Every model step goes through `StepRunner.run` "
        "(`drafting/local_flow/step.py`):\n\n"
        "- the prompt is built from allowlisted fields;\n"
        "- the answer must match a JSON schema;\n"
        "- the step's code checks follow;\n"
        "- up to 3 tries, each later one carrying the exact errors at temperature 0.4;\n"
        "- best-of-N candidates sample at 0.7 with seed + k;\n"
        "- an infrastructure error is re-sent after 30 s and 90 s without spending a try.\n\n"
        "`IdeaFailed(step, reason)` from C1–G sends the attempt to `next-idea`. `DraftingError` and "
        "`RepoForgeError` end the attempt (`verdict`, stage `internal`). The tuning profile (`none`, `cases`, "
        "`all`; `drafting/local_flow/tuning.py`) changes C3 (structured cases, case repair), D (body-only, "
        "best-of-6, repair from best) and the thinking caps.")
    lines += [
        "### Model calls by step (local flow)",
        "",
        "| Step | Prompt roles (`src/repoforge/prompts/local/*.md`) | Tries | Best-of |",
        "|---|---|---|---|",
        "| B | `B-idea` (thinking on) | 3 | 8 (`--idea-candidates`) |",
        "| C1 | `C1-api` | 3 | 1 |",
        "| C2 | `C2-rules` (thinking on) | 3 | 1 |",
        "| C3 | tuning none: `C3-cases` per rule, `C3-guards`; tuning cases/all: `C3a-pattern` + `C3b-values` per "
        "rule, `C3b-fill` (boundary inputs chosen by code), `C3b-one` (pin-check repair, at most 2 per case) | 3 each | 1 |",
        "| D | `D-reference` (tuning none / cases) or `D-body` (all); `E3-arbitrate` when every candidate stalls | "
        "up to 5 repair rounds per candidate | 3 (6 with all); arbitration 3 samples |",
        "| E | `E1-setup` (once per case), `E3-arbitrate` (3 samples, majority), `D-reference`/`D-body` re-drafts "
        "(at most 2), `C3b-one` replacement (once per rule and kind) | 3 each | arbitration 3 |",
        "| F | `F1-wrong` per rule (2 candidates for a 1-rule cell), gap fills `C3-gap` or `C3b-one` (at most 2, "
        "each followed by a full E) | 3 each | – |",
        "",
    ]
    lines += flow_section(
        spec_compiled.FLOW, "Flow 2: spec-compiled (research Phases 0–3)",
        "Code: `scripts/research/pipeline.py` (the `s_*` functions are the former `_main`, cut at its numbered "
        "stages), plus `repoforge task build` / `task validate` as the last two steps of a debug session. Without "
        "`--model`, no step calls a model. With `--model` (Phase 3), `reference` sends holes that binding and "
        "search cannot fill to the model rung (`synth/llm_patch.py`). `mutants` sends mutants that no binding "
        "compiles to `synth/llm_mutant.py`. Both run at most 4 rounds, and an answer is accepted only by running "
        "the tests.")
    lines += [
        "## Reason codes the steps produce",
        "",
        "| Flow | Step | Codes (as `reasons.classify` maps the code's own failure text) |",
        "|---|---|---|",
        "| local | A | `unsupported_cell` |",
        "| local | B | `no_idea` |",
        "| local | C1 | `signature_invalid`, `schema_invalid`, `parse_error`, `output_cap` |",
        "| local | C2 | `rules_invalid`, `schema_invalid`, `output_cap` |",
        "| local | C3 | `missing_kind`, `non_literal_expectation`, `expr_invalid`, `missing_expr`, `missing_cli`, "
        "`duplicate_case`, `mocks_target`, `extra_slot`, `pin_passes`, `import_error`, `schema_invalid` |",
        "| local | D | `public_case_fail` (no reference passes every public case), `import_error`, "
        "`patch_not_applied`, `context_overflow` |",
        "| local | E | `collection_error`, `regression`, `arbitration_limit`, `rounds_exhausted`, `pin_passes` |",
        "| local | F | `mutant_survived` |",
        "| local | C4 | `leak` |",
        "| local | contract | `contract_error` |",
        "| local | G-build / G-validate | `harbor_baseline_fail`, `harbor_oracle_fail`, `harbor_nop_pass`, "
        "`wrong_patch_pass`, `repeat_disagree`, `infra_error` |",
        "| spec | reference | `binding_missing`; with `--model` also `rounds_exhausted`, `parse_error`, "
        "`patch_not_applied`, `public_case_fail` |",
        "| spec | sanity | `public_case_fail` (the reference fails a test; recorded, the flow goes on) |",
        "| spec | mutants | per mutant: `mutant_survived`, `mutant_no_binding`, `mutant_equivalent` |",
        "| spec | instruction | `leak` |",
        "| spec | contract | fewer than 2 killed mutants (`mutant_survived`), `leak` |",
        "| spec | task-build / task-validate | as G-build / G-validate |",
        "",
    ]
    out = ROOT / "docs" / "debugger" / "STEPS.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(out, sum(1 for _ in lines))


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
