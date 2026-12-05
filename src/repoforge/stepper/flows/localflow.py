"""The LLM-first local flow (Step 3b/3c) as steps: one attempt = one grid cell, A -> G.

The step bodies are ``LocalFlow.s_*`` in ``drafting/local_flow/flow.py`` (the former ``_attempt``/``_realise`` cut
at their stages). This module declares each step's contract, the backup-idea loop and the routing, and runs an
attempt in batch (``run_attempt``, which ``LocalFlow.attempt`` and so ``factory generate --flow local`` use).

State keys (an attempt):

==================  ===========================================================================================
``brief``           the grid cell and constraints (input)
``attempt_id``      e.g. ``a01`` (input)
``attempt``         the ``LocalAttempt`` record (verdict, stage, reasons, ideas, tried, local runs, timings)
``adir``            the attempt's folder in the drafts run (brief.json, steps.jsonl, call records, attempt.json)
``calls_from``      index into the drafter's call list where this attempt started
``pack``            A: the ``ContextPack`` (API facts, importable names, anchors, style examples)
``ideas``           B: ranked ``Idea`` list (chosen first, then backups)
``idea_index``      which idea is being realised (0, 1, 2)
``idea``            the ``Idea`` being realised; ``idea_run``: its ``IdeaRun`` record
``base``            a pristine checkout of the pin for this idea; ``anchors``: the idea's anchors;
                    ``new_idents``: identifiers the idea adds
``api``/``api_view``     C1: ``ApiDraft`` and its plain view
``rules``/``rules_view`` C2: ``RulesDraft`` and its plain view
``cases``           C3 (then E, F): the ``Case`` list with visibility
``patterns``/``replaced``  Step 3c: C3a call patterns per rule; (rule, kind) pairs E3 already replaced
``d_fields``/``export_names``  D's prompt fields and the names the reference must export
``ref``             D (then E, F): ``RefResult`` (patch, edit overlay, candidates, stuck cases)
``tests``           E: the rendered test module
``wrong``           F: ``WrongPatch`` list (targeted then mechanical)
``instruction``     C4: the task text; ``contract_dir``: the written contract; ``package_dir``: the built package
``baseline_pass``   the repository's own tests passing at the pin (E2 regression baseline)
``failure``         the last ``IdeaFailed`` ({step, reason}); ``error``: a drafting / factory error text
``outcome``         ``success`` once the idea reached its verdict
``drafter_counters`` / ``drafter_calls``  the drafter's numbering and call list (so a restored session numbers
                    call records the same way)
==================  ===========================================================================================
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

from repoforge.stepper.core import Ctx, Engine, Flow, Loop, Step, StepResult

LOOP_STEPS = ("idea", "C1", "C2", "C3", "D", "E", "F", "C4", "contract", "G-build", "G-validate")


@dataclass
class Runtime:
    flow: Any  # drafting.local_flow.flow.LocalFlow
    runner: Any = None  # StepRunner for this attempt (made once ``adir`` exists)


def _reason(text: str) -> str:
    from repoforge.trace.reasons import classify

    return classify(text)


def _runner(ctx: Ctx) -> Any:
    rt: Runtime = ctx.rt
    if rt.runner is None:
        rt.runner = rt.flow.runner_for(ctx.state["attempt_id"], ctx.state["adir"])
    return rt.runner


# -- step bodies: thin wrappers over LocalFlow.s_* --------------------------------------------------

def _brief(ctx: Ctx) -> StepResult:
    ctx.rt.flow.s_brief(ctx.state)
    return StepResult("pass", metrics={"cell": ctx.state["brief"]["cell"]})


def _ground(ctx: Ctx) -> StepResult:
    ctx.rt.flow.s_ground(ctx.state)
    p = ctx.state["pack"]
    return StepResult("pass", metrics={"anchors": len(p.anchors), "tokens": p.tokens,
                                       "dropped_anchors": len(p.dropped_anchors)})


def _ideas(ctx: Ctx) -> StepResult:
    ctx.rt.flow.s_ideas(ctx.state, _runner(ctx))
    res = ctx.state["attempt"]
    return StepResult("pass", metrics={"ideas_passing": len(ctx.state["ideas"]), "rejected_by_code": res.ideas_rejected,
                                       "names": [i.name for i in ctx.state["ideas"]]})


def _idea(ctx: Ctx) -> StepResult:
    ctx.rt.flow.s_idea(ctx.state)
    i = ctx.state["idea_index"]
    return StepResult("pass", metrics={"idea": ctx.state["idea"].name, "index": i + 1,
                                       "anchors": [a.id for a in ctx.state["anchors"]]})


def _c1(ctx: Ctx) -> StepResult:
    ctx.rt.flow.s_c1(ctx.state, _runner(ctx))
    return StepResult("pass", metrics={"api_items": len(ctx.state["api"].items)})


def _c2(ctx: Ctx) -> StepResult:
    ctx.rt.flow.s_c2(ctx.state, _runner(ctx))
    return StepResult("pass", metrics={"rules": len(ctx.state["rules"].rules)})


def _c3(ctx: Ctx) -> StepResult:
    ctx.rt.flow.s_c3(ctx.state, _runner(ctx))
    cases = ctx.state["cases"]
    return StepResult("pass", metrics={"cases": len(cases), "public": sum(c.visibility == "public" for c in cases),
                                       "guards": sum(c.kind == "guard" for c in cases)})


def _d(ctx: Ctx) -> StepResult:
    ctx.rt.flow.s_d(ctx.state, _runner(ctx))
    ref = ctx.state["ref"]
    return StepResult("pass", metrics={"changed_lines": ref.size, "candidates": len(ref.candidates),
                                       "calls": ref.calls, "d_reruns": ctx.state["idea_run"].d_reruns})


def _e(ctx: Ctx) -> StepResult:
    ctx.rt.flow.s_e(ctx.state, _runner(ctx))
    run = ctx.state["idea_run"]
    return StepResult("pass", metrics={"cases": len(ctx.state["cases"]), "dropped": len(run.dropped),
                                       "arbitrations": len(run.arbitrations), "setup_fixes": len(run.setup_fixes),
                                       "reclassified": len(run.reclassified), "d_reruns": run.d_reruns})


def _f(ctx: Ctx) -> StepResult:
    ctx.rt.flow.s_f(ctx.state, _runner(ctx))
    w = ctx.state["wrong"]
    return StepResult("pass", metrics={"targeted": sum(x.kind == "targeted" for x in w),
                                       "mechanical": sum(x.kind == "mechanical" for x in w),
                                       "gap_fills": len(ctx.state["idea_run"].gap_fills)})


def _c4(ctx: Ctx) -> StepResult:
    ctx.rt.flow.s_c4(ctx.state)
    return StepResult("pass", metrics={"instruction_chars": len(ctx.state["instruction"])})


def _contract(ctx: Ctx) -> StepResult:
    ctx.rt.flow.s_contract(ctx.state)
    return StepResult("pass", metrics={"contract_dir": str(ctx.state["contract_dir"])})


def _build(ctx: Ctx) -> StepResult:
    ends = ctx.rt.flow.s_build(ctx.state)
    return StepResult("pass", metrics={"package_dir": str(ctx.state["package_dir"])},
                      next="verdict" if ends else None)


def _validate(ctx: Ctx) -> StepResult:
    if ctx.opts.get("skip_validation"):
        return StepResult("skip", None, "validation skipped in this debug session", next="verdict")
    ctx.rt.flow.s_validate(ctx.state)
    res = ctx.state["attempt"]
    return StepResult("pass", metrics={"verdict": res.verdict, "runs": (res.validation or {}).get("runs")},
                      next="verdict")


def _next_idea(ctx: Ctx) -> StepResult:
    f = ctx.state["failure"]
    again = ctx.rt.flow.s_next_idea(ctx.state)
    if again:
        return StepResult("pass", None, f"idea failed at {f['step']}; trying backup idea "
                                        f"{ctx.state['idea_index'] + 1}", next="idea")
    return StepResult("fail", _reason(f["reason"]), f"{f['step']}: {f['reason']}"[:2000], next="verdict")


def _verdict(ctx: Ctx) -> StepResult:
    st = ctx.state
    if "calls_from" not in st:  # the attempt never opened (an error in Brief): nothing to finish
        return StepResult("error", None, "the attempt did not open")
    if (ctx.opts.get("skip_validation") and st.get("outcome") is None and not st.get("failure")
            and not st.get("error") and st.get("package_dir")):
        res = st["attempt"]
        res.verdict, res.stage = "BUILT", "G-build"  # debug session: validation was skipped
        st["outcome"] = "success"
    ctx.rt.flow.s_verdict(st)
    res = st["attempt"]
    metrics = {"verdict": res.verdict, "stage": res.stage, "task_id": res.task_id, "calls": len(res.calls),
               "ideas_tried": len(res.tried)}
    if res.verdict in ("ACCEPTED", "BUILT"):
        return StepResult("pass", metrics=metrics)
    text = "; ".join(res.reasons[:3])[:2000]
    return StepResult("fail", _reason(text), text, metrics=metrics)


# -- the flow -------------------------------------------------------------------------------------

STEPS: list[Step] = [
    Step("brief", "Brief: open the attempt", "plan", ("brief", "attempt_id"), ("attempt", "adir", "calls_from"), _brief,
         wraps=("LocalFlow.s_brief",),
         passes="always passes (writes brief.json)",
         explain="The grid cell the planner chose (task type, area, rule kind, API surface, rule count) becomes one "
                 "attempt with its own folder in the drafts run.", editable=("brief",)),
    Step("A", "A: context pack", "study", ("attempt", "brief", "adir"), ("pack",), _ground,
         wraps=("grounding.build_pack",),
         passes="fails only for a bugfix cell (unsupported_cell: no reproduction step yet)",
         explain="Code reads the pinned repository and picks what the model may see: API facts, importable names, "
                 "up to a token budget of code anchors in the cell's area, and style examples from existing tests."),
    Step("B", "B: ideas (best-of-N)", "idea", ("attempt", "brief", "pack"), ("ideas", "idea_index"), _ideas,
         wraps=("LocalFlow._ideas", "StepRunner.run('B-idea')", "ideation.idea_problems", "ideation.idea_score"),
         model=True, loops="best-of-N candidates (8 by default), each with up to 3 tries; tries 2+ carry the exact "
                           "check errors; thinking on",
         passes="passes when at least one idea passes the code filters (tags match the cell, anchors exist, new "
                "names absent at the pin and not added upstream later, not a duplicate); else fail no_idea",
         explain="The model proposes feature ideas for the cell. Code rejects ideas that do not fit the cell, touch "
                 "unknown anchors, already exist upstream, or duplicate a task; the rest are ranked by a fixed "
                 "score. Up to 3 (the chosen one and 2 backups) go forward."),
    Step("idea", "Idea: start realising the next idea", "idea", ("ideas", "idea_index", "attempt", "pack"),
         ("idea", "idea_run", "base", "anchors", "new_idents", "outcome"), _idea,
         wraps=("LocalFlow.s_idea", "generation.edits.checkout"),
         passes="always passes (fresh checkout of the pin for this idea)",
         explain="Takes the next ranked idea and makes a pristine checkout of the pin to edit.",
         editable=("idea_index",)),
    Step("C1", "C1: API signatures", "spec", ("attempt", "idea", "pack", "anchors"), ("api", "api_view"), _c1,
         wraps=("StepRunner.run('C1-api')", "spec.api_problems"), model=True,
         loops="up to 3 tries; tries 2+ carry the exact check errors",
         passes="passes when the signatures check (forms, every new name covered, no existing name redefined); "
                "else fail signature_invalid / schema_invalid",
         explain="The model writes the exact public signatures the idea adds or changes. Code checks their form "
                 "against the idea and the pin.", editable=("idea",)),
    Step("C2", "C2: rules", "spec", ("attempt", "idea", "brief", "api_view"), ("rules", "rules_view"), _c2,
         wraps=("StepRunner.run('C2-rules')", "spec.rules_problems"), model=True,
         loops="up to 3 tries; thinking on",
         passes="passes when there are as many rules as the cell asks, each given/when/then with a concrete "
                "literal and no vague words; else fail rules_invalid",
         explain="The model states the behaviour as numbered given/when/then rules. These rules are the spec "
                 "everything after is checked against.", editable=("api",)),
    Step("C3", "C3: cases (oracle)", "oracle", ("attempt", "idea", "pack", "idea_run", "api", "api_view", "rules",
                                                 "rules_view", "brief", "anchors"), ("cases",), _c3,
         wraps=("StepRunner.run('C3-cases'|'C3-guards')", "LocalFlow._c3_structured (C3a-pattern, C3b-values, "
                "C3b-fill, C3b-one)", "spec.cases_problems", "structured.values_problems", "LocalFlow._pin_check"),
         model=True,
         loops="one call per rule (+ guards for change cells), each up to 3 tries; Step 3c: C3a pattern then C3b "
               "values per rule, boundary inputs by code (C3b-fill), pin check with up to 2 single-case repairs "
               "(C3b-one) per case, 3 rounds",
         passes="passes when every rule has its required case kinds with literal expectations; else fail "
                "missing_kind / non_literal_expectation / expr_invalid / duplicate_case / mocks_target / ...",
         explain="Each case is an input and its expected result. The model gives the expectations as literals; "
                 "code renders the Python and decides which cases are public (the reference sees them) and hidden.",
         editable=("rules",)),
    Step("D", "D: reference implementation", "code", ("attempt", "idea", "pack", "idea_run", "anchors", "cases",
                                                      "api_view", "rules_view", "base", "new_idents", "rules"),
         ("d_fields", "export_names", "ref"), _d,
         wraps=("LocalFlow._first_reference", "reference.draft_reference", "reference3c.draft_reference_v2",
                "StepRunner.run('D-reference'|'D-body')"), model=True, long=True,
         loops="best-of-N drafts (3; 6 with tuning all), each with up to 5 repair rounds against the public cases "
               "(stops after 3 rounds with identical failures); if every candidate stalls on the same cases, E3 "
               "arbitration of those cases once and one re-draft",
         passes="passes when one candidate passes every public case and its imports exist; else fail "
                "public_case_fail (stuck cases listed) / import_error / patch_not_applied",
         explain="The model writes the reference patch from the API, the rules and the PUBLIC cases only; code "
                 "applies it to the checkout and runs the public cases.", editable=("cases",)),
    Step("E", "E: settle the tests", "tests", ("attempt", "idea", "rules", "cases", "ref", "d_fields", "base",
                                               "export_names", "new_idents", "idea_run", "pack"),
         ("cases", "ref", "tests"), _e,
         wraps=("LocalFlow._settle", "render.render_module", "LocalChecker.run", "LocalFlow._fix_setup (E1-setup)",
                "LocalFlow._arbitrate (E3-arbitrate)", "LocalFlow._regression_lost"), model=True, long=True,
         loops="up to 12 settle rounds: nop and reference runs, E4 pin check, E1 setup repair (once per case), E3 "
               "arbitration (3 samples, majority) per failing case, reference re-drafts (at most 2) with hidden "
               "feedback or regression feedback; case drops limited to 20% and never the last of a (rule, kind)",
         passes="passes when the module collects, every behaviour case fails at the pin and passes with the "
                "reference, guards pass at the pin, and no existing test regresses; else fail collection_error / "
                "regression / arbitration_limit / rounds_exhausted",
         explain="The test module is rendered from the cases and run twice: on the unchanged pin (every feature "
                 "test must fail, guards must pass) and with the reference (everything must pass). Disputed cases "
                 "go to the arbiter.", editable=("cases",)),
    Step("F", "F: wrong patches", "mutants", ("attempt", "idea", "rules", "cases", "ref", "d_fields", "base",
                                              "export_names", "new_idents", "idea_run", "pack", "api_view", "tests"),
         ("wrong", "cases", "ref", "tests"), _f,
         wraps=("LocalFlow._wrong", "wrong.targeted (F1-wrong)", "wrong.mechanical", "C3-gap / C3b-one gap fills"),
         model=True, long=True,
         loops="one targeted wrong patch per rule (2 candidates for a 1-rule cell); up to 2 gap fills for wrong "
               "patches that survive, each followed by a full E settle; every patch re-checked against the final "
               "tests; mechanical mutants of the reference",
         passes="passes when at least 2 targeted wrong patches fail a feature test with an assertion and at least "
                "one mechanical mutant is killed; else fail mutant_survived",
         explain="Plausible wrong solutions: the model breaks one rule on purpose, code mutates the reference. The "
                 "tests must catch them, which shows the tests pin the rules."),
    Step("C4", "C4: instruction", "instruction", ("attempt", "idea", "brief", "api", "rules", "cases"),
         ("instruction",), _c4, wraps=("spec.render_instruction", "checks.instruction_leaks"),
         passes="passes when the leak check finds no answer lines in the instruction; else fail leak",
         explain="Code writes the task text from the API, the rules and the public cases. A leak check refuses "
                 "text that gives away the implementation."),
    Step("contract", "Contract: write and load", "build", ("attempt", "idea", "brief", "idea_run", "api", "rules",
                                                           "cases", "ref", "tests", "wrong", "instruction",
                                                           "api_view", "rules_view"), ("contract_dir",), _contract,
         wraps=("spec.write_contract", "contracts.loader.load_contract"),
         passes="passes when the contract is new and loads with the normal loader; else fail contract_error",
         explain="Writes contract.toml with the reference, tests, wrong patches and the local-flow data table, "
                 "then loads it exactly as `task build` will."),
    Step("G-build", "G: build the Harbor package", "build", ("attempt", "contract_dir"), ("package_dir", "outcome"),
         _build, wraps=("packaging.builder.build_package",), long=True,
         passes="passes when the package renders and calibrates in Docker (baseline passes, reference passes)",
         explain="The unchanged factory: render the Harbor task package and calibrate it in Docker."),
    Step("G-validate", "G: validate with Harbor", "validate", ("attempt", "package_dir"), ("outcome",), _validate,
         wraps=("packaging.validate.validate_package",), long=True, harbor=True,
         passes="passes when Harbor says ACCEPTED: oracle 1, nop 0, every wrong patch 0, oracle repeat 1; else fail "
                "harbor_oracle_fail / harbor_nop_pass / wrong_patch_pass / repeat_disagree",
         explain="The unchanged factory's acceptance: Harbor runs the oracle, a no-op, each wrong patch and an "
                 "oracle repeat."),
    Step("next-idea", "Backup idea?", "idea", ("failure", "attempt", "idea_run", "idea_index", "adir", "ideas"),
         ("idea_index", "failure"), _next_idea, wraps=("LocalFlow.s_next_idea",),
         passes="passes (and loops back to Idea) when a backup idea is left; fails when all 3 were tried",
         explain="When an idea fails anywhere from C1 to G, its record is kept, its contract or package is moved "
                 "aside, and the next backup idea is tried from C1."),
    Step("verdict", "Verdict", "validate", ("attempt", "failure", "error", "outcome", "idea_run", "calls_from", "adir",
                                            "package_dir"), ("outcome",), _verdict,
         wraps=("LocalFlow.s_verdict",), finally_=True,
         passes="passes when the attempt is ACCEPTED (or BUILT with validation off); fails with the stage and "
                "reason the attempt stopped at",
         explain="Always runs last: the attempt's verdict, its model calls, and attempt.json."),
]


# every model step builds its StepRunner from the attempt's id and folder
STEPS = [replace(s, reads=s.reads + tuple(k for k in ("attempt_id", "adir") if k not in s.reads)) if s.model else s
         for s in STEPS]


def _on_fail(step: Step, res: StepResult, state: dict[str, Any]) -> str | None:
    if step.id in LOOP_STEPS and state.get("failure"):
        return "next-idea"
    return None  # -> verdict


def _catch(step: Step, exc: BaseException, state: dict[str, Any]) -> StepResult | None:
    from repoforge.core.exceptions import RepoForgeError
    from repoforge.drafting.base import DraftingError, EndpointError
    from repoforge.drafting.local_flow.flow import IdeaFailed

    if step.id in ("verdict", "next-idea") or isinstance(exc, EndpointError):
        return None
    if isinstance(exc, IdeaFailed):
        state["failure"] = {"step": exc.step, "reason": exc.reason}
        return StepResult("fail", _reason(exc.reason), f"{exc.step}: {exc.reason}"[:2000])
    if isinstance(exc, (DraftingError, RepoForgeError)):
        text = f"{type(exc).__name__}: {exc}"
        state["error"] = text
        return StepResult("error", _reason(text), text[:2000])
    return None


def _before(rt: Runtime, state: dict[str, Any], restored: bool) -> None:
    if not restored:
        return
    d = rt.flow.drafter
    if "drafter_counters" in state:
        d.counters = dict(state["drafter_counters"])
    if "drafter_calls" in state:
        d.calls = list(state["drafter_calls"])
    if "adir" in state:
        rt.runner = rt.flow.runner_for(state["attempt_id"], state["adir"])
    if "base" in state and not state["base"].exists():
        from repoforge.generation.edits import checkout

        checkout(rt.flow.clone, rt.flow.repo.commit, state["base"])
    rt.flow.restore_ctx(state, rt.runner)


def _after(rt: Runtime, state: dict[str, Any]) -> None:
    f = rt.flow
    state["patterns"], state["replaced"], state["baseline_pass"] = f._patterns, f._replaced, f._baseline_pass
    state["drafter_counters"], state["drafter_calls"] = dict(f.drafter.counters), list(f.drafter.calls)


FLOW = Flow(
    id="localflow", name="LLM-first local flow (Step 3b/3c): one attempt",
    steps=STEPS,
    loops=[Loop("ideas", "backup ideas", ("idea", "C1", "C2", "C3", "D", "E", "F", "C4", "contract", "G-build",
                                          "G-validate", "next-idea"), "3 ideas (MAX_IDEAS)", "next-idea")],
    on_fail=_on_fail, catch=_catch, before=_before, after=_after,
    runtime=lambda state, opts: None,  # always given: Runtime(LocalFlow) built by the caller
)


def run_attempt(flow: Any, brief: dict[str, Any], attempt_id: str) -> Any:
    """Batch: one attempt through the stepper, no pauses (``LocalFlow.attempt``)."""
    from repoforge.stepper import entry

    state: dict[str, Any] = {"brief": brief, "attempt_id": attempt_id}
    entry.nested_engine(FLOW, state, rt=Runtime(flow), scope=attempt_id, runtime_opts=runtime_opts(flow)).run_batch()
    return state["attempt"]


def runtime_opts(flow: Any) -> dict[str, Any]:
    """What rebuilds this attempt's LocalFlow in a debug session ("Debug from here" on one of its steps)."""
    t = getattr(flow, "tuning", None)
    return {"tuning": getattr(t, "profile", None), "reference_best_of": getattr(t, "reference_best_of", None),
            "seed": flow.seed, "code_model": flow.code_model, "idea_candidates": flow.idea_candidates,
            "validate": flow.validate, "clone": str(flow.clone), "contract_roots": [str(p) for p in flow.contract_roots],
            "existing_ids": sorted(flow.existing_ids), "examples_root": str(flow.examples_root or "") or None,
            "drafts_run_dir": str(flow.drafter.run_dir), "run_id": flow.drafter.run_id,
            "work": str(flow.work), "contracts_out": str(flow.contracts_out), "tasks_out": str(flow.tasks_out),
            "evidence": str(flow.evidence),
            "model": getattr(flow.drafter.backends_for("idea")[0], "model", None)
            if hasattr(flow.drafter, "backends_for") else None}
