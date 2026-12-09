"""Tests only (v1.9 Stage 8): stands in for ``repoforge factory run`` in the creation and made-build routes.

``fake_factory.py <runs dir> <mode> factory run --repo R ... --run-id ID ...``: mode ``ready`` writes a run folder with
one ready candidate (copied from a committed fixture spec), ``hang`` sleeps until killed, ``endpoint`` exits 6, and
``build`` writes a quick build record, ``crash`` exits 1 with no build record.
"""

import json
import shutil
import sys
import time
from pathlib import Path

runs, mode, args = Path(sys.argv[1]), sys.argv[2], sys.argv[3:]
rid = args[args.index("--run-id") + 1]
repo = args[args.index("--repo") + 1]
base = runs / rid
if mode == "silent":  # prints nothing, then hangs
    time.sleep(600)
print(f"  {rid}-01 heuristic 0: ready ['lower', 'default-extend']", flush=True)
if mode == "hang":
    time.sleep(600)
if mode == "endpoint":
    print("the model endpoint is not available", flush=True)
    sys.exit(6)
if mode == "crash":
    print("TypeError: run() got an unexpected keyword argument", flush=True)
    sys.exit(1)
if mode == "build":
    (base / "code" / f"{rid}-01").mkdir(parents=True, exist_ok=True)
    (base / "code" / f"{rid}-01" / "build.json").write_text(json.dumps({"accepted": True, "validation": "quick", "stop": None,
        "harbor": {"verdict": "QUICK_OK", "runs": [{"label": "oracle", "reward": 1.0}, {"label": "nop", "reward": 0.0}]},
        "lean": {"checked": 3, "certificates": 3}}))
    sys.exit(0)
(base / "candidates").mkdir(parents=True, exist_ok=True)
(base / "specs").mkdir(parents=True, exist_ok=True)
(base / "run.json").write_text(json.dumps({"repo": repo, "ideas": 1, "chooser": "heuristic", "validate": "full"}))
spec = Path(__file__).resolve().parents[1] / "v19" / "df-type-lower.ir.yaml"
shutil.copyfile(spec, base / "specs" / f"{rid}-01.ir.yaml")
(base / "candidates" / f"{rid}-01.json").write_text(json.dumps({
    "pid": f"{rid}-01", "status": "ready", "chooser": "heuristic", "task": "fixturemode-keep-default",
    "target": "type-multi", "rules": ["default-extend", "lower"], "findings": [], "stop_reason": None,
    "gap": {"gap_id": "scn:setting-default-values-for-processed-options:b56b1ebb", "name": "Setting default values",
            "family": "default", "peers": ["javascript:commander-js"], "evidence": ["ev:288b893815"]},
    "decisions": {"gap": "heuristic", "rules": "heuristic", "attach_point": "heuristic", "specification": "code"},
    "trail": [{"trial": 0, "chooser": "heuristic", "status": "ready", "choice": {"rules": [{"rule": "lower"}]}}],
    "lean": {"status": "certified", "checked": 3, "certificates": 3}}))
