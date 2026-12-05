"""Phase 2: the D7 functions-touched overlap of candidate task specs, before building them.

Phase 1's measure (``p1_overlap.py``: compile at the pin, map changed lines to enclosing functions, Jaccard against
every existing contract and pairwise among the candidates; duplicate if >= 0.5), written to a Phase 2 evidence dir.

Usage: python scripts/research/p2_overlap.py <out-dir> <spec.ir.yaml> ...
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p1_overlap  # noqa: E402


def main(argv: list[str]) -> int:
    p1_overlap.OUT = Path(argv[0])
    return p1_overlap.main(argv[1:])


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
