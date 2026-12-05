"""Rebuild every world-engine output from the cache and the decision log (no model, no network): Stages 2-8."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from repoforge.world import stage2, stage3, stage5  # noqa: E402

S = ROOT / "scripts" / "research"
CLICK = ROOT / "workspace" / "click-full"


def run(*args: str) -> None:
    subprocess.run([sys.executable, *args], check=True, cwd=ROOT)


def main() -> None:
    stage2.run("replay")
    stage3.run("replay", 5)
    run(str(S / "world_fits.py"), "--replay-full")
    for t, ad, full, src, n in [("click", "click", CLICK, ["src/click"], 10), ("zod", None, None, [], 10),
                                ("blind-entity-framework-core", None, None, [], 10),
                                ("click-7.1.2", "click", CLICK, ["src/click"], 0)]:
        stage5.run(t, mode="replay", full_clone=full, src_paths=src, scenarios=n, adapter=ad, fit_name=t)
    run(str(S / "world_classify.py"), "--replay")
    run(str(S / "world_map.py"), "click", "--top", "13", "--replay")
    run(str(S / "world_realism.py"), "--replay")
    sys.path.insert(0, str(S))
    import world_model_free as MF  # the deterministic filter summary and the Stage 8 proxy

    MF.stage6_filter()
    MF.stage8_proxy()


if __name__ == "__main__":
    main()
