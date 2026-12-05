"""Stage 9: hash every model-free output, rebuild them all with no model and no network, and compare bytes."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
W = ROOT / "world"
GLOBS = ["inventory.json", "inventory-report.json", "graph/*.json", "extraction/*.json", "studies/*.json",
         "fits/*.json", "gaps/*.json", "review/*.json", "realism-proxy.json", "blind.json", "cache-index.json",
         "fetch-log.json", "mappings/*.json", "realism.json"]


def snapshot() -> dict[str, str]:
    out = {}
    for g in GLOBS:
        for p in sorted(W.glob(g)):
            out[p.relative_to(ROOT).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def calls() -> int:
    p = ROOT / "docs" / "research" / "world" / "evidence" / "model-calls.jsonl"
    return sum(1 for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip())


def main() -> None:
    before, c0 = snapshot(), calls()
    env = {**__import__("os").environ, "GIT_NO_LAZY_FETCH": "1", "OLLAMA_BASE_URL": "http://127.0.0.1:9",
           "HTTP_PROXY": "http://127.0.0.1:9", "HTTPS_PROXY": "http://127.0.0.1:9"}
    subprocess.run([sys.executable, str(ROOT / "scripts" / "research" / "world_replay_all.py")], check=True, cwd=ROOT,
                   env=env)
    after, c1 = snapshot(), calls()
    diff = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    print(json.dumps({"files": len(before), "identical": len(before) - len(diff), "differ": diff,
                      "model_calls_before": c0, "model_calls_after": c1}, indent=1))


if __name__ == "__main__":
    main()
