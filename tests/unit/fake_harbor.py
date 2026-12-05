"""A stand-in for `harbor run` used by test_runner.py: copies a saved Harbor trial into the -o folder step by step."""
import json
import shutil
import sys
import time
from pathlib import Path

args = sys.argv[1:]
out = Path(args[args.index("-o") + 1])
src = Path(args[args.index("--source") + 1]) if "--source" in args else None
mode = "hang" if "hang" in sys.argv else "ok"
print("Building image", flush=True)
time.sleep(0.3)
trial = out / "job1" / "trial1"
(trial / "agent").mkdir(parents=True)
print("agent started\rprogress 1/1", flush=True)
time.sleep(1.2)
if mode == "hang":
    time.sleep(120)
(trial / "verifier").mkdir()
for f in (src / "verifier").iterdir():
    if f.name not in ("reward.txt", "reward.json", "score-summary.json", "regression-junit.xml"):
        shutil.copy(f, trial / "verifier" / f.name)
time.sleep(1.2)
shutil.copy(src / "verifier" / "regression-junit.xml", trial / "verifier" / "regression-junit.xml")
time.sleep(1.2)
for n in ("reward.txt", "reward.json", "score-summary.json"):
    shutil.copy(src / "verifier" / n, trial / "verifier" / n)
shutil.copy(src / "result.json", trial / "result.json")
print(json.dumps({"done": True}), flush=True)
