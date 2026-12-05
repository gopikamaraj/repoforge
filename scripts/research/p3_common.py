"""Phase 3 shared paths and the model factory (the settings loader finds the settings file itself: REPOFORGE_ENV_FILE, else .env)."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# RESEARCH_P3_EVIDENCE / RESEARCH_P3_DRAFTS move the call log and the call records (tests and debug re-runs use
# them so a run never appends to the committed evidence); unset, they are the Phase 3 paths, as before
EV = Path(os.environ.get("RESEARCH_P3_EVIDENCE") or ROOT / "docs" / "research" / "phase3" / "evidence")
# the call log goes to the git-ignored runs folder: a run never appends to the committed log
CALL_LOG = Path(os.environ.get("RESEARCH_P3_EVIDENCE") or ROOT / "runs" / "model" / "phase3") / "model-calls.jsonl"
DRAFTS = Path(os.environ.get("RESEARCH_P3_DRAFTS") or ROOT / "workspace" / "p3-drafts")  # raw call records
LOCK = ROOT / "workspace" / "p3-model.lock"
BUDGET = 800


def model():
    from repoforge.synth.model import LocalModel

    return LocalModel.from_env_file(None, DRAFTS, CALL_LOG, budget=BUDGET, lock=LOCK)


def wait_docker(log: Path, poll_s: int = 120, max_wait_s: int = 3600) -> list[str]:
    """Docker etiquette: while containers this session did not start (no ``research-`` prefix) run, wait (poll
    every 2 minutes, up to 60 minutes), then proceed anyway. Every check is appended to ``log``."""
    import subprocess
    import time
    from datetime import UTC, datetime

    waited = 0
    while True:
        names = subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True,
                               text=True).stdout.split()
        foreign = [n for n in names if not n.startswith("research-")]
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8", newline="\n") as fh:
            stamp = datetime.now(UTC).isoformat(timespec="seconds")
            fh.write(f"{stamp} foreign={foreign or 'none'} waited={waited}s\n")
        if not foreign or waited >= max_wait_s:
            return foreign
        time.sleep(poll_s)
        waited += poll_s
