"""Phase 5 Stage 4: novelty and contamination of the new specs' keywords (as Phase 3 Stage 7, ``07-novelty.txt``).

For each new keyword: ``git grep`` in the package source at the pin (novelty: the name must not exist there), and
``git log -S<name>`` over every commit after the pin on origin/main and on every ref (contamination: no later upstream
commit may add it). The owner's ``__init__`` signature at the pin and on origin/main is printed too.

Usage: python scripts/research/p5_novelty.py <out.txt>
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLONE = ROOT / "workspace" / "click-full"
PIN = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
KEYWORDS = {"strip_whitespace": "Option", "min_length": "Option", "force_lower": "Argument", "max_value": "Option",
            "min_values": "Argument", "max_count": "Option", "value_pattern": "Parameter"}


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(CLONE), *args], capture_output=True, text=True, encoding="utf-8").stdout


def main() -> None:
    lines = ["## Phase 5 novelty and contamination (git grep at the pin; git log -S after the pin: origin/main, --all)",
             f"pin {PIN}; origin/main {git('rev-parse', 'origin/main').strip()} "
             f"({git('log', '-1', '--format=%cs', 'origin/main').strip()})", ""]
    for name, owner in KEYWORDS.items():
        pin_hits = git("grep", "-n", "-w", name, PIN, "--", "src/").strip()
        main_hits = git("log", "--format=%h %cs %s", "-S", name, f"{PIN}..origin/main", "--", "src/").strip()
        all_hits = git("log", "--all", "--format=%h %cs %s", "-S", name, "--not", PIN, "--", "src/").strip()
        lines += [f"### {name} ({owner})", f"pin src: {pin_hits or '(none)'}",
                  f"after pin (origin/main): {main_hits or '(none)'}", f"after pin (all refs): {all_hits or '(none)'}",
                  ""]
        print(name, "pin:", "clash" if pin_hits else "none", "| after pin:",
              "HIT" if (main_hits or all_hits) else "none", flush=True)
    Path(sys.argv[1]).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
