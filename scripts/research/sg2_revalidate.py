"""Round 2: re-run one counted-run spec, unchanged, from its own log through the full pipeline after a generator fix.

Used after a generator fix. The counted run's attempt 1 was ACCEPTED in Harbor but Lean reported it partial: the pattern rule was dead in the
committed tests (SG2-D17); then the Choice and Context tasks lacked a guard for their transform (SG2-D19), and all
three are re-run so that every counted package comes from the same code. The spec is not regenerated and no model is called. Its replay from the decision log is
checked first, and then the captured spec-compiled flow runs again on the fixed generator: code rung, tests,
mutants, instruction, Lean certify, build, the full Harbor matrix and the duplicate gate.

The version that run 1 published is moved into the run directory (``superseded/``) before the gate runs, so the
gate does not compare the task with its own earlier build. Every other task stays in the gate.

    python scripts/research/sg2_revalidate.py <run dir> <attempt n> [<attempt n> ...]

Each attempt runs in its own ``Run`` (tag ``reval``), one after another. A superseded version is kept under
``<run dir>/superseded/aNN-vK/`` (K = 1 for the version the run built), named in the record.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from repoforge.specgen import enumerate as E
from repoforge.specgen.replay import replay_spec
from repoforge.specgen.run import ROOT, Run


def main() -> None:
    rdir = Path(sys.argv[1]).resolve()
    for n in [int(x) for x in sys.argv[2:]]:
        one(rdir, n)


def one(rdir: Path, n: int) -> None:
    attempts = {a["n"]: a for a in json.loads((rdir / "attempts.json").read_text(encoding="utf-8"))}
    a = attempts[n]
    spec = rdir / "specs" / f"{n:02d}-{a['spec_id']}.ir.yaml"
    rp = replay_spec(spec)
    if not rp.get("identical"):
        raise SystemExit(f"replay of {spec.name} is not identical: {rp}")
    run = Run(count=0, seed=E.SEED, ranker="heuristic", max_attempts=0, call_budget=0, validate=True, tag="reval")
    old = []
    sup = rdir / "superseded"
    k = 1 + sum(1 for d in sup.glob(f"a{n:02d}-v*") if d.is_dir()) if sup.is_dir() else 1
    for p in (run.contract_dir / a["spec_id"], run.spec_dir / f"{a['spec_id']}.ir.yaml"):
        if p.exists():
            dest = sup / f"a{n:02d}-v{k}" / p.name  # short: Windows paths are limited to 260 characters
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                shutil.rmtree(dest) if dest.is_dir() else dest.unlink()
            shutil.move(str(p), str(dest))
            old.append(dest.relative_to(ROOT).as_posix())
    rec = {"n": n, "cell": a["cell"], "shape": a["shape"], "choices": a["choices"], "spec_id": a["spec_id"],
           "spec": spec.relative_to(ROOT).as_posix(), "decision_log": a["decision_log"], "replay": rp,
           "revalidates": {"run": rdir.name, "attempt": n, "session": a["session"], "lean": a.get("lean"),
                           "superseded": old}}
    rec.update(run.session_with_retry(spec))
    if (rec.get("duplicate") or {}).get("passed"):
        run.spec_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(spec, run.spec_dir / f"{a['spec_id']}.ir.yaml")
        rec["spec_published"] = (run.spec_dir / f"{a['spec_id']}.ir.yaml").relative_to(ROOT).as_posix()
    run.attempts.append(rec)
    run.write()
    print(json.dumps({k: rec.get(k) for k in ("n", "shape", "verdict", "failed_at", "lean", "code_found", "session",
                                              "duplicate")}, indent=1), flush=True)
    print(json.dumps(run.summary(), indent=1))


if __name__ == "__main__":
    main()
