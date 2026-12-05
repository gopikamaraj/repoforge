"""The canonical 15 steps, their help text, and how each flow's own step names map onto them.

The mappings come from the code that runs each flow (see docs/trace/STEPS.md for the line references):
``drafting/local_flow/flow.py`` for the local flow, ``generation/pipeline`` roles for the direct flow (Step 3),
and ``scripts/research/pipeline.py`` / ``synth/replay.py`` for the spec-compiled pipeline.
"""

from __future__ import annotations

STEPS: list[str] = ["repo", "study", "plan", "idea", "spec", "oracle", "tests", "code", "mutants", "instruction",
                    "build", "validate", "variety", "replay", "agents"]

RUNGS: list[str] = ["code", "search", "model", "person", "harbor"]
STATUSES: list[str] = ["pass", "fail", "reject", "skip", "error"]
UNIT_KINDS: list[str] = ["idea", "spec", "commit", "task", "attempt", "mutant"]
FLOWS: list[str] = ["step1", "step2", "step3", "localflow", "localflow-tuned", "phase0", "phase1", "phase2",
                    "phase3", "wave1"]

# Used when no seed.json from the explorer exists (none did when this was written). plain: one line for anyone;
# detail: what the step consumes and produces, and where it tends to break.
HELP: dict[str, dict[str, str]] = {
    "repo": {"plain": "Pin the target repository at one commit.",
             "detail": "Snapshot and fingerprint a commit; everything downstream is relative to this pin."},
    "study": {"plain": "Read the repository: its public API, areas and code anchors.",
              "detail": "Produces study.json / the context pack (API facts, anchors, style examples) that idea and "
                        "spec steps are allowed to see."},
    "plan": {"plain": "Choose what kind of task to make (a grid cell).",
             "detail": "Picks task type, area, rule kind, API surface and rule count from the variation grid "
                       "(plan.json, brief.json)."},
    "idea": {"plain": "Propose a feature that fits the cell.",
             "detail": "Local flow B: best-of-N ideas from the model, filtered by code (tags, anchors, novelty against "
                       "upstream history, duplicates) and ranked by a deterministic score."},
    "spec": {"plain": "Write down exactly what the feature must do.",
             "detail": "Local flow C1 (API signatures) + C2 (numbered given/when/then rules), checked by code; "
                       "research: a typed IR spec written by a person, checked against the real commit in replay."},
    "oracle": {"plain": "Decide the expected result of each test case.",
               "detail": "Local flow C3: the model writes typed cases with literal expectations, code checks them; "
                         "research: an independent interpreter derives expected outcomes from the spec."},
    "tests": {"plain": "Turn cases into a runnable test module and check it.",
              "detail": "Rendered by code. Must fail before the change (nop) and pass with the reference; local "
                        "flow E also repairs setups (E1) and arbitrates disputed cases (E3)."},
    "code": {"plain": "Write the reference implementation.",
             "detail": "Local flow D: model drafts + repair rounds against public cases; research: the compile "
                       "ladder binding (code) → enumerative search → model, accepted only by running tests."},
    "mutants": {"plain": "Make plausible wrong solutions that the tests must catch.",
                "detail": "Local flow F1 (targeted wrong patch per rule) + code mutants; research: spec mutants "
                          "compiled like the reference (or written by the model when no binding compiles them)."},
    "instruction": {"plain": "Write the task text the agent will read.",
                    "detail": "Rendered by code from the spec and public cases; a leak check refuses answer lines."},
    "build": {"plain": "Assemble the contract and the Harbor task package.",
              "detail": "contract.toml + reference/tests/wrong patches, then `repoforge task build`."},
    "validate": {"plain": "Prove the task with Harbor.",
                 "detail": "Oracle scores 1, nop scores 0, every wrong patch scores 0, oracle repeat agrees."},
    "variety": {"plain": "Check the task is new and different from the others.",
                "detail": "Novelty against upstream, D7 duplicate measures (function and changed-line Jaccard), "
                          "variation report."},
    "replay": {"plain": "Re-create a real historical commit from a spec.",
               "detail": "Faithful: the spec's tests fail at the parent and pass at the commit. Complete: the compiled "
                         "patch passes upstream fail-to-pass tests with no regressions. Verdict: encodable / "
                         "faithful-only / not-yet."},
    "agents": {"plain": "Let a coding agent attempt the finished task.",
               "detail": "Harbor runs an agent (e.g. terminus-2 on a local model); reward 1 only if hidden tests pass."},
}

# Local flow (drafting/local_flow/flow.py). Keys are the flow's own step / role / stage names.
LOCALFLOW: dict[str, str] = {
    "A": "study", "context-pack": "study",
    "B": "idea", "B-idea": "idea",
    "C1": "spec", "C1-api": "spec",
    "C2": "spec", "C2-rules": "spec",
    "C3": "oracle", "C3-cases": "oracle", "C3-guards": "oracle", "C3-gap": "oracle", "C3a-pattern": "oracle",
    "C3b-values": "oracle", "C3b-fill": "oracle", "C3b-one": "oracle", "C3b": "oracle", "C3b-guards": "oracle",
    "C4": "instruction",
    "D": "code", "D-reference": "code", "D-body": "code", "D-arbitrate": "code",
    "E": "tests", "E1": "tests", "E1-setup": "tests", "E2": "tests", "E3": "tests", "E3-arbitrate": "tests",
    "E4": "tests",
    "F": "mutants", "F1": "mutants", "F1-wrong": "mutants", "F2": "mutants",
    "contract": "build", "G-build": "build",
    "G-validate": "validate", "validate": "validate",
    "local_runs": "tests",
}

# Direct flow (Step 3 runs 1-4): drafter roles and attempt stages.
DIRECT: dict[str, str] = {
    "spec": "spec", "tests": "tests", "implement": "code", "adversary": "mutants", "local_runs": "tests", "local": "tests",
    "build": "build", "validate": "validate", "novelty": "variety", "brief": "plan",
}

# Spec-compiled pipeline (scripts/research/pipeline.py) and replay (synth/replay.py).
RESEARCH: dict[str, str] = {
    "spec": "spec", "cases": "oracle", "reference": "code", "tests": "tests", "docker": "tests",
    "mutants": "mutants", "instruction": "instruction", "contract": "build", "task-build": "build",
    "task-validate": "validate", "faithful": "replay", "complete": "replay", "d7": "variety", "novelty": "variety",
}


def canonical(name: str, flow: str = "localflow") -> str:
    """The canonical step for a flow's own step name (raises on an unknown name, so mappings stay explicit)."""
    if name in STEPS:
        return name
    table = {"localflow": LOCALFLOW, "localflow-tuned": LOCALFLOW, "step3": DIRECT}.get(flow, RESEARCH)
    if name in table:
        return table[name]
    head = name.split("-")[0]
    if head in table:
        return table[head]
    raise KeyError(f"no canonical step for {flow} step {name!r}")


def order(step: str) -> int:
    return STEPS.index(step) if step in STEPS else len(STEPS)
