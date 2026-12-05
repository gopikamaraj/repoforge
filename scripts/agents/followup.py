"""AG-D18 follow-up: re-run every counted first-attempt run that failed at the 60-step cap, with 120 steps and 40 minutes.
usage: python scripts/agents/followup.py <raw_runs_dir> [--list]"""
import glob, json, os, subprocess, sys

picked = {}
for p in sorted(glob.glob("docs/research/agents/evidence/runs/*__*__a1/summary.json")):
    s = json.load(open(p))
    if s["exit"] == "LimitsExceeded" and s["steps"] >= 60 and s["reward"] is not None and s["reward"] < 1:
        task, model, _ = s["run"].split("__")
        picked.setdefault(model, []).append(s["run"])
tags = {"qwen3-coder-30b": "qwen3-coder:30b", "devstral-small-2-24b": "devstral-small-2:24b", "gemma4-31b": "gemma4:31b"}
for model, ids in picked.items():
    print(model, len(ids), ids, flush=True)
if "--list" not in sys.argv:
    env = {**os.environ, "AG_CONFIG": "docs/research/agents/config/mswea-native-120.yaml",
           "AG_ROOT": "docs/research/agents/evidence/followup-120steps", "AG_TIMEOUT_MULT": "1.3333", "PYTHONUTF8": "1"}
    for model, ids in picked.items():
        subprocess.run([sys.executable, "-u", "scripts/agents/queue.py", sys.argv[1] + "/" + model, tags[model], "1"],
                       env={**env, "AG_ONLY": ",".join(ids)})
