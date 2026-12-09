"""v1.9: copy each Harbor-accepted v1.9 task's contract into examples/v19/ (shown, not counted) with a provenance.json read
by ``intent.skip.committed_v19`` (page-made runs never re-create these tasks), and write its set file,
then the variation cards for sets A, B and v1.9 together, into docs/v19/ (docs/variation/ is not touched).

    python scripts/v19/collect.py v19-e1-code v19-e5-code ...

The contract folders are copied byte for byte from the git-ignored run folders
(docs/research/factory-set/runs/<run>/work/<idea>/build/contracts/<task>/); nothing in them is edited.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "docs" / "research" / "factory-set" / "runs"
OUT = ROOT / "examples" / "v19"


def main(runs: list[str]) -> None:
    items = []
    for run in runs:
        for path in sorted((RUNS / run / "code").glob("*/build.json")):
            b = json.loads(path.read_text(encoding="utf-8"))
            if not b.get("accepted"):
                continue
            c = json.loads((RUNS / run / "candidates" / f"{b['pid']}.json").read_text(encoding="utf-8"))
            src = RUNS / run / "work" / b["pid"] / "build" / "contracts" / b["task"]
            dst = OUT / b["task"] / "contract"
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(src, dst)
            prov = {"set": "v1.9", "counted": False, "run_id": run, "candidate": b["pid"], "chooser": c.get("chooser"),
                    "model": c.get("model"), "source": "world-gap", "gap": c.get("gap"), "rules": c.get("rules"),
                    "attach_point": c.get("target"), "cell": c.get("cell"), "type_name": c.get("type_name"),
                    "lean": c.get("lean"), "package_sha256": b.get("package_sha256"),
                    "fewest_failing_feature_tests": b.get("fewest_failing_feature_tests")}
            (OUT / b["task"] / "provenance.json").write_text(json.dumps(prov, indent=1, sort_keys=True) + "\n",
                                                            encoding="utf-8", newline="\n")
            items.append({"id": f"v19-{b['task']}", "task": b["task"], "set": "v1.9", "counted": False,
                          "chooser": c.get("chooser"), "model": c.get("model"), "source": "world-gap", "run": run,
                          "idea": b["pid"], "contract": f"examples/v19/{b['task']}/contract",
                          "package_sha256": b.get("package_sha256")})
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "set.json").write_text(json.dumps(items, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(items)} accepted v1.9 contracts -> examples/v19/")
    exe = Path(sys.executable).with_name("repoforge.exe")
    cmd = [str(exe if exe.is_file() else "repoforge"), "variation", "cards", "--set", "tasks/set.json",
           "--set", "examples/factory-set/set.json", "--set", "examples/v19/set.json",
           "--out", "docs/v19/VARIATION_CARDS_V19.md", "--json-out", "docs/v19/cards-v19.json"]
    subprocess.run(cmd, cwd=ROOT, check=True)


if __name__ == "__main__":
    main(sys.argv[1:])
