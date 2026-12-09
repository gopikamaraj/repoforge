"""A repository the update pipeline re-fits (step 8). The concrete targets are in ``adapters/world_targets.py``."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Target:
    name: str  # the fit's name under fits/
    repo: Path
    pin: str
    language: str
    limit_paths: tuple[str, ...] | None = None
