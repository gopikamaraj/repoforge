"""Stages 5-6: IR spec -> reference, tests, spec mutants, instruction, contract. Deterministic; no model.

Runs as steps through the stepper (repoforge.stepper.flows.spec_compiled): the same path a debug session
steps through. The step bodies are the s_* functions below, in the original order.

Usage: uv run --no-sync python scripts/research/pipeline.py <spec.ir.yaml> [--no-contract] [--max-wrong N] [--model]

Phase 3 (``--model``): the reference goes through the full ladder (binding, search, then the local model for what
they leave unresolved), and a spec mutant that no binding compiles gets a model-written patch (Stage 3 method: the
model edits the reference to implement the mutated spec; accepted only if it passes the mutated spec's tests and
fails one original test). Every artefact records its rung.

Writes docs/research/phase0/evidence/06/<id>/ (pipeline.json, test_feature.py, reference.diff, mutants/,
docker runs) and, unless --no-contract, contracts/research-ir/<id>/ (contract.toml + files + spec.ir.yaml).
Nothing under contracts/research-ir/ is edited by hand: re-run this script instead.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess

from repoforge.core.exceptions import RepoForgeError
from repoforge.stepper import capture  # complete capture (no-op outside a captured run)
import sys
import time
from pathlib import Path

from repoforge.adapters.click_bindings.dockerrun import run_tests
from repoforge.adapters.click_bindings.instruction_style import STYLE
from repoforge.adapters.click_bindings.tests_render import render_module
from repoforge.core.hashing import sha256_bytes
from repoforge.generation.checks import instruction_leaks
from repoforge.ir import load_feature
from repoforge.synth.cases import derive_cases, differential_rows
from repoforge.synth.compile import compile_feature
from repoforge.synth.instruction import render_instruction
from repoforge.synth.mutants import equivalent, mutants

ROOT = Path(__file__).resolve().parents[2]
PIN = ROOT / "workspace" / "click-pin"
SCRATCH = ROOT / "workspace" / "click-synth"
RULE_KIND = {
    "extension": "output-format","conflict": "cross-parameter", "require_together": "cross-parameter", "accumulate": "boundary",
             "validate": "boundary", "format_error": "error-format", "parse": "parsing",
             "resolve_precedence": "source-precedence", "record_state": "state",
             # Phase 1 operations, mapped onto the contract schema's existing rule kinds
             "help_fragment": "output-format", "activate": "parsing", "declare_check": "compatibility",
             "merge": "cross-parameter",
             "transform": "parsing"}  # Phase 5: value normalisation, as parse (no earlier spec has a transform)


def toml_str(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def toml_list(xs: list[str]) -> str:
    return "[" + ", ".join(toml_str(x) for x in xs) + "]"


def foreign_containers() -> list[str]:
    out = subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True).stdout.split()
    return [n for n in out if not n.startswith("research-")]


def _trace_record(ev: Path, record: dict, with_model: bool) -> None:
    """REPOFORGE_TRACE=1: the record just written, as the same step events a backfill makes (files linked by hash)."""
    from repoforge.trace import live

    imp = live.research(ROOT, os.environ.get("REPOFORGE_TRACE_FLOW") or ("phase3" if with_model else "phase0"))
    if imp is not None:
        imp.pipeline(ev, record)
        live.link_rounds(imp)


def main(argv: list[str]) -> int:
    from repoforge import trace

    refuse_model_with_replay(argv)
    if "--env-file" in argv[:-1]:
        from repoforge.drafting.settings import use_env_file

        use_env_file(argv[argv.index("--env-file") + 1])
        os.environ.pop("P4_ENV_FILE", None)
    flow = os.environ.get("REPOFORGE_TRACE_FLOW") or ("phase3" if "--model" in argv else "phase0")
    try:
        with trace.run(flow=flow, prompt_doc="scripts/research/pipeline.py", settings={"argv": argv}):
            if trace.enabled():
                f = load_feature(Path(argv[0]))
                trace.unit("spec", f.id, unit_id=f"{trace.current_run_id()}:spec:{f.id}")
            return _main(argv)
    except RepoForgeError as exc:  # e.g. no model endpoint: one message, no traceback
        print(f"error [{exc.code}]: {exc.message}", file=sys.stderr)
        return exc.exit_code


def refuse_model_with_replay(argv: list[str]) -> None:
    """``--advisor log:...`` is a replay: it never calls a model, so ``--model`` (the model rung) is refused with it."""
    advisor = argv[argv.index("--advisor") + 1] if "--advisor" in argv[:-1] else ""
    if advisor.startswith("log:") and "--model" in argv:
        raise SystemExit("--advisor log:<record> replays with no model; remove --model")


def _main(argv: list[str]) -> int:
    """Batch: the spec-compiled flow through the stepper, to the contract (``repoforge.stepper.flows.spec_compiled``).
    A debug session runs the same steps one at a time, and can go on to ``task build`` and ``task validate``."""
    from repoforge.stepper.flows.spec_compiled import run_pipeline

    return run_pipeline(argv, sys.modules[__name__])


# -- the steps (state ``st``; see repoforge.stepper.flows.spec_compiled for the keys) ----------------------

def make_model() -> object:
    """Phase 3 (``--model``): the local model client."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from p3_common import model as _make

    return _make()


def advisor_opts(argv: list[str], f, spec: Path) -> dict | None:  # noqa: ANN001
    """Phase 4 (``--advisor <model|heuristic|random>``): the advisor rung's ranker, budgets and context.

    ``--advisor log:<pipeline.json>[,<more.json>]`` replays a model-ranked run's answers from its record(s) with no
    model (``repoforge.advisor.logranker``); it stops on any question the record does not hold."""
    if "--advisor" not in argv:
        return None
    from repoforge.advisor.controller import Budget
    from repoforge.advisor.rankers import AdvisorClient, HeuristicRanker, ModelRanker, RandomRanker

    name = argv[argv.index("--advisor") + 1]
    if name == "model":
        runs = ROOT / "runs" / "model" / "phase4" / os.environ.get("P4_STAGE", "04")
        # Phase 5: one call log for the whole phase (ADVISOR_CALLS_LOG), so its line count is the phase's call cap
        log = Path(os.environ["ADVISOR_CALLS_LOG"]) if os.environ.get("ADVISOR_CALLS_LOG") else runs / "model-calls.jsonl"
        client = AdvisorClient(os.environ.get("P4_ENV_FILE") or None,
                               ROOT / "workspace" / "p4-drafts", log,
                               budget=int(os.environ.get("P4_CALLS", "1000")), lock=ROOT / "workspace" / "p4-model.lock")
        ranker = ModelRanker(client)
    elif name.startswith("log:"):  # release: replay a model-ranked run's answers from its record(s), no model
        from repoforge.advisor.logranker import LogRanker

        ranker = LogRanker([Path(p) for p in name[4:].split(",") if p])
    else:
        ranker = RandomRanker(20261201) if name == "random" else HeuristicRanker()
    pin = subprocess.run(["git", "-C", str(PIN), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    compiles = int(os.environ.get("ADVISOR_COMPILES", "25"))  # Phase 5 (P5-D*): 40 with stacking
    return {"ranker": ranker, "budget": Budget(compiles=compiles, questions=12),
            "strict": os.environ.get("ADVISOR_STRICT", "0") == "1",  # Phase 5 Stage 3: guard tests in the loop
            "context": {"spec": spec.as_posix(), "commit": pin, "parent": pin}}


def output_roots(st: dict) -> tuple[Path, Path]:
    """(evidence root, contracts root). A run that asks a model writes both under the git-ignored runs folder, so it
    never overwrites committed evidence or contracts; without a model they are the committed places, as before."""
    argv = st["argv"]
    advisor = argv[argv.index("--advisor") + 1] if "--advisor" in argv[:-1] else ""
    runs = ROOT / "runs" / "model" / "ladder" if "--model" in argv or advisor == "model" else None
    return (Path(st.get("evidence_root") or os.environ.get("RESEARCH_EVIDENCE_ROOT")
                 or (runs / "evidence" if runs else ROOT / "docs" / "research" / "phase0" / "evidence")),
            Path(st.get("contracts_root") or os.environ.get("RESEARCH_CONTRACTS_ROOT")
                 or (runs / "contracts" if runs else ROOT / "contracts" / "research-ir")))


def s_spec(st, model) -> None:  # noqa: ANN001
    """Load and validate the IR spec; open the evidence folder and the record."""
    argv = st["argv"]
    spec = Path(argv[0])
    st["make_contract"] = "--no-contract" not in argv
    st["max_wrong"] = int(argv[argv.index("--max-wrong") + 1]) if "--max-wrong" in argv else 4
    st["t0"] = time.monotonic()
    f = load_feature(spec)
    evroot = output_roots(st)[0]
    ev = evroot / os.environ.get("RESEARCH_PIPELINE_SUBDIR", "06") / f.id
    ev.mkdir(parents=True, exist_ok=True)
    record: dict = {"feature": f.id, "spec": spec.as_posix(), "spec_provenance": f.provenance,
                    "foreign_containers_at_start": foreign_containers()}
    st["spec"], st["feature"], st["ev"], st["record"] = spec, f, ev, record


def s_reference(st, model) -> int | None:  # noqa: ANN001
    """1. reference: binding -> search (-> model with --model). Returns 1 when unresolved (the flow stops)."""
    from repoforge.adapters.click_bindings.llm_hooks import ClickHooks

    f, ev, record = st["feature"], st["ev"], st["record"]
    advisor = advisor_opts(st["argv"], f, st["spec"])  # Phase 4: --advisor <model|heuristic|random>
    ladder = ("binding", "search") + (("advisor",) if advisor else ()) + (("llm",) if model is not None else ())
    ref = compile_feature(f, PIN, SCRATCH, ladder=ladder, model=model,
                          llm_opts={"stage": "7", "attempt": f"task-{f.id}", "hooks": ClickHooks(rows=40),
                                    **(advisor or {})})
    record["reference"] = {"produced": ref.patch is not None, "tries": ref.tried, "seconds": ref.seconds,
                           "determinism": ref.determinism, "holes": ref.holes, "unresolved": ref.unresolved,
                           "rung": ref.rung if (model is not None or advisor) else
                           ("deterministic+search" if ref.patch else "unresolved"), "llm": ref.llm}
    if advisor:
        record["reference"]["advisor"] = ref.advisor
    st["ref"] = ref
    (ev / "reference-synthesis-log.txt").write_text("\n".join(ref.log) + "\n", encoding="utf-8", newline="\n")
    if ref.patch is None:
        print("reference unresolved", ref.unresolved)
        (ev / "pipeline.json").write_text(json.dumps(record, indent=1), encoding="utf-8", newline="\n")
        _trace_record(ev, record, model is not None)
        return 1
    (ev / "reference.diff").write_text(ref.patch, encoding="utf-8", newline="\n")
    return None


def s_cases(st) -> None:  # noqa: ANN001
    """2a. cases: the interpreter derives every case's expected outcome (the oracle), plus differential rows."""
    f = st["feature"]
    st["cases"] = derive_cases(f)
    st["rows"] = differential_rows(f)
    _capture_cases(st["cases"], st["rows"])


def _capture_cases(cases, rows) -> None:  # noqa: ANN001
    """Complete capture: per case, its derivation rule (op, kind, label), public or hidden, guard or not, the
    invocation, and the interpreter's result (values with their sources, or the error and the op that raised it)."""
    from repoforge.stepper import capture

    if not capture.active():
        return
    def one(c):  # noqa: ANN001, ANN202
        o = c.outcome
        return {"case_id": c.case_id, "op": c.op_id, "rule": c.kind, "label": c.label,
                "visibility": "public" if c.public else "hidden", "guard": c.plain,
                "input": {"argv": list(c.inv.argv), "env": dict(c.inv.env), "config": dict(c.inv.config),
                          "defaults": {k: repr(v) for k, v in dict(c.inv.defaults).items()},
                          "typed": list(c.inv.input)},
                "result": None if o is None else {
                    "values": {k: repr(v) for k, v in (o.values or {}).items()} if o.values is not None else None,
                    "sources": o.sources, "error": None if o.error is None else {
                        "class": o.error.error_class, "op": o.error.op_id, "param": o.error.param,
                        "exit_code": o.error.exit_code, "message": o.error.message},
                    "exit": None if o.exit is None else {"kind": o.exit.kind, "param": o.exit.param},
                    "prompts": list(o.prompts)}}
    capture.decision("tests.cases", candidates=[one(c) for c in cases], chosen=[c.case_id for c in cases if c.public],
                     why="derived by synth.cases (boundary / pair / source / conflict rules per op); expected results "
                         "from the IR interpreter; public cases are shown in the instruction, the rest are hidden")
    capture.decision("tests.differential", candidates=[one(c) for c in rows], chosen=None,
                     why="seeded differential rows (synth.cases.differential_rows, seed 20261125)", seed=20261125)


def s_tests(st) -> None:  # noqa: ANN001
    """2b. tests: render the test module from the cases."""
    f, ev, record, cases, rows = st["feature"], st["ev"], st["record"], st["cases"], st["rows"]
    tests = render_module(f, cases, rows)
    (ev / "test_feature.py").write_text(tests, encoding="utf-8", newline="\n")
    record["tests"] = {"derived_cases": len(cases), "public": sum(c.public for c in cases),
                       "guards": sum(c.plain for c in cases), "differential_rows": len(rows),
                       "provenance": "deterministic"}
    st["tests"] = tests


def s_sanity(st) -> None:  # noqa: ANN001
    """3. Docker sanity: the tests at the pin and with the reference."""
    f, ev, record, tests, ref = st["feature"], st["ev"], st["record"], st["tests"], st["ref"]
    pin_run = run_tests({"test_feature.py": tests}, None, keep=ev / "run-pin")
    ref_run = run_tests({"test_feature.py": tests}, ref.patch, keep=ev / "run-reference")
    record["docker"] = {"pin": pin_run.counts(), "reference": ref_run.counts(),
                        "pin_passing": sorted(k for k, v in pin_run.outcomes.items() if v == "passed"),
                        "reference_failing": sorted(k for k, v in ref_run.outcomes.items() if v != "passed")}
    print(f.id, "pin", pin_run.counts(), "reference", ref_run.counts(), flush=True)


def advisor_mutant(f, m, reference: str, advisor: dict) -> tuple[str | None, dict]:  # noqa: ANN001
    """Phase 4 (P4-D12): the advisor rung for a spec mutant. It starts from the reference applied at the pin (as E4
    does) and runs on the mutated spec; a candidate is accepted iff the mutated spec's tests pass and an original test
    fails. The wrong patch is the reference plus the advisor's edit, as a diff from the pin."""
    import hashlib as _h

    if str(Path(__file__).resolve().parent) not in sys.path:  # the stepper flow imports this module from elsewhere
        sys.path.insert(0, str(Path(__file__).resolve().parent))
    from p4_mutants import MutantOracle, reference_tree

    from repoforge.adapters.click_bindings import advisor as A
    from repoforge.advisor.run import advise
    from repoforge.synth.compile import git_diff_patch

    tree = reference_tree(f"pipeline-{f.id}-{_h.sha1(reference.encode()).hexdigest()[:8]}", PIN, reference)
    orc = MutantOracle(tree, f, m.feature)
    try:
        adv = advise(m.feature, tree, A, advisor["ranker"], budget=advisor["budget"], oracle=orc,
                     scratch=ROOT / "workspace" / "p4-mco" / "_scratch" / f"pipeline-{f.id}",
                     context={**advisor.get("context", {}), "mutant": m.id, "checkout": str(tree.resolve()),
                              "adapter": "click"})
    finally:
        orc.close()
    if not adv.files:
        return None, adv.record
    ref_paths = [ln[6:] for ln in reference.splitlines() if ln.startswith("+++ b/")]
    files = {p: (tree / p).read_text(encoding="utf-8") for p in ref_paths if (tree / p).is_file()}
    files.update(adv.files)
    return git_diff_patch(PIN, files, SCRATCH), adv.record


def mutant_advisor(advisor: dict) -> dict:
    """Phase 5 (P5-D7): the mutants' advisor ranker. ``ADVISOR_MUTANT_RANKER=heuristic`` answers the mutants' questions
    in code (no model calls), so the phase's call cap goes to references; the default keeps the reference's ranker."""
    name = os.environ.get("ADVISOR_MUTANT_RANKER", "")
    if not name or name == getattr(advisor.get("ranker"), "name", ""):
        return advisor
    from repoforge.advisor.rankers import HeuristicRanker, RandomRanker

    return {**advisor, "ranker": RandomRanker(20261201) if name == "random" else HeuristicRanker()}


def s_mutants(st, model, on_mutant=None) -> None:  # noqa: ANN001
    """4. spec mutants: compile each through the same bindings (or the model with --model); keep the killed ones."""
    f, ev, record, tests, ref = st["feature"], st["ev"], st["record"], st["tests"], st["ref"]
    # Phase 4 (P4-D22): rebuilt from argv, not kept in the step state (a ranker object cannot be checkpointed)
    advisor = advisor_opts(st["argv"], f, st["spec"])
    kept: list[dict] = []
    allm: list[dict] = []
    (ev / "mutants").mkdir(exist_ok=True)
    for m in mutants(f):
        with capture.substep("mutant", m.id) as _ms:
            _ms.input("mutated_spec", m.feature.model_dump(mode="json"))
            _ms.input("change", {"kind": m.kind, "node": m.node, "breaks": m.breaks})
            try:
                eq = equivalent(f, m.feature)  # Phase 1 Stage 2.6: drop mutants the interpreter cannot tell apart
                if eq["equivalent"]:
                    allm.append({"id": m.id, "kind": m.kind, "node": m.node, "breaks": m.breaks, "compiled": False,
                                 "outcome": "equivalent (filtered before compiling)", "equivalence": eq})
                    print(" mutant", m.id, "equivalent: filtered", flush=True)
                    if on_mutant:
                        on_mutant(allm[-1])
                    continue
                res = compile_feature(m.feature, PIN, SCRATCH)
                mrung = res.rung if res.patch else "unresolved"
                mllm = None
                madv = None
                if res.patch is None and advisor and os.environ.get("ADVISOR_MUTANT_FROM_PIN", "1") != "0":
                    # Phase 5 (P5-D9): the mutated spec compiled from the pin by the advisor alone, as a reference is
                    # (a spec that declares keywords is stacked into a bundle). The kill check below keeps it only
                    # if an original test fails.
                    pin_res = compile_feature(m.feature, PIN, SCRATCH, ladder=("advisor",),
                                              llm_opts={**mutant_advisor(advisor), "strict": False})
                    if pin_res.patch is not None:
                        res, madv = pin_res, {**(pin_res.advisor or {}), "from": "pin"}
                        mrung = pin_res.rung
                if res.patch is None and advisor:  # Phase 4 ladder: the advisor writes the wrong solution
                    res.patch, madv = advisor_mutant(f, m, ref.patch, mutant_advisor(advisor))
                    if res.patch is not None:  # Phase 5: a stacked bundle is the bundle rung
                        mrung = "bundle" if ((madv or {}).get("winner") or {}).get("template") == "bundle" else "advisor"
                # Phase 5 (P5-D7): ADVISOR_MUTANT_WRITER=0 keeps the Phase 3 writer for references only (call cap)
                if res.patch is None and model is not None and os.environ.get("ADVISOR_MUTANT_WRITER", "1") != "0":
                    from repoforge.adapters.click_bindings.llm_hooks import ClickHooks, src_rel
                    from repoforge.synth.compile import read_pristine, src_root, git_diff_patch
                    from repoforge.synth.llm_mutant import mutant_patch

                    mr = mutant_patch(f, m.feature, ref.patch, read_pristine(PIN), ClickHooks(rows=40), model, PIN,
                                      src_root(PIN), src_rel, stage="7", attempt=f"task-{f.id}-{m.id}",
                                      change=m.breaks)
                    mllm = {"accepted": mr.accepted, "why": mr.why, "fails_original": mr.fails_original,
                            "rounds": mr.rung.rounds, "calls": mr.rung.calls, "tokens_in": mr.rung.tokens_in,
                            "tokens_out": mr.rung.tokens_out, "prompt_sha256": mr.rung.prompt_sha256, "log": mr.rung.log}
                    if mr.accepted and mr.files:
                        res.patch = git_diff_patch(PIN, mr.files, SCRATCH)
                        mrung = "llm"
                entry = {"id": m.id, "kind": m.kind, "node": m.node, "breaks": m.breaks, "compiled": res.patch is not None,
                         "determinism": res.determinism, "tries": res.tried, "unresolved": res.unresolved,
                         "rung": mrung, "llm": mllm, "advisor": madv,
                         "equivalence": {k: v for k, v in eq.items() if k != "first_difference"}}
                if res.patch is not None and res.patch == ref.patch:
                    entry["outcome"] = "identical to the reference patch (no behavioural difference in code)"
                elif res.patch is not None:
                    r = run_tests({"test_feature.py": tests}, res.patch, keep=ev / "mutants" / m.id)
                    failing = sorted(k for k, v in r.outcomes.items() if v != "passed")
                    entry.update(applied=r.applied, counts=r.counts(), failing=failing,
                                 outcome="killed" if failing and r.applied else "survived")
                    (ev / "mutants" / f"{m.id}.diff").write_text(res.patch, encoding="utf-8", newline="\n")
                    if entry["outcome"] == "killed":
                        kept.append({**entry, "patch": res.patch})
                else:
                    entry["outcome"] = "did not compile (unresolved hole)"
                allm.append(entry)
                print(" mutant", m.id, entry["outcome"], entry.get("counts", ""), flush=True)
                if on_mutant:
                    on_mutant(entry)
            finally:
                _mutant_done(_ms, allm, m.id)
    record["mutants"] = allm
    compiled = [m for m in allm if m["compiled"] and m["outcome"] != "identical to the reference patch "
                                                                     "(no behavioural difference in code)"]
    record["mutant_kill_rate"] = {"compiled_and_different": len(compiled),
                                  "killed": sum(1 for m in compiled if m["outcome"] == "killed"),
                                  "generated": len(allm),
                                  "filtered_equivalent": sum(1 for m in allm if m["outcome"].startswith("equivalent")),
                                  "no_binding": sum(1 for m in allm if m["outcome"].startswith("did not compile")),
                                  "survived": sum(1 for m in compiled if m["outcome"] == "survived")}
    st["kept"] = kept


def _mutant_done(node, allm, mid) -> None:  # noqa: ANN001
    """The mutant's record (equivalence check, compile path and rung, patch, run, killing tests) on its sub-step."""
    if not allm or allm[-1].get("id") != mid:
        return
    e = allm[-1]
    node.output("record", e)
    out = e.get("outcome", "")
    node.metrics.update(outcome=out, rung=e.get("rung"), killing_tests=(e.get("failing") or [])[:20])
    if out == "survived":
        node.fail("mutant_survived", "the tests pass with this wrong patch")
    elif out.startswith("did not compile"):
        node.fail("mutant_no_binding", out)
    elif out.startswith(("equivalent", "identical")):
        node.set("skip", None, out)


def s_instruction(st) -> None:  # noqa: ANN001
    """5. instruction: rendered from the spec and the public cases; leak check."""
    f, ev, record, cases = st["feature"], st["ev"], st["record"], st["cases"]
    instruction = render_instruction(f, cases, STYLE, transform_rules=st.get("transform_rules", True))
    leaks = instruction_leaks(instruction)
    from repoforge.stepper import capture

    capture.record("instruction.leak_check", leaks=leaks, verdict="pass" if not leaks else "fail")
    record["instruction"] = {"leaks": leaks, "provenance": "deterministic"}
    (ev / "instruction.md").write_text(instruction, encoding="utf-8", newline="\n")
    st["instruction"], st["leaks"] = instruction, leaks


def s_contract(st, model) -> int:  # noqa: ANN001
    """6. contract (unless --no-contract), then pipeline.json. Returns the script's exit code."""
    f, ev, record, ref, tests, cases = st["feature"], st["ev"], st["record"], st["ref"], st["tests"], st["cases"]
    instruction, leaks, kept, spec = st["instruction"], st["leaks"], st["kept"], st["spec"]
    make_contract, max_wrong, t0 = st["make_contract"], st["max_wrong"], st["t0"]
    if make_contract:
        if leaks:
            print("instruction leaks:", leaks)
            return 1
        # prefer one wrong patch per kind, then fill up
        chosen: list[dict] = []
        for m in kept:
            if m["kind"] not in {c["kind"] for c in chosen}:
                chosen.append(m)
        for m in kept:
            if len(chosen) >= max_wrong:
                break
            if m not in chosen:
                chosen.append(m)
        chosen = chosen[:max_wrong]
        capture.decision("build.wrong_patches", candidates=[{"id": m["id"], "kind": m["kind"],
                                                              "verdict": "chosen" if m in chosen else "not chosen"}
                                                             for m in kept], chosen=[m["id"] for m in chosen],
                         why=f"one killed mutant per kind first, then fill up to --max-wrong {max_wrong}")
        if len(chosen) < 2:
            print("fewer than 2 killed mutants; no contract")
            (ev / "pipeline.json").write_text(json.dumps(record, indent=1), encoding="utf-8", newline="\n")
            _trace_record(ev, record, model is not None)
            return 1
        cdir = output_roots(st)[1] / f.id
        if cdir.exists():
            shutil.rmtree(cdir)
        (cdir / "wrong").mkdir(parents=True)
        (cdir / "instruction.md").write_text(instruction, encoding="utf-8", newline="\n")
        (cdir / "reference.diff").write_text(ref.patch, encoding="utf-8", newline="\n")
        (cdir / "test_feature.py").write_text(tests, encoding="utf-8", newline="\n")
        spec_bytes = spec.read_bytes().replace(b"\r\n", b"\n")
        (cdir / "spec.ir.yaml").write_bytes(spec_bytes)
        api_surface = "new-type" if any(a.kind == "new_type" for a in f.api) else "new-parameter"
        area = "types" if api_surface == "new-type" else "core-parsing"
        kinds = sorted({RULE_KIND[o.op] for o in f.ops if o.op in RULE_KIND})
        # Stage 7: a help test on a parameter without the new keyword also passes at the pin (a guard)
        has_guards = any(c.plain for c in cases) or bool(record["docker"]["pin_passing"])
        lines = [
            "# Generated by scripts/research/pipeline.py from spec.ir.yaml (Phase 0 research track). Do not edit:",
            "# change the spec, the bindings or the generators and re-run the pipeline.",
            'schema_version = "repoforge-contract/1"',
            'instruction = "instruction.md"',
            'reference_patch = "reference.diff"',
            'feature_tests = "test_feature.py"',
            "",
            "[repo]",
            'url = "https://github.com/pallets/click"',
            f"tag = {toml_str(f.repo.tag)}",
            f"commit = {toml_str(f.repo.commit)}",
            f"adapter = {toml_str(f.repo.adapter)}",
            "",
            "[task]",
            f"id = {toml_str(f.id)}",
            f"title = {toml_str(f.title)}",
            f"type = {toml_str(f.kind)}",
            f"description = {toml_str(' '.join(f.summary.split()))}",
            'difficulty = "medium"',
            "expert_time_estimate_min = 30",
            "junior_time_estimate_min = 120",
            'keywords = ["click", "python", "cli", "feature", "ir-generated"]',
        ]
        if has_guards:
            lines.append('guard_note = "Guard tests run the same command (or help record) without the new keyword '
                         'and check that click behaves exactly as before."')
        lines += ["", "[task.variation]", f"area = {toml_str(area)}", f"rule_kinds = {toml_list(kinds)}",
                  f"api_surface = {toml_str(api_surface)}", "", "[task.public_prior_attempt]",
                  "# Novelty and contamination checked by repoforge.generation.novelty (evidence/06-tasks.md).",
                  'kind = "none"', "urls = []", ""]
        for m in chosen:
            path = f"wrong/{m['id']}.diff"
            (cdir / path).write_text(m["patch"], encoding="utf-8", newline="\n")
            named = [t for t in m["failing"] if not t.startswith("test_differential")] or m["failing"]
            lines += ["[[wrong_patches]]", f"id = {toml_str(m['id'])}", f"path = {toml_str(path)}",
                      f"breaks = {toml_str('Spec mutant (' + m['kind'] + ', node ' + m['node'] + '): ' + m['breaks'])}",
                      f"expect_failing = {toml_list(named[:3])}", ""]
        lines += ["[resources]", "cpus = 2", "memory_mb = 4096", "agent_timeout_sec = 1800",
                  "verifier_timeout_sec = 600", "build_timeout_sec = 900", "",
                  "[extensions.repoforge_ir]", 'path = "spec.ir.yaml"', f"sha256 = {toml_str(sha256_bytes(spec_bytes))}",
                  f"spec_provenance = {toml_str(f.provenance)}",
                  f"reference_provenance = {toml_str(record['reference']['rung'])}",
                  'tests_provenance = "deterministic"', 'instruction_provenance = "deterministic"',
                  f"wrong_patches_provenance = {toml_list(sorted({m.get('rung') or 'deterministic+search' for m in chosen}))}",
                  f"determinism_ratio = {ref.determinism['ratio']}"]
        if model is not None:  # Phase 3: an llm artefact records the model, seed, prompts and rounds
            from repoforge.synth.model import SEED

            lines += [f"llm_model = {toml_str(model.model)}", f"llm_seed = {SEED}",
                      f"llm_reference_rounds = {(ref.llm or {}).get('rounds', 0)}",
                      f"llm_reference_prompts = {toml_list((ref.llm or {}).get('prompt_sha256', []))}"]
        lines.append("")
        (cdir / "contract.toml").write_text("\n".join(lines), encoding="utf-8", newline="\n")
        try:
            rel = cdir.relative_to(ROOT).as_posix()
        except ValueError:  # a debug session writes its contract outside the repository's contracts/
            rel = cdir.as_posix()
        record["contract"] = {"dir": rel, "wrong_patches": [m["id"] for m in chosen]}
        st["contract_dir"] = cdir
    record["seconds"] = round(time.monotonic() - t0, 1)
    (ev / "pipeline.json").write_text(json.dumps(record, indent=1), encoding="utf-8", newline="\n")
    _trace_record(ev, record, model is not None)
    print(json.dumps({k: record[k] for k in ("docker", "mutant_kill_rate", "seconds")}, indent=1)[:2000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
