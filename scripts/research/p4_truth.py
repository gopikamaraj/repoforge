"""Phase 4 Stage 1: ground-truth sites per item, from the diffs that are known to work.

E1: the hand bindings' patch, compiled onto the commit's parent (no model; local oracle only), plus Phase 3's
    accepted model patch when there is one.
E2: the upstream commit's diff (source files only), plus Phase 3's accepted model patch when there is one.

Usage: python scripts/research/p4_truth.py <E1|E2> <dev|heldout> [id ...]
Writes docs/research/phase4/evidence/01/truth/<set>/<id>.json (the diffs and their sites).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from repoforge.advisor.truth import old_reader, sites_of_diff  # noqa: E402
from repoforge.ir import load_feature  # noqa: E402
from repoforge.synth import replay as R  # noqa: E402

P3 = ROOT / "docs" / "research" / "phase3" / "evidence"
OUT = ROOT / "docs" / "research" / "phase4" / "evidence" / "01" / "truth"


def p3_patch(sha: str) -> tuple[str | None, str | None]:
    for d in ("02/replay", "04/replay", "06/replay"):
        f = P3 / d / f"{sha}.diff"
        if f.is_file():
            return f.read_text(encoding="utf-8"), f.relative_to(ROOT).as_posix()
    return None, None


def resite(which: str) -> int:
    """Recompute the sites of every stored truth file from its stored diffs (after a change to truth.py)."""
    for tf in sorted((OUT / which).glob("*.json")):
        rec = json.loads(tf.read_text(encoding="utf-8"))
        read = old_reader(R.checkout(rec["parent"]))
        if (rec.get("binding") or {}).get("patch"):
            rec["truth"]["binding"] = sites_of_diff(rec["binding"]["patch"], read)
        rec["truth"]["upstream"] = sites_of_diff(rec["upstream_diff"], read)
        if rec.get("phase3_patch"):
            rec["truth"]["phase3_model"] = sites_of_diff((ROOT / rec["phase3_patch"]).read_text(encoding="utf-8"), read)
        tf.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(tf.stem, {k: [s["qualname"] + ("(imports)" if s.get("imports_only") else "") for s in v]
                        for k, v in rec["truth"].items()}, flush=True)
    return 0


def main(argv: list[str]) -> int:
    if "--resite" in argv:
        return resite(argv[0])
    which, split = argv[0], argv[1]
    sets = json.loads((ROOT / "docs" / "research" / "phase4" / "sets.json").read_text(encoding="utf-8"))["sets"]
    ids = argv[2:] or sets[which][split]
    (OUT / which).mkdir(parents=True, exist_ok=True)
    for sid in ids:
        item = sets[which]["items"][sid]
        f = load_feature(ROOT / item["spec"])
        c = R.full_sha(f.repo.commit)
        p = R.parent(c)
        co = R.checkout(p)
        read = old_reader(co)
        rec: dict = {"id": sid, "set": which, "spec": item["spec"], "commit": c, "parent": p, "truth": {}}
        if which == "E1":
            from repoforge.synth.compile import compile_feature
            from repoforge.synth.cases import derive_cases

            res = compile_feature(f, co, R.WORK / "scratch" / ("p4truth-" + p[:12]), cases=derive_cases(f))
            rec["binding"] = {"rung": res.rung, "tried": res.tried, "units": [b["unit"] for b in res.bindings],
                              "unresolved": res.unresolved, "patch": res.patch}
            if res.patch:
                rec["truth"]["binding"] = sites_of_diff(res.patch, read)
        up = R.git("diff", p, c, "--", ".", ":(exclude)tests", ":(exclude)docs")
        rec["upstream_diff"] = up
        rec["truth"]["upstream"] = sites_of_diff(up, read)
        mp, mpath = p3_patch(sid)
        if mp:
            rec["phase3_patch"] = mpath
            rec["truth"]["phase3_model"] = sites_of_diff(mp, read)
        (OUT / which / f"{sid}.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(sid, {k: [s["qualname"] for s in v] for k, v in rec["truth"].items()}, flush=True)
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script

    raise SystemExit(run_script(__file__, main))
