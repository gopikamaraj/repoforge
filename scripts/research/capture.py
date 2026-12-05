"""Run a command and write its real output to an evidence file (Phase 0).

Usage: python scripts/research/capture.py <out-file> [--append] -- <command> [args...]
The file gets a header (command, UTC start, duration, exit code) followed by stdout+stderr verbatim.
"""

from __future__ import annotations

import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path


def main(argv: list[str]) -> int:
    if "--" not in argv:
        print(__doc__)
        return 2
    sep = argv.index("--")
    opts, cmd = argv[:sep], argv[sep + 1:]
    out = Path(opts[0])
    append = "--append" in opts[1:]
    started = datetime.now(UTC).isoformat(timespec="seconds")
    t0 = time.monotonic()
    proc = subprocess.run(cmd, capture_output=True)
    took = time.monotonic() - t0
    body = (proc.stdout + proc.stderr).decode("utf-8", "replace").replace("\r\n", "\n")
    header = (f"$ {' '.join(cmd)}\n# started {started} UTC, took {took:.1f}s, exit code {proc.returncode}\n\n")
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a" if append else "w", encoding="utf-8", newline="\n") as fh:
        fh.write(header + body + ("\n" if not body.endswith("\n") else "") + ("\n" if append else ""))
    print(f"exit {proc.returncode}, {took:.1f}s -> {out}")
    sys.stdout.write(body[-3000:])
    return proc.returncode


if __name__ == "__main__":
    from repoforge.stepper.entry import run_script  # every run is a captured session

    raise SystemExit(run_script(__file__, main))
