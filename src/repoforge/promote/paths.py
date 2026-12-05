"""Where tier promotion keeps its files (relative to the repository root)."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "promote"  # committed inputs and outputs: demand items, groups, specs, calibration
DOCS = ROOT / "docs" / "research" / "promote"
EVIDENCE = DOCS / "evidence"
CALLS_LOG = EVIDENCE / "model-calls.jsonl"
DECISIONS = DATA / "decisions"  # the model's answers, keyed by prompt hash (replay)
WORKSPACE = ROOT / "workspace"
LIVE = ROOT / "runs" / "model" / "promote"  # git-ignored: what model runs write
LOCK = WORKSPACE / "promote-model.lock"
DRAFTS = WORKSPACE / "promote-drafts"
BUDGET = 300


def model(mode: str = "live"):  # noqa: ANN201
    """The world engine's local-only client with this step's log, lock and budget. The settings file is the loader's
    one source; ``REPOFORGE_WORLD_ENV_FILE`` overrides it."""
    from repoforge.world.llm import WorldModel

    env_file = os.environ.get("REPOFORGE_WORLD_ENV_FILE") or None
    return WorldModel(mode=mode, log_dir=LIVE / "decisions", also_logs=[DECISIONS], calls_log=LIVE / "model-calls.jsonl",
                      env_file=env_file, drafts_root=DRAFTS, lock=LOCK, budget=BUDGET)
