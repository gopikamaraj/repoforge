"""Phase 3 Stage 3: model-written wrong solutions for spec mutants.

  python scripts/research/p3_mutants.py tasks <out-dir> [task ...]   every non-equivalent mutant of the 12 tasks
  python scripts/research/p3_mutants.py dev <out-dir> <stage2-dir>    the first non-equivalent mutant of each Stage 2
                                                                      dev spec whose model-only patch was accepted
  --with-change (either mode): the prompt names the rule that changes, the mutant's own description (P3-D23)
For each mutant: the model edits the reference (tasks: the contract's reference.diff at the pin; dev: the model's
accepted patch at the parent) to implement the mutated spec (<= 3 rounds). Accepted iff it passes the mutated spec's
interpreter tests and fails at least one original test. Where a binding compiles the mutant, that patch is judged
by the same two checks and the agreement is recorded.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from p3_common import ROOT, model  # noqa: E402

from repoforge.adapters.click_bindings.llm_hooks import ClickHooks, src_rel  # noqa: E402
from repoforge.ir import load_feature  # noqa: E402
from repoforge.synth.compile import actual_path, compile_feature, git_diff_patch, read_pristine, src_root  # noqa: E402
from repoforge.synth.llm_mutant import apply_patch, mutant_patch  # noqa: E402
from repoforge.synth.llm_patch import run_tests  # noqa: E402
from repoforge.synth.model import ModelBudgetExceeded  # noqa: E402
from repoforge.synth.mutants import equivalent, mutants  # noqa: E402

PIN = ROOT / "workspace" / "click-pin"
SCRATCH = ROOT / "workspace" / "click-synth"
TASKS = {
    "conflicts-with": ("specs/click/golden/conflicts-with.ir.yaml", "contracts/click/conflicts-with"),
    "duration": ("specs/click/golden/duration.ir.yaml", "contracts/click/duration"),
    "all-or-none": ("specs/click/new/all-or-none.ir.yaml", "contracts/research-ir/all-or-none"),
    "max-uses": ("specs/click/new/max-uses.ir.yaml", "contracts/research-ir/max-uses"),
    "key-value": ("specs/click/new/key-value.ir.yaml", "contracts/research-ir/key-value"),
    "together-with": ("specs/click/new/together-with.ir.yaml", "contracts/research-ir/together-with"),
    "option-example": ("specs/click/new-p1/option-example.ir.yaml", "contracts/research-ir/option-example"),
    "env-presence": ("specs/click/new-p1/env-presence.ir.yaml", "contracts/research-ir/env-presence"),
    "envvar-first": ("specs/click/new-p1/envvar-first.ir.yaml", "contracts/research-ir/envvar-first"),
    "envvar-default": ("specs/click/new-p1/envvar-default.ir.yaml", "contracts/research-ir/envvar-default"),
    "count-range": ("specs/click/new-p2/count-range.ir.yaml", "contracts/research-ir/count-range"),
    "default-context": ("specs/click/new-p2/default-context.ir.yaml", "contracts/research-ir/default-context"),
}


def judge(hooks, f, mf, files, checkout) -> dict:
    mt, _ = hooks.tests(mf)
    ot, _ = hooks.tests(f)
    ok_m, tm, _ = run_tests(src_root(checkout), files, mt, src_rel)
    ok_o, to, _ = run_tests(src_root(checkout), files, ot, src_rel)
    return {"passes_mutant_tests": ok_m, "first_mutant_failure": tm or None, "passes_original": ok_o,
            "first_original_failure": to or None, "accepted": ok_m and not ok_o}


def one(m, f, reference: str, checkout: Path, scratch: Path, out: Path, stage_tag: str, hooks) -> dict:
    pristine = read_pristine(checkout)
    path_of = lambda rel: actual_path(checkout, rel)  # noqa: E731
    rec: dict = {"mutant": m.id, "kind": m.kind, "node": m.node, "breaks": m.breaks}
    r = mutant_patch(f, m.feature, reference, pristine, hooks, MODEL, checkout, src_root(checkout), src_rel,
                     stage="3", attempt=f"{stage_tag}-{m.id}", path_of=path_of,
                     change=m.breaks if WITH_CHANGE else "")
    rec["with_change"] = WITH_CHANGE
    rr = r.rung
    rec["model"] = {"accepted": r.accepted, "passes_mutant_tests": r.passes_mutant_tests,
                    "fails_original": r.fails_original, "why": r.why, "rounds": rr.rounds, "calls": rr.calls,
                    "tokens_in": rr.tokens_in, "tokens_out": rr.tokens_out, "seconds": round(rr.seconds, 1),
                    "prompt_sha256": rr.prompt_sha256, "log": rr.log, "provenance": "llm"}
    patch = None
    if r.files:
        patch = git_diff_patch(checkout, r.files, scratch)
        (out / f"{m.id}.model.diff").write_text(patch, encoding="utf-8", newline="\n")
        rec["model"]["patch_sha256"] = __import__("hashlib").sha256(patch.encode()).hexdigest()
    det = compile_feature(m.feature, checkout, scratch)
    rec["deterministic"] = {"compiled": bool(det.patch), "rung": det.rung}
    if det.patch:
        (out / f"{m.id}.det.diff").write_text(det.patch, encoding="utf-8", newline="\n")
        files = {k: v for k, v in apply_patch(pristine, det.patch, path_of).items() if v != pristine[k]}
        rec["deterministic"].update(judge(hooks, f, m.feature, files, checkout))
        rec["agreement"] = {"both_accepted": bool(r.accepted and rec["deterministic"]["accepted"]),
                            "same_verdict": r.accepted == rec["deterministic"]["accepted"],
                            "identical_patch": patch is not None and det.patch == patch}
    (out / f"{m.id}.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(stage_tag, m.id, "model", r.accepted, rr.rounds, "det", rec["deterministic"].get("accepted"), flush=True)
    return rec


def main(argv: list[str]) -> int:
    global MODEL, WITH_CHANGE
    WITH_CHANGE = "--with-change" in argv
    argv = [a for a in argv if a != "--with-change"]
    mode, out_root = argv[0], Path(argv[1])
    MODEL = model()
    hooks = ClickHooks(rows=40)
    try:
        if mode == "tasks":
            for tid in argv[2:] or list(TASKS):
                spec, cdir = TASKS[tid]
                f = load_feature(ROOT / spec)
                reference = (ROOT / cdir / "reference.diff").read_text(encoding="utf-8")
                out = out_root / tid
                out.mkdir(parents=True, exist_ok=True)
                for m in mutants(f):
                    if (out / f"{m.id}.json").is_file():
                        continue  # resumable: never redo a finished mutant
                    if equivalent(f, m.feature)["equivalent"]:
                        continue
                    one(m, f, reference, PIN, SCRATCH, out, tid, hooks)
        else:
            from repoforge.synth import replay as R

            stage2 = Path(argv[2])
            hooks20 = ClickHooks(rows=20)
            for rec_path in sorted(stage2.glob("*.json")):
                rec = json.loads(rec_path.read_text(encoding="utf-8"))
                diff = rec_path.with_suffix(".diff")
                if rec["complete"].get("compile", {}).get("rung") != "llm" or not diff.is_file():
                    continue
                f = load_feature(ROOT / rec["spec"])
                out = out_root / rec["commit"][:8]
                out.mkdir(parents=True, exist_ok=True)
                if any(out.glob("*.json")):
                    continue
                p = R.parent(R.full_sha(f.repo.commit))
                co = R.checkout(p)
                m = next((m for m in mutants(f) if not equivalent(f, m.feature)["equivalent"]), None)
                if m is None:
                    (out / "none.json").write_text('{"mutant": null, "why": "no non-equivalent mutant"}\n',
                                                   encoding="utf-8", newline="\n")
                    continue
                one(m, f, diff.read_text(encoding="utf-8"), co, R.WORK / "scratch" / p[:12], out,
                    rec["commit"][:8], hooks20)
    except ModelBudgetExceeded as exc:
        print("BUDGET:", exc, flush=True)
        return 3
    return 0


MODEL = None
WITH_CHANGE = False

if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
