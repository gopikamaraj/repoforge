"""Step 3c Stage 3.4: D only, a coding model against gemma4:26b, on D inputs recorded in Step 3b's counted run.

For each chosen (attempt, idea), the first recorded D prompt gives the exact D inputs (API, rules, public
cases, anchor source, API facts). Each model then runs the Step 3c D (skeleton where it applies, best-of-N,
repair from the best, visible whitespace) against the pin, with the public cases run in Docker. Ollama only.

Usage (from the worktree root, with its venv):
    python scripts/step3c_d_side_test.py --run drafts/20261125T153113Z-generate-0bb11d \
        --cell a04:format_help_list --cell a13:Secret --models gemma4:26b,qwen2.5-coder:32b \
        --best-of 3 --out docs/evidence/step3c/d-side-test.md
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

from repoforge.adapters import get_adapter
from repoforge.drafting.backends import OllamaBackend
from repoforge.drafting.chain import Budget, Drafter
from repoforge.drafting.local_flow.flow import checks_importable
from repoforge.drafting.local_flow.models import ApiDraft, CaseItem
from repoforge.drafting.local_flow.reference3c import draft_reference_v2, plan_skeleton
from repoforge.drafting.local_flow.render import Case
from repoforge.drafting.local_flow.spec import _example
from repoforge.drafting.local_flow.step import StepRunner
from repoforge.drafting.redact import Redactor
from repoforge.drafting.settings import load_settings
from repoforge.generation import checks
from repoforge.generation.edits import checkout
from repoforge.generation.localcheck import LocalChecker

TAG = re.compile(r"<(\w+)>\n(.*?)\n</\1>", re.DOTALL)


def fields_from_prompt(text: str) -> dict:
    user = text.split("[user]", 1)[1]
    out = {}
    for name, body in TAG.findall(user):
        try:
            out[name] = json.loads(body)
        except json.JSONDecodeError:
            out[name] = body
    return out


def first_d_prompt(adir: Path, needle: str) -> dict:
    files = sorted(adir.glob("D-reference-*.prompt.txt"), key=lambda p: int(p.stem.split("-")[-1].split(".")[0]))
    for p in files:
        text = p.read_text(encoding="utf-8")
        if needle in text:
            return fields_from_prompt(text)
    raise SystemExit(f"no D prompt in {adir} mentions {needle!r}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=Path, required=True)
    ap.add_argument("--cell", action="append", required=True, help="attempt:needle (text in that idea's D prompt)")
    ap.add_argument("--models", default="gemma4:26b,qwen2.5-coder:32b")
    ap.add_argument("--best-of", type=int, default=3)
    ap.add_argument("--coder-num-ctx", type=int, default=32768)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    s = load_settings().settings
    adapter = get_adapter("click")
    study = json.loads((args.run / "study.json").read_text(encoding="utf-8"))
    from repoforge.cli import _pin_from

    repo = _pin_from(Path("workspace/measure-contracts"), "click")
    clone = Path("workspace/click")
    work = Path("repoforge-data") / "step3c-side-test"
    checker = LocalChecker(adapter, repo, work / "localcheck")
    pin_names = checks.pin_import_names(study)
    importable = checks_importable(study)
    rows = []
    run_id = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-d-side-test"
    for spec in args.cell:
        attempt, needle = spec.split(":", 1)
        f = first_d_prompt(args.run / attempt, needle)
        api = ApiDraft.model_validate({"items": f["api"]})
        public = [Case(c["id"], c["rule"], c["kind"], "public", CaseItem.model_validate(
            {k: v for k, v in c.items() if k in CaseItem.model_fields})) for c in f["public_cases"]]
        anchors = re.findall(r"^### (\S+?)::(\S+) \(lines of", f["anchor_source"], re.M)
        base = work / f"{attempt}-base"
        if not base.exists():
            checkout(clone, repo.commit, base)
        sk = plan_skeleton(api, base, study, [p for p, _ in anchors], [sym for _, sym in anchors],
                           [f"{r['id']}: given {r['given']}, when {r['when']}, then {r['then']}" for r in f["rules"]],
                           [_example(c) for c in public])
        export_names = [it["name"].split(".", 1)[1] for it in f["api"]
                        if it["name"].count(".") == 1 and "(" not in it["name"] and it["kind"] in ("function", "class")]
        new_idents = {it["name"].split(".")[-1] for it in f["api"]}
        for model in args.models.split(","):
            backend = OllamaBackend(s)
            backend.keep_alive = "30m"
            d = Drafter([backend], Path("drafts/dev"), f"{run_id}-{model.replace(':', '_')}-{attempt}",
                        budget=Budget(0.0, 0.0), redactor=Redactor(s.secret_values()), tries_per_backend=1)
            runner = StepRunner(d, attempt, d.run_dir / attempt / "steps.jsonl", code_model=model, pkg="click",
                                code_num_ctx=args.coder_num_ctx if "coder" in model else None)
            fields = {k: f[k] for k in ("api", "rules", "public_cases", "anchor_source", "api_facts") if k in f}
            t0 = time.monotonic()
            ref = draft_reference_v2(runner=runner, fields=fields, base=base, editable=("src/click",),
                                     export_names=export_names, public=public, checker=checker, adapter=adapter,
                                     pkg="click", importable=importable, new_idents=new_idents, pin_names=pin_names,
                                     label=f"side-{attempt}-{model.replace(':', '_')}", best_of=args.best_of,
                                     skeleton=sk, show_whitespace=True)
            best = max((c.get("public_passed") or -1) for c in ref.candidates) if ref.candidates else -1
            rows.append({"cell": spec, "model": model, "ok": ref.ok, "calls": ref.calls,
                         "minutes": round((time.monotonic() - t0) / 60, 1), "skeleton": sk is not None,
                         "best_first_sample_public_passed": best, "public_cases": len(public),
                         "size": ref.size if ref.ok else None, "error": ref.error[:160] if not ref.ok else "",
                         "run_dir": d.run_dir.as_posix()})
            print(json.dumps(rows[-1]), flush=True)
            backend.unload([model])
    lines = ["# Step 3c Stage 3.4: D side test (coding model vs gemma4:26b)", "",
             f"D inputs replayed from `{args.run.as_posix()}`; Step 3c D (skeleton where it applies, best-of-"
             f"{args.best_of}, up to 5 repairs from the best, visible whitespace); public cases run in Docker.", "",
             "| Cell | Model | Passed every public case | Calls | Minutes | Skeleton | Best first-sample public passes | "
             "Patch size | Error |", "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['cell']} | {r['model']} | {'yes' if r['ok'] else 'no'} | {r['calls']} | {r['minutes']} | "
                     f"{'yes' if r['skeleton'] else 'no'} | {r['best_first_sample_public_passed']}/{r['public_cases']} | "
                     f"{r['size'] or '-'} | {r['error'].replace('|', '/')} |")
    args.out.write_text("\n".join(lines) + "\n\nRecords: " + ", ".join(f"`{r['run_dir']}`" for r in rows) + "\n",
                        encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
