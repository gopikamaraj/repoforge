"""Intent synthesis: from a repository pin to verified, chosen, compiled intents (research branch only)."""

from __future__ import annotations

from typing import Any


def brief_cell(f: Any) -> dict[str, str]:
    from repoforge.irloop import brief

    family, n = brief.cell_of(f)
    return {"family": family, "interacting": n}
