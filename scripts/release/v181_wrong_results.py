"""v1.8.1: copy the test results of every wrong-solution run out of its raw Harbor archive, as plain files with home
folders replaced by ``<home>``, so that the public copy (which leaves the archives out) still has them:
``evidence/validation/<task>/<v16|v181>/wrong/<solution>/{verifier/*, result.json, console.txt}``.

    python scripts/release/v181_wrong_results.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from repoforge.ui import package_api, runner

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("v16vs", ROOT / "scripts/release/v16_validate_set.py")
V = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V)  # type: ignore[union-attr]


def main() -> None:
    done, missing = 0, []
    for row in json.loads((ROOT / "tasks/MANIFEST.json").read_text(encoding="utf-8"))["tasks"]:
        ev = ROOT / "evidence" / "validation" / row["id"]
        matrix = ev / ("v181" if (ev / "v181").is_dir() else "v16")
        for w in package_api.wrong_solutions(package_api.resolve(row["id"])):
            tars = sorted(matrix.glob(f"build1/*/*/runs/wrong-{w['id']}-a1-*.tar.gz"))
            if not tars:
                missing.append(f"{row['id']}:{w['id']}")
                continue
            files = runner.files_from_tar(tars[0])
            keep = {k: v for k, v in files.data.items() if k.startswith("verifier/") or k == "result.json"}
            if "console.txt" in files.extra:
                keep["console.txt"] = files.extra["console.txt"]
            for rel, data in keep.items():
                dest = matrix / "wrong" / w["id"] / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(V.redact(data))
            done += 1
    print(f"wrong-solution runs copied: {done}; without an archive: {missing}")


if __name__ == "__main__":
    main()
