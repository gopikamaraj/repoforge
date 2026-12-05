"""Phase 1 commit replay (Stage 1): mechanical encodability verdicts for replay specs.

Usage: python scripts/research/replay.py <spec.ir.yaml> [<spec.ir.yaml> ...] [--rows N] [--tries N] [--out DIR]
       [--model | --model-only] [--stage S]
  --model:      Phase 3 ladder (binding, search, then the local model for what they leave unresolved)
  --model-only: Phase 3 calibration (the model alone; bindings and search off)

Each spec names its commit in ``repo.commit``. Writes <DIR>/<sha8>.json (the full record; default DIR:
docs/research/phase1/evidence/replay, Phase 2 passes its own) and prints the verdict. Docker runs are cached under workspace/replay/runs/.
See src/repoforge/synth/replay.py for the criteria.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from repoforge import trace
from repoforge.synth.replay import replay
from repoforge.trace import live

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "research" / "phase1" / "evidence" / "replay"


def foreign_containers() -> list[str]:
    out = subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True).stdout.split()
    return [n for n in out if not n.startswith("research-")]


def main(argv: list[str]) -> int:
    rows = int(argv[argv.index("--rows") + 1]) if "--rows" in argv else 20
    tries = int(argv[argv.index("--tries") + 1]) if "--tries" in argv else 400
    specs = [a for i, a in enumerate(argv) if a.endswith(".yaml")]
    out_dir = Path(argv[argv.index("--out") + 1]) if "--out" in argv else OUT
    out_dir.mkdir(parents=True, exist_ok=True)
    ladder: tuple[str, ...] = ("binding", "search")
    model = None
    if "--model" in argv or "--model-only" in argv:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from p3_common import model as make_model

        model = make_model()
        ladder = ("llm",) if "--model-only" in argv else ("binding", "search", "llm")
    stage = argv[argv.index("--stage") + 1] if "--stage" in argv else "?"
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    flow = os.environ.get("REPOFORGE_TRACE_FLOW") or ("phase3" if model else "phase1")
    with trace.run(flow=flow, prompt_doc="scripts/research/replay.py", settings={"argv": argv}):
        return _replay_all(argv, specs, out_dir, rows, tries, ladder, model, stage, head)


def _replay_all(argv: list[str], specs: list[str], out_dir: Path, rows: int, tries: int, ladder: tuple[str, ...],
                model: object, stage: str, head: str) -> int:
    for s in specs:
        if "--wait-docker" in argv:  # Phase 3: Docker etiquette before each replay (heavy Docker job)
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            from p3_common import EV, wait_docker

            wait_docker(EV / "docker-waits.log")
        foreign = foreign_containers()
        if trace.enabled():
            from repoforge.ir import load_feature

            sha8 = load_feature(Path(s)).repo.commit[:8]
            trace.unit("commit", sha8, unit_id=f"{trace.current_run_id()}:commit:{sha8}")
        rec = replay(Path(s), diff_rows=rows, compile_tries=tries, ladder=ladder, model=model, stage=stage)
        rec["foreign_containers_at_start"] = foreign
        rec["code_head"] = head
        (out_dir / f"{rec['commit'][:8]}.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8",
                                                       newline="\n")
        art = ROOT / "workspace" / "replay" / "artifacts" / rec["commit"][:12] / "compiled.diff"
        if rec["complete"].get("compile", {}).get("produced") and art.is_file():  # Phase 3: keep the patch
            (out_dir / f"{rec['commit'][:8]}.diff").write_bytes(art.read_bytes())
        imp = live.research(ROOT, os.environ.get("REPOFORGE_TRACE_FLOW") or ("phase3" if model else "phase1"))
        if imp is not None:  # REPOFORGE_TRACE=1: the records just written, as backfill-identical step events
            imp.replay(out_dir / f"{rec['commit'][:8]}.json", rec)
            live.link_rounds(imp)
        print(rec["commit"][:8], rec["verdict"], rec["complete"].get("reason", ""), flush=True)
    return 0


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
