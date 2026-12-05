"""Part E: after copying ``tasks-factory/`` from ``research/factory-set`` to ``examples/factory-set/``, point its
indexes at the new folder and mark set B as shown, not counted. Package, contract and evidence files are not touched.

    python scripts/factory_set/import_set_b.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SET = ROOT / "examples" / "factory-set"
NOTE = ("> **Shown, not counted.** Copied from branch `research/factory-set`; no task here is part of the submission "
        "set (`tasks/`). 13 Harbor-accepted tasks with no hand-written spec, 7 with no model; one shape: new "
        "parameter types from 5 rules. The text below was written by that run, before the owner decided; its "
        "`tasks-factory/` is this folder.\n")


def write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def main() -> None:
    items = json.loads((SET / "set.json").read_text(encoding="utf-8"))
    for it in items:
        it["counted"] = False
        for key in ("contract", "package"):
            it[key] = it[key].replace("tasks-factory/", "examples/factory-set/")
    write(SET / "set.json", json.dumps(items, indent=1) + "\n")
    manifest = json.loads((SET / "MANIFEST.json").read_text(encoding="utf-8"))
    manifest["counted"] = False
    for it in manifest["tasks"]:
        for key in ("contract", "path"):
            it[key] = it[key].replace("tasks-factory/", "examples/factory-set/")
    write(SET / "MANIFEST.json", json.dumps(manifest, indent=1) + "\n")
    doc = (SET / "SUBMISSION_SET_B.md").read_text(encoding="utf-8")
    if "Shown, not counted" not in doc:
        title, rest = doc.split("\n", 1)
        write(SET / "SUBMISSION_SET_B.md", f"{title}\n\n{NOTE}{rest}")
    print(len(items), "tasks; counted:", sum(i["counted"] for i in items), "; paths exist:",
          all((ROOT / i["package"]).is_dir() and (ROOT / i["contract"]).is_dir() for i in items))


if __name__ == "__main__":
    main()
