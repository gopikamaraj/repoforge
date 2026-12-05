"""Stage 5.1 orchestration: for each of the 11 accepted tasks, pipeline then `task build`, old tree then new tree.

usage: python eq_run.py <E dir> [task ...]
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

E = Path(sys.argv[1])
PY = r"<HOME>\Desktop\AIML\Hackathons\Innodata\repoforge-debug\.venv\Scripts\python.exe"
TASKS = [("all-or-none", "specs/click/new/all-or-none.ir.yaml", False),
         ("key-value", "specs/click/new/key-value.ir.yaml", False),
         ("max-uses", "specs/click/new/max-uses.ir.yaml", False),
         ("option-example", "specs/click/new-p1/option-example.ir.yaml", False),
         ("env-presence", "specs/click/new-p1/env-presence.ir.yaml", False),
         ("envvar-first", "specs/click/new-p1/envvar-first.ir.yaml", False),
         ("count-range", "specs/click/new-p2/count-range.ir.yaml", False),
         ("default-context", "specs/click/new-p2/default-context.ir.yaml", False),
         ("argument-hint", "specs/click/new-p3/argument-hint.ir.yaml", True),
         ("argument-envvar-help", "specs/click/new-p3/argument-envvar-help.ir.yaml", True),
         ("option-hint", "specs/click/new-p3/option-hint.ir.yaml", True)]
OLD, NEW = sys.argv[2], sys.argv[3]
only = set(sys.argv[4:])
log = open(E / f"eq3-{OLD}.log", "a", encoding="utf-8")


def say(*a):
    m = " ".join(str(x) for x in a)
    print(m, flush=True)
    log.write(m + "\n")
    log.flush()


def run(tree: Path, args: list[str], out: Path, name: str) -> int:
    env = {**os.environ, "PYTHONPATH": str(tree / "src"), "PYTHONIOENCODING": "utf-8"}
    env.pop("REPOFORGE_TRACE", None)
    t0 = time.time()
    p = subprocess.run([PY, *args], cwd=tree, env=env, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{name}.out").write_text(p.stdout + "\n--- stderr\n" + p.stderr, encoding="utf-8")
    say(f"  {tree.name} {name} exit {p.returncode} {time.time() - t0:.0f}s")
    return p.returncode


for tid, spec, model in TASKS:
    if only and tid not in only:
        continue
    say(f"== {tid} ({'--model, recorded responses' if model else 'deterministic'}) {time.strftime('%H:%M:%S')}")
    for side in ("old", "new"):
        tree, out = E / (OLD if side == "old" else NEW), E / "runs3" / tid / side
        args = [str(E.parent / "eq_task.py"), str(tree), spec, tid, str(out), str(E / "p3-index.json")]
        run(tree, args + (["--model"] if model else []), out, "pipeline")
        if (out / "contract" / "contract.toml").is_file():
            run(tree, ["-m", "repoforge.cli", "task", "build", str(out / "contract"), "--out", str(out / "pkg"),
                       "--clone", str(tree / "workspace" / "click-full")], out, "build")
        else:
            say(f"  {side}: no contract written; no build")
say("done", time.strftime("%H:%M:%S"))
