"""Repository-specific settings of the commit replay harness (``repoforge.synth.replay``).

The harness itself names no repository; this adapter module says where the full clone lives, which Docker
image runs the tests, and which neutral pytest config is used (P1-D5).
"""

from __future__ import annotations

CLONE_DIR = "click-full"  # under <worktree>/workspace/
IMAGE = "research-click-env:8.5.1"
# Neutral config (P1-D5). click's own config deselects its ``stress`` tests (``-m 'not stress'``, since 2026);
# the neutral config does the same for every commit (a no-op where the marker does not exist).
NEUTRAL_INI = ("[pytest]\naddopts = -p no:cacheprovider -m \"not stress\"\n"
               "markers =\n    stress: click's high-iteration stress tests (deselected)\n")
