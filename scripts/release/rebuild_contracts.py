"""Release Stage 2: rebuild every spec-compiled contract in the submission set from its spec with the current code,
then compare it with the committed contract.

Each task runs ``scripts/research/pipeline.py <spec> <args>`` (the spec-compiled flow: reference, cases, tests,
Docker sanity, spec mutants, instruction, contract) as its own captured session, with the environment its tier was
built with. The new contract replaces the committed one in place (``RESEARCH_CONTRACTS_ROOT``), so ``git diff`` of
the contract folder is the drift, and the current code's output becomes the shipped contract.

    python scripts/release/rebuild_contracts.py <plan.json> <out.json> [<id> ...]

``plan.json`` lists ``{"id", "spec", "contracts_root", "args": [...], "env": {...}, "fallbacks": [{"args", "env",
"why"}]}``. A fallback runs only when the try before it produced no contract (for instance a decision log that the
current candidate lists no longer match). Every try is recorded. No try calls a model unless its args say ``--model``
or ``--advisor model``, and the plan has none.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PY = ROOT / ".venv" / "Scripts" / "python.exe"
EVIDENCE = Path(os.environ.get("RELEASE_REBUILD_EVIDENCE") or ROOT / "docs" / "release" / "evidence" / "rebuild")


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace").stdout


def drift(cdir: Path) -> dict:
    rel = cdir.relative_to(ROOT).as_posix()
    status = [ln for ln in git("status", "--porcelain", "--untracked-files=all", "--", rel).splitlines() if ln]
    stat = git("diff", "--numstat", "HEAD", "--", rel)
    files = {}
    for ln in stat.splitlines():
        a, d, p = ln.split("\t", 2)
        files[p] = {"added": a, "deleted": d}
    for ln in status:
        if ln.startswith("??"):
            files[ln[3:]] = {"added": "new file", "deleted": "0"}
    return {"changed": bool(status), "files": files}


def one(item: dict) -> dict:
    cid = item["id"]
    root = ROOT / item["contracts_root"]
    cdir = root / cid
    tries = [{"args": item.get("args", []), "env": item.get("env", {}), "why": "primary"}] + item.get("fallbacks", [])
    rec: dict = {"id": cid, "spec": item["spec"], "contract": cdir.relative_to(ROOT).as_posix(), "tries": []}
    for t in tries:
        if any(a in ("--model",) for a in t["args"]) or ("--advisor" in t["args"] and
                                                         t["args"][t["args"].index("--advisor") + 1] == "model"):
            raise SystemExit(f"{cid}: the plan asks for a model call; not allowed by this script")
        backup = None
        if cdir.exists():  # keep the previous try's output aside, so a failed try leaves the committed contract
            backup = cdir.with_name(cdir.name + ".prev")
            if backup.exists():
                shutil.rmtree(backup)
            shutil.copytree(cdir, backup)
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "RESEARCH_EVIDENCE_ROOT": str(EVIDENCE),
               "RESEARCH_PIPELINE_SUBDIR": f"try{len(rec['tries']) + 1}", "RESEARCH_CONTRACTS_ROOT": str(root),
               **t["env"]}
        t0 = time.monotonic()
        proc = subprocess.run([str(PY), "scripts/research/pipeline.py", item["spec"], *t["args"]], cwd=ROOT, env=env,
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        log = EVIDENCE / f"try{len(rec['tries']) + 1}" / cid / "console.txt"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(proc.stdout + "\n--- stderr ---\n" + proc.stderr, encoding="utf-8", newline="\n")
        pj = EVIDENCE / f"try{len(rec['tries']) + 1}" / cid / "pipeline.json"
        p = json.loads(pj.read_text(encoding="utf-8")) if pj.is_file() else {}
        made = proc.returncode == 0 and (p.get("contract") or {}).get("dir") is not None
        row = {"args": t["args"], "env": t["env"], "why": t["why"], "exit": proc.returncode,
               "seconds": round(time.monotonic() - t0, 1), "contract_made": made,
               "reference_rung": (p.get("reference") or {}).get("rung"),
               "unresolved": (p.get("reference") or {}).get("unresolved"),
               "advisor": {k: ((p.get("reference") or {}).get("advisor") or {}).get(k)
                           for k in ("ranker", "accepted", "stopped", "compiles", "questions", "calls")},
               "mutant_kill_rate": p.get("mutant_kill_rate"),
               "wrong_patches": (p.get("contract") or {}).get("wrong_patches"),
               "console": log.relative_to(ROOT).as_posix(),
               "tail": (proc.stdout + proc.stderr)[-600:]}
        rec["tries"].append(row)
        print(cid, "try", len(rec["tries"]), "made" if made else "no contract", row["reference_rung"], flush=True)
        if made:
            if backup is not None:
                shutil.rmtree(backup)
            break
        if backup is not None:  # restore what was there before this try
            if cdir.exists():
                shutil.rmtree(cdir)
            shutil.move(str(backup), str(cdir))
    rec["drift"] = drift(cdir)
    return rec


def main() -> None:
    plan = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    out = Path(sys.argv[2])
    only = set(sys.argv[3:])
    done = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}
    for item in plan:
        if only and item["id"] not in only:
            continue
        done[item["id"]] = one(item)
        out.write_text(json.dumps(done, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
