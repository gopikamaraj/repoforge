"""The spec-compiled flow (research Phases 0-3) as steps: IR spec -> reference -> cases -> tests -> Docker sanity ->
spec mutants -> instruction -> contract, then (debug sessions only) ``task build`` and ``task validate``.

The step bodies are the ``s_*`` functions of ``scripts/research/pipeline.py`` (its former ``_main`` cut at its
numbered stages, in the same order). ``pipeline.py``'s CLI runs them in batch through :func:`run_pipeline`; it ends
after ``contract`` with the script's exit code, exactly as before. ``task build`` and ``task validate`` stay their
own CLI commands; in a debug session they are the last two steps.

State keys:

================  ==========================================================================================
``argv``          the pipeline's arguments: spec path, ``--no-contract``, ``--max-wrong N``, ``--model`` (input)
``evidence_root`` where evidence goes (None: ``RESEARCH_EVIDENCE_ROOT`` or docs/research/phase0/evidence)
``contracts_root``where the contract goes (None: contracts/research-ir; a debug session uses its own folder)
``spec``          the spec path; ``feature``: the loaded, validated IR ``Feature``
``ev``            the evidence folder; ``record``: what becomes pipeline.json
``make_contract`` / ``max_wrong`` / ``t0``  options, and the start time for ``record["seconds"]``
``ref``           the reference ``CompileResult`` (patch, holes and their rungs, bindings, model record)
``cases``/``rows``     the interpreter-derived cases (with expected outcomes) and the differential rows
``tests``         the rendered test module
``kept``          killed spec mutants that can be wrong patches
``instruction``/``leaks``  the task text and the leak check's findings
``contract_dir`` / ``package_dir`` / ``validation``  the contract, the built package, Harbor's report
================  ==========================================================================================
"""

from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from repoforge.stepper.core import Ctx, Engine, Flow, Loop, Step, StepResult, StopFlow

REPO_ROOT = Path(__file__).resolve().parents[4]
PIPELINE = REPO_ROOT / "scripts" / "research" / "pipeline.py"


def load_pipeline() -> Any:
    """The research pipeline script as a module (it lives in scripts/, outside the package)."""
    name = "repoforge_research_pipeline"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PIPELINE)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {PIPELINE}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


@dataclass
class Runtime:
    mod: Any  # scripts/research/pipeline.py
    model: Any = None  # synth.model.LocalModel with --model (Phase 3)
    model_made: bool = False


def _model(ctx: Ctx) -> Any:
    rt: Runtime = ctx.rt
    if "--model" in ctx.state["argv"] and not rt.model_made:
        rt.model = ctx.opts["make_model"]() if ctx.opts.get("make_model") else rt.mod.make_model()
        rt.model_made = True
    return rt.model


def _spec(ctx: Ctx) -> StepResult:
    _model(ctx)  # the original created the model client before loading the spec
    ctx.rt.mod.s_spec(ctx.state, ctx.rt.model)
    f = ctx.state["feature"]
    return StepResult("pass", metrics={"feature": f.id, "ops": [o.op for o in f.ops], "api": len(f.api),
                                       "provenance": f.provenance})


def _reference(ctx: Ctx) -> StepResult:
    code = ctx.rt.mod.s_reference(ctx.state, _model(ctx))
    ref = ctx.state["ref"]
    metrics = {"rung": ctx.state["record"]["reference"]["rung"], "tries": ref.tried, "seconds": ref.seconds,
               "determinism": ref.determinism, "unresolved": ref.unresolved}
    if code is not None:
        raise StopFlow(code, f"reference unresolved: {ref.unresolved}"[:2000], metrics, "binding_missing")
    return StepResult("pass", metrics=metrics)


def _cases(ctx: Ctx) -> StepResult:
    ctx.rt.mod.s_cases(ctx.state)
    cases = ctx.state["cases"]
    return StepResult("pass", metrics={"cases": len(cases), "public": sum(c.public for c in cases),
                                       "guards": sum(c.plain for c in cases), "rows": len(ctx.state["rows"])})


def _tests(ctx: Ctx) -> StepResult:
    ctx.rt.mod.s_tests(ctx.state)
    return StepResult("pass", metrics={"lines": ctx.state["tests"].count("\n")})


def _sanity(ctx: Ctx) -> StepResult:
    ctx.rt.mod.s_sanity(ctx.state)
    d = ctx.state["record"]["docker"]
    bad = []
    if d["reference_failing"]:
        bad.append(f"the reference fails {len(d['reference_failing'])} test(s): {d['reference_failing'][:5]}")
    behaviour_passing = [t for t in d["pin_passing"] if "guard" not in t]
    status = "fail" if d["reference_failing"] else "pass"
    # the original script only records these; it does not stop. The step says so and goes on.
    return StepResult(status, "public_case_fail" if bad else None, "; ".join(bad) or None,
                      metrics={"pin": d["pin"], "reference": d["reference"], "pin_passing": len(d["pin_passing"]),
                               "pin_passing_non_guard": behaviour_passing[:10]},
                      next=None if status == "pass" else "mutants")


def _mutants(ctx: Ctx) -> StepResult:
    def each(entry: dict[str, Any]) -> None:
        ok = entry["outcome"] == "killed"
        ctx.substep(f"mutant {entry['id']}", "pass" if ok else ("skip" if entry["outcome"].startswith(
            ("equivalent", "identical")) else "fail"), None, entry["outcome"],
            kind=entry["kind"], rung=entry.get("rung"), counts=entry.get("counts"))

    ctx.rt.mod.s_mutants(ctx.state, _model(ctx), on_mutant=each)
    k = ctx.state["record"]["mutant_kill_rate"]
    return StepResult("pass", metrics=k)


def _instruction(ctx: Ctx) -> StepResult:
    ctx.rt.mod.s_instruction(ctx.state)
    leaks = ctx.state["leaks"]
    return StepResult("fail" if leaks else "pass", "leak" if leaks else None, "; ".join(leaks[:3]) or None,
                      metrics={"chars": len(ctx.state["instruction"]), "leaks": len(leaks)},
                      next="contract" if leaks else None)


def _certify(ctx: Ctx) -> StepResult:
    """Lean certificates of the tests' expected outcomes and of the killed wrong patches: an added check. It writes
    only ``<evidence>/lean/`` and the ``lean`` entry of pipeline.json; the contract and the package do not change."""
    from repoforge.lean import certify as lean_certify

    st = ctx.state
    if lean_certify.lake() is None:
        st["record"]["lean"] = {"status": "skipped", "why": "Lean (lake) is not installed"}
        return StepResult("skip", "lean_missing", "Lean (lake) is not installed; no certificates")
    kept = st.get("kept") or []
    out = Path(st["ev"]) / "lean"
    r = lean_certify.certify_into(st["feature"].id, Path(st["spec"]), st["tests"], [m["id"] for m in kept],
                                  {m["id"]: sorted(m.get("failing") or []) for m in kept}, out,
                                  killing_source="this run's Docker runs (mutants step)")
    keep = ("status", "certificates", "checked", "failed", "seconds", "module", "manifest", "why", "error",
            "unmodelled", "crosscheck_mismatches")
    st["record"]["lean"] = {k: r[k] for k in keep if k in r}
    metrics = dict(st["record"]["lean"])
    if r["status"] == "error":
        return StepResult("error", "lean_error", r.get("error"), metrics=metrics)
    if r["status"] == "uncertified":
        return StepResult("skip", "lean_unmodelled", f"outside the Lean model: {r.get('why')}", metrics=metrics)
    if r.get("failed"):
        return StepResult("fail", "certificate_failed",
                          "certificates that did not check: " + ", ".join(r["failed"][:10]), metrics=metrics)
    return StepResult("pass", metrics=metrics)


def _contract(ctx: Ctx) -> StepResult:
    code = ctx.rt.mod.s_contract(ctx.state, _model(ctx))
    if code != 0:
        why = ("instruction leaks" if ctx.state["leaks"] and ctx.state["make_contract"]
               else "fewer than 2 killed mutants; no contract")
        raise StopFlow(code, why)
    stop = bool(ctx.opts.get("pipeline_only")) or not ctx.state["make_contract"]
    cdir = ctx.state.get("contract_dir")
    return StepResult("pass", metrics={"contract_dir": str(cdir) if cdir else None,
                                       "wrong_patches": (ctx.state["record"].get("contract") or {}).get("wrong_patches")},
                      stop=stop, exit_code=0)


def _build(ctx: Ctx) -> StepResult:
    from repoforge.packaging.builder import build_package

    out = Path(ctx.opts.get("tasks_out") or (REPO_ROOT / ".repoforge" / "debug-tasks"))
    from repoforge.stepper.starts import full_clone

    clone = ctx.opts.get("clone") or full_clone(REPO_ROOT)
    built = build_package(ctx.state["contract_dir"], out, Path(ctx.opts["data_dir"]), clone=Path(clone))
    ctx.state["package_dir"] = built.package_dir
    cal = built.record.get("calibration") or {}
    return StepResult("pass", metrics={"package_dir": str(built.package_dir),
                                       "calibration": {k: v for k, v in cal.items() if k in ("verdict", "runs")}})


def _validate(ctx: Ctx) -> StepResult:
    from repoforge.packaging.validate import validate_package

    ev = Path(ctx.opts.get("validation_out") or (REPO_ROOT / ".repoforge" / "debug-validations"))
    report = validate_package(ctx.state["package_dir"], ev, Path(ctx.opts["data_dir"]))
    ctx.state["validation"] = {k: report[k] for k in ("verdict", "reasons", "evidence_dir", "validation_id",
                                                       "total_wall_seconds")}
    ctx.state["validation"]["runs"] = [{"label": x["label"], "reward": x["reward"].get("reward"), "checks": x["checks"]}
                                       for x in report["runs"]]
    text = "; ".join(report["reasons"])[:2000] or None
    if report["verdict"] != "ACCEPTED":
        from repoforge.trace.reasons import classify

        return StepResult("fail", classify(text or report["verdict"]), text or report["verdict"],
                          metrics=ctx.state["validation"])
    return StepResult("pass", metrics=ctx.state["validation"])


STEPS: list[Step] = [
    Step("spec", "Spec: load the IR", "spec", ("argv", "evidence_root"),
         ("spec", "feature", "ev", "record", "make_contract", "max_wrong", "t0"), _spec,
         wraps=("ir.load_feature", "pipeline.s_spec"),
         passes="passes when the spec loads and validates (graph, typed edges, catalogue); an invalid spec raises",
         explain="A person wrote the feature once as a typed IR spec: its public API, a fixture command and a "
                 "graph of operations. Code validates the graph. Everything after is derived from it.",
         editable=("spec_yaml", "argv")),
    Step("reference", "Reference: binding -> search -> model", "code", ("feature", "ev", "record", "argv", "spec"),
         ("ref",),
         _reference, wraps=("synth.compile.compile_feature", "the adapter's bindings (adapters/<repo>_bindings)",
                            "synth.llm_patch.run_rung (--model)"), model=True, long=True,
         loops="per binding, its holes are filled by enumerative search (up to 200 joint fillings per binding); "
               "with --model, holes left unresolved go to the model rung: up to 4 rounds, each answer applied and "
               "run against the public cases, the first failing case sent back",
         passes="passes when every hole is filled and the patch passes the spec's public cases; else the flow "
                "stops with exit 1 (binding_missing; with --model also rounds_exhausted / parse_error)",
         explain="Code compiles the spec into a patch: each operation has a code template (a binding) with named "
                 "holes; holes are filled by search over insertion points and variables in scope. The model is "
                 "only asked for what search cannot fill, and its answer counts only if the tests pass.",
         editable=("feature",)),
    Step("cases", "Cases: the interpreter decides expected results", "oracle", ("feature",), ("cases", "rows"),
         _cases, wraps=("synth.cases.derive_cases", "synth.cases.differential_rows", "ir.interpreter"),
         passes="always passes (deterministic); the interpreter is the oracle",
         explain="An independent interpreter of the IR (it imports no CLI library) computes, for each derived "
                 "input, the exact values, sources or error. Tests take their expected results only from it.",
         editable=("feature",)),
    Step("tests", "Tests: render the module", "tests", ("feature", "ev", "record", "cases", "rows"), ("tests",),
         _tests, wraps=("pipeline.render_module",),
         passes="always passes (deterministic); checked in the next step", editable=("cases",),
         explain="Code turns the cases into a pytest module: behaviour tests, guard tests (the same command "
                 "without the new keyword) and differential rows."),
    Step("sanity", "Docker sanity: pin and reference", "tests", ("feature", "ev", "record", "tests", "ref"), (),
         _sanity, wraps=("pipeline.run_tests",), long=True,
         passes="passes when every test passes with the reference; the original records the result and goes on, "
                "so a failure here is shown (public_case_fail) and the flow continues",
         explain="Runs the tests in Docker twice: on the unchanged pin (feature tests should fail, guards pass) "
                 "and with the reference applied (everything should pass).", editable=("tests",)),
    Step("mutants", "Spec mutants (wrong patches)", "mutants", ("feature", "ev", "record", "tests", "ref", "argv",
                                                                 "spec"),
         ("kept",), _mutants, wraps=("synth.mutants.mutants", "synth.mutants.equivalent",
                                     "synth.compile.compile_feature", "synth.llm_mutant.mutant_patch (--model)",
                                     "dockerrun.run_tests"), model=True, long=True,
         loops="one round per mutant: equivalence filter, compile through the bindings (or up to 4 model rounds "
               "with --model when no binding compiles it), then a Docker run",
         passes="always passes; per mutant: killed (kept), survived (mutant_survived), equivalent, identical, or "
                "did not compile (mutant_no_binding)",
         explain="Each wrong solution is the spec with one node changed (a flipped precedence, a shifted "
                 "boundary, a dropped check), compiled like the reference. A mutant is kept only if the tests "
                 "catch it."),
    Step("instruction", "Instruction", "instruction", ("feature", "ev", "record", "cases"), ("instruction", "leaks"),
         _instruction, wraps=("synth.instruction.render_instruction", "generation.checks.instruction_leaks"),
         passes="passes when the leak check finds nothing; else fail leak (the contract step then stops with exit 1)",
         explain="The task text the agent reads, rendered from the spec and the public cases in the adapter's "
                 "style; a leak check refuses answer lines."),
    Step("certify", "Lean certificates (test answers, wrong solutions)", "oracle",
         ("feature", "ev", "record", "tests", "kept", "spec"), ("lean",), _certify,
         wraps=("lean.certify.certify_into", "lean.spec_to_lean.generate", "lake env lean"),
         passes="passes when every certificate is checked by Lean's kernel with standard axioms only; skip when "
                "Lean is not installed or the spec is outside the Lean model; fail names the certificates that "
                "did not check (the flow goes on: the certificates are evidence, not part of the package)",
         explain="A second interpreter of the IR, written in Lean, recomputes every test's expected outcome and "
                 "proves it equal to the Python interpreter's; for each killed wrong patch it proves the spec "
                 "mutant differs on a test that caught it. Lean proves these about the spec, not about the "
                 "repository's code."),
    Step("contract", "Contract + pipeline.json", "build", ("feature", "ev", "record", "ref", "tests", "cases",
                                                           "instruction", "leaks", "kept", "spec", "make_contract",
                                                           "max_wrong", "t0", "contracts_root", "argv"),
         ("contract_dir",),
         _contract, wraps=("pipeline.s_contract",),
         passes="passes when at least 2 killed mutants exist (one per kind first, up to --max-wrong) and the "
                "instruction has no leaks; else the flow stops with exit 1",
         explain="Writes contract.toml with the reference, tests, chosen wrong patches, the spec and its "
                 "provenance, then pipeline.json. The batch script ends here."),
    Step("task-build", "task build (Harbor package)", "build", ("contract_dir",), ("package_dir",), _build,
         wraps=("packaging.builder.build_package",), long=True,
         passes="passes when the package renders and calibrates in Docker; a build error stops the step (error)",
         explain="The unchanged factory: the contract becomes a Harbor task package, calibrated in Docker."),
    Step("task-validate", "task validate (Harbor)", "validate", ("package_dir",), ("validation",), _validate,
         wraps=("packaging.validate.validate_package",), long=True, harbor=True,
         passes="passes when Harbor says ACCEPTED: oracle 1, nop 0, every wrong patch 0, oracle repeat 1",
         explain="Harbor runs the oracle, a no-op, every wrong patch and an oracle repeat."),
]

FLOW = Flow(
    id="spec_compiled", name="Spec-compiled flow (research Phases 0-3)", steps=STEPS,
    loops=[Loop("mutants", "one round per spec mutant", ("mutants",), "every mutant the operators generate",
                "mutants"),
           Loop("llm-rounds", "model rung rounds (--model)", ("reference", "mutants"), "4 rounds (synth.llm_patch)",
                "reference")],
    on_fail=lambda s, r, st: None,
    runtime=lambda state, opts: Runtime(load_pipeline()),
)


def run_pipeline(argv: list[str], module: Any | None = None) -> int:
    """Batch (``scripts/research/pipeline.py``): spec -> contract, no pauses; returns the script's exit code."""
    from repoforge.stepper import entry

    state: dict[str, Any] = {"argv": list(argv), "evidence_root": None, "contracts_root": None}
    rt = Runtime(module or load_pipeline())
    opts = {"pipeline_only": True}
    if entry.active() is not None:  # imported by another captured script: this flow's steps nest in its step
        return entry.nested_engine(FLOW, state, rt=rt, opts=opts, scope=Path(argv[0]).name if argv else None,
                                   runtime_opts={"pipeline_only": True}).run_batch()
    return entry.run_entry({"kind": "script", "path": "scripts/research/pipeline.py", "slug": "script-pipeline"},
                           list(argv), flow=FLOW, state=state, rt=rt, opts=opts)
