"""Where the world engine keeps its files (relative to the repository root)."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORLD = ROOT / "world"
GRAPH = WORLD / "graph"
CACHE = WORLD / "cache"  # git-ignored: fetched sources
CACHE_INDEX = WORLD / "cache-index.json"
DECISIONS = WORLD / "decisions"  # the model's answers, keyed by prompt hash (replay)
DOCS = ROOT / "docs" / "research" / "world"
EVIDENCE = DOCS / "evidence"
CALLS_LOG = EVIDENCE / "model-calls.jsonl"
WORKSPACE = ROOT / "workspace"
LIVE = ROOT / "runs" / "model" / "world"  # git-ignored: what model runs write (committed files are never touched)
LOCK = WORKSPACE / "world-model.lock"
DRAFTS = WORKSPACE / "world-drafts"


def is_live(model: object, mode: str) -> bool:
    """A live stage, or a replay of one (it used answers that only the live decision log holds)."""
    return mode == "live" or bool(getattr(model, "used_live_log", False))


def out(live: bool, path: Path) -> Path:
    """Where a stage writes ``path`` (a file or folder under ``world/``): the committed file, or for a model run its
    mirror under ``LIVE``."""
    if not live:
        return path
    mirror = LIVE / path.relative_to(WORLD)
    mirror.parent.mkdir(parents=True, exist_ok=True)
    return mirror


def read(live: bool, path: Path) -> Path:
    """What a live stage reads: an earlier model run's output if there is one, else the committed file."""
    mirror = LIVE / path.relative_to(WORLD)
    return mirror if live and mirror.exists() else path


def model(mode: str = "live"):  # noqa: ANN201
    """The settings file is the loader's one source; ``REPOFORGE_WORLD_ENV_FILE`` overrides it for the world engine
    (WC-D11: a path that does not exist makes the loader use environment variables only)."""
    import os

    from repoforge.world.llm import WorldModel

    env_file = os.environ.get("REPOFORGE_WORLD_ENV_FILE") or None
    return WorldModel(mode=mode, log_dir=LIVE / "decisions", also_logs=[DECISIONS], calls_log=LIVE / "model-calls.jsonl",
                      env_file=env_file, drafts_root=DRAFTS, lock=LOCK)
