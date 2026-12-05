"""Hashes of every counted task's derived tests and Lean results, to prove a catalogue change leaves them unchanged.

usage: unaffected.py <out.json> [--kernel] [--minutes N]
Tasks with an IR spec: the test module rendered from the spec, the generated Lean module, and (with --kernel) the
kernel's verdict and axioms per certificate. Counted tasks without an IR spec: the bytes of their contract files.
Resumable: tasks already complete in <out.json> are skipped.
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def sha(data: bytes | str) -> str:
    return hashlib.sha256(data.encode() if isinstance(data, str) else data).hexdigest()


def main() -> None:
    from repoforge.ir import load_feature
    from repoforge.lean import certify as C
    from repoforge.lean import spec_to_lean as S
    from repoforge.stepper.flows.spec_compiled import load_pipeline
    from repoforge.synth.cases import derive_cases, differential_rows

    out = Path(sys.argv[1])
    kernel = "--kernel" in sys.argv
    minutes = float(sys.argv[sys.argv.index("--minutes") + 1]) if "--minutes" in sys.argv else 8.0
    done = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}
    pipe = load_pipeline()
    t0 = time.monotonic()
    rows = [r for r in json.loads((ROOT / "tasks" / "set.json").read_text(encoding="utf-8")) if r.get("counted")]
    for r in rows:
        name, cdir = r["task"], ROOT / r["contract"]
        if name in done and (not kernel or "kernel" in done[name] or not done[name]["spec"]):
            continue
        if (time.monotonic() - t0) > minutes * 60:
            break
        if not (cdir / "spec.ir.yaml").is_file():
            files = {p.relative_to(cdir).as_posix(): sha(p.read_bytes()) for p in sorted(cdir.rglob("*"))
                     if p.is_file() and "__pycache__" not in p.parts}
            done[name] = {"spec": False, "contract_files_sha256": sha(json.dumps(files, sort_keys=True))}
        else:
            f = load_feature(cdir / "spec.ir.yaml")
            tests = pipe.render_module(f, derive_cases(f), differential_rows(f))
            ts = C.contract_task(r["contract"] + "/spec.ir.yaml")
            killing, source = C.killing_evidence(ts)
            committed = (ROOT / ts.tests).read_text(encoding="utf-8")
            g = S.generate(ts.task, ROOT / ts.spec, committed, ts.shipped, killing,
                           killing_source="; ".join(f"{k}: {v}" for k, v in sorted(source.items())))
            row = {"spec": True, "derived_tests_sha256": sha(tests), "equals_committed_tests": tests == committed,
                   "lean_module_sha256": sha(g.lean)}
            if kernel:
                man = S.manifest(g, ts.spec.as_posix(), ts.source_commit)
                res = C.kernel_check(g.lean, g.module, man)
                verdicts = [[c["id"], c["checked"], c["axioms"]] for c in man["certificates"]]
                row["kernel"] = {"certificates": res.get("certificates"), "checked": res.get("checked"),
                                 "failed": res.get("failed"), "error": res.get("error"),
                                 "verdicts_sha256": sha(json.dumps(verdicts))}
            done[name] = row
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(done, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        print(name, {k: v for k, v in done[name].items() if k == "kernel"}, round(time.monotonic() - t0), "s", flush=True)
    left = [r["task"] for r in rows if r["task"] not in done]
    print("complete" if not left else f"left: {left}")


if __name__ == "__main__":
    main()
