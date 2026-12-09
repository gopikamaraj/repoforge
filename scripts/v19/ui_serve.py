"""v1.9 Stage 8: serve the UI for the Playwright check (``ui_check.py``).

    python scripts/v19/ui_serve.py <port> [--fake <dir>]

``--fake``: the creation job and the block 2 build run ``tests/fixtures/v19ui/fake_factory.py`` and write under <dir>
(no model, no Docker; for checking the page's behaviour). Without it the real factory runs.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    port = int(sys.argv[1])
    if "--fake" in sys.argv:
        from repoforge.ui import create, runner

        runs = Path(sys.argv[sys.argv.index("--fake") + 1]) / "runs"
        runs.mkdir(parents=True, exist_ok=True)
        fake = [sys.executable, str(ROOT / "tests" / "fixtures" / "v19ui" / "fake_factory.py"), str(runs)]
        create.RUNS = runner.MADE_RUNS = runs
        create.JOBS = runs.parent / "jobs"
        create.LOCK = create.JOBS / ".lock"
        create.COMMAND_PREFIX = [*fake, "ready"]
        runner.FACTORY_PREFIX = [*fake, "build"]
        runner.RUNS = runs.parent / "ui-runs"
        runner.LOCK = runner.RUNS / ".lock"
        runner.docker_containers = lambda: []
    from repoforge.ui.server import serve

    serve(port, rebuild=False)


if __name__ == "__main__":
    main()
