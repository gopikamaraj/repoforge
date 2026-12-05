"""Phase 4 Stage 1: combination recall, no model. Search over (site x position x template x fill) in the generator's
deterministic order, judged by the oracle alone (the spec's interpreter-derived tests), with a fixed budget.

For each item: the oracle must fail on the unpatched parent (sanity) and pass with the known-good patch when there is
one (the binding's for E1); then the candidates are checked in order until one passes or the budget is spent.

Usage: python scripts/research/p4_combo.py <E1|E2> <dev|heldout> [--budget 300] [--workers 10] [id ...]
Writes docs/research/phase4/evidence/01/combo-<set>-<split>.json.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from repoforge.adapters.click_bindings import advisor as A  # noqa: E402
from repoforge.adapters.click_bindings.tests_render import render_module  # noqa: E402
from repoforge.advisor.candidates import Index, list_sites  # noqa: E402
from repoforge.advisor.oracle import Oracle  # noqa: E402
from repoforge.advisor.templates import enumerate_candidates, take  # noqa: E402
from repoforge.ir import load_feature  # noqa: E402
from repoforge.stepper import capture  # noqa: E402
from repoforge.synth import replay as R  # noqa: E402
from repoforge.synth.cases import derive_cases, differential_rows  # noqa: E402

EV = ROOT / "docs" / "research" / "phase4" / "evidence" / "01"


def opt(argv: list[str], name: str, default: str) -> str:
    return argv[argv.index(name) + 1] if name in argv else default


def apply_patch_files(co: Path, patch: str, files: dict[str, str]) -> dict[str, str]:
    """The files a git patch produces from the checkout's sources (applied in a scratch copy with git apply)."""
    import shutil
    import subprocess
    import tempfile

    tmp = Path(tempfile.mkdtemp(prefix="advisor-gp-"))
    try:
        changed = sorted({ln[6:] for ln in patch.splitlines() if ln.startswith("+++ b/")})
        for c in changed:
            src = co / c
            (tmp / c).parent.mkdir(parents=True, exist_ok=True)
            if src.is_file():
                shutil.copyfile(src, tmp / c)
        (tmp / "p.diff").write_text(patch, encoding="utf-8", newline="\n")
        subprocess.run(["git", "apply", "--unsafe-paths", "--directory", ".", "p.diff"], cwd=tmp, check=True,
                       capture_output=True)
        return {c: (tmp / c).read_text(encoding="utf-8") for c in changed if c.endswith(".py")}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv: list[str]) -> int:
    which, split = argv[0], argv[1]
    budget, workers = int(opt(argv, "--budget", "300")), int(opt(argv, "--workers", "10"))
    ids = [a for a in argv[2:] if not a.startswith("--") and not a.isdigit()] or None
    sets = json.loads((ROOT / "docs" / "research" / "phase4" / "sets.json").read_text(encoding="utf-8"))["sets"]
    out_path = EV / f"combo-{which}-{split}.json"
    rows = json.loads(out_path.read_text(encoding="utf-8"))["rows"] if out_path.is_file() else []
    todo_ids = ids or sets[which][split]
    rows = [r for r in rows if r["id"] not in todo_ids or ("--resume" in argv and r["id"] in todo_ids)]
    for item_id in todo_ids:
        if "--resume" in argv and any(r["id"] == item_id for r in rows):
            continue
        t0 = time.monotonic()
        item = sets[which]["items"][item_id]
        f = load_feature(ROOT / item["spec"])
        c = R.full_sha(f.repo.commit)
        p = R.parent(c)
        co = R.checkout(p)
        files = A.package_files(co)
        idx = Index(files)
        ents, always = A.entries(f)
        terms = A.terms(f)
        sites = list_sites(idx, ents, terms, limit=50, always=always)
        tests = render_module(f, derive_cases(f), differential_rows(f, count=20),
                              header=f"Advisor oracle for {f.id} (interpreter-derived tests).")
        orc = Oracle(co, tests)
        row: dict = {"id": item_id, "sites": len(sites)}
        try:
            row["pristine"] = orc.check({}).ok
            tf = EV / "truth" / which / f"{item_id}.json"
            known = None
            if tf.is_file():
                tr = json.loads(tf.read_text(encoding="utf-8"))
                known = (tr.get("binding") or {}).get("patch") or None
                if known is None and which == "E2":
                    known = tr.get("upstream_diff")
            if known:
                try:
                    kf = apply_patch_files(co, known, files)
                    row["known_patch_passes"] = orc.check(kf).ok
                except Exception as exc:  # noqa: BLE001
                    row["known_patch_passes"] = f"could not apply: {type(exc).__name__}"
            raises = A.raise_fills(f)
            cands = enumerate_candidates(idx, sites, f, terms, raises)
            row["candidates"] = len(cands)
            todo, _ = take(idx, cands, budget)  # the first ``budget`` candidates that apply, in order
            fails: dict[str, int] = {}

            def note(cand, v):  # noqa: ANN001
                fails[cand.template] = fails.get(cand.template, 0) + (0 if v.ok else 1)

            with capture.substep("combo-search", item_id) as st:
                hit, checked = orc.first_pass(todo, lambda cd: cd.files(), workers=workers, on_result=note)
                st.metrics.update(checked=checked, accepted=hit is not None)
            row.update(checked=checked, accepted=hit is not None, templates_tried=fails)
            if hit is not None:
                site = next(s for s in sites if s.id == hit.site)
                row["winner"] = {"id": hit.id, "site": site.qualname, "template": hit.template, "fills": hit.fills,
                                 "order": todo.index(hit) + 1}
        finally:
            orc.close()
        row["seconds"] = round(time.monotonic() - t0, 1)
        rows.append(row)
        print(json.dumps({k: row[k] for k in row if k not in ("templates_tried",)}), flush=True)
        out_path.write_text(json.dumps({"summary": {"partial": True}, "rows": rows}, indent=1) + "\n",
                            encoding="utf-8", newline="\n")  # after every item: a restart loses nothing
    acc = sum(1 for r in rows if r.get("accepted"))
    summ = {"set": which, "split": split, "budget": budget, "accepted": acc, "items": len(rows),
            "combination_recall": round(acc / len(rows), 3) if rows else None}
    print(json.dumps(summ))
    out_path.write_text(json.dumps({"summary": summ, "rows": rows}, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script

    raise SystemExit(run_script(__file__, main))
