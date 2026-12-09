"""A stand-in for ``repoforge world update|experiment|review`` and ``repoforge ops draft`` in UI tests.

argv: <runs dir> <mode> <the repoforge arguments after "repoforge">. Modes: ``ok`` (10 steps, then a result),
``slow`` (waits so a test can cancel), ``endpoint`` (exit 6 after 3 steps), ``ratelimit`` (step 2 records a GitHub 403). It writes step files like the pipeline,
and records whether a visitor key reached it (never the key itself).
"""

import json
import os
import sys
import time
from pathlib import Path

runs, mode, args = Path(sys.argv[1]), sys.argv[2], sys.argv[3:]


def opt(name, default=None):
    return args[args.index(name) + 1] if name in args else default


key = os.environ.pop("REPOFORGE_VISITOR_KEY", "")
if args[:2] == ["ops", "draft"]:
    rid = opt("--run-id")
elif args[:2] == ["world", "review"]:
    src = opt("--run")
    k = 1
    while (runs / f"{src}-r{k}").exists():
        k += 1
    rid = f"{src}-r{k}"
else:
    rid = opt("--run-id")
d = runs / rid
(d / "steps").mkdir(parents=True)
(d / "run.json").write_text(json.dumps({"run_id": rid, "domain": opt("--domain", "dom:x"),
                                        "experiment": args[1] == "experiment", "inputs": opt("--inputs", ""),
                                        "sources": (opt("--sources") or "").split(","), "base": 1,
                                        "credential": opt("--credential", "house"),
                                        "visitor_key_received": bool(key)}), encoding="utf-8")
steps = ["domain", "discovery", "fetch", "extraction", "merge", "review", "version", "refit", "operations", "report"]
for n, s in enumerate(steps, 1):
    if mode == "endpoint" and n == 4:
        print("error [MODEL_ENDPOINT_UNAVAILABLE]: Model endpoint did not answer.", flush=True)
        sys.exit(6)
    rec = {"counts": {"n": n}}
    if mode == "ratelimit" and s == "discovery":  # as discover.py records a refused GitHub search
        rec["queries"] = [{"query": "q", "error": "api.github.com answered 403: stopping requests to it for this run"}]
    (d / "steps" / f"{n:02d}-{s}.json").write_text(json.dumps(rec), encoding="utf-8")
    print(f"step {n} {s} done", flush=True)
    print("fetched https://example.invalid/should-not-stream", flush=True)
    time.sleep(2.0 if mode == "slow" else 0.05)
(d / "result.json").write_text(json.dumps({"version": None if args[1] == "experiment" else 2,
                                           "experiment": args[1] == "experiment"}), encoding="utf-8")
print(json.dumps({"version": 2}), flush=True)
