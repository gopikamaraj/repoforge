"""Release Stage 4.7: the UI's evidence files for the release set, converted from the release records.

The UI (``src/repoforge/ui/factory_data.py``) reads duplicate pairs in the P2-D7 format and build-twice results in
the P5-D16 format. This writes both from the release's own records, so the pages show the release set's numbers:

- ``docs/release/evidence/d7-release.json``: ``pairs`` of ``{a, b, function, line}`` from
  ``docs/release/evidence/nearest.json`` (task ids are contract folder names; the excluded copies whose names clash
  with a shipped task, ``research-ir/conflicts-with``, ``research-ir/duration`` and
  ``generated-step3c/format-help-list``, are left out);
- ``docs/release/evidence/build-twice-release.json``: one row per shipped task from ``evidence/validation/results-*.json``.

    python scripts/release/ui_data.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLASH = {"research-ir/conflicts-with", "research-ir/duration", "click/generated-step3c/format-help-list"}


def main() -> None:
    near = json.loads((ROOT / "docs/release/evidence/nearest.json").read_text(encoding="utf-8"))
    pairs, seen = [], set()
    for a, t in near["tasks"].items():
        if a in CLASH:
            continue
        for r in t["rows"]:
            b = r["against"]
            if b in CLASH:
                continue
            key = tuple(sorted((a, b)))
            if key in seen:
                continue
            seen.add(key)
            pairs.append({"a": a.split("/")[-1], "b": b.split("/")[-1], "function": r["function_level"],
                          "line": r["changed_line"]})
    (ROOT / "docs/release/evidence/d7-release.json").write_text(
        json.dumps({"threshold": near["threshold"], "source": "docs/release/evidence/nearest.json (release rebuild)",
                    "pairs": pairs}, indent=1) + "\n", encoding="utf-8", newline="\n")
    rows = {}
    for f in sorted((ROOT / "evidence/validation").glob("results-*.json")):
        for vid, r in json.loads(f.read_text(encoding="utf-8")).items():
            feat = r["contract"].rstrip("/").split("/")[-1]
            rows[feat] = {"a_files_differ": r.get("files_differ"), "a_build_json_fields_differ": r.get("build_json_fields_differ"),
                          "b_images": {k: {"identical": v.get("identical"), "entries": [v.get("entries")] * 2,
                                           "tree_sha256": v.get("tree_sha256")} for k, v in (r.get("images") or {}).items()},
                          "c_harbor": {"same": (r.get("harbor") or {}).get("same"),
                                       "build1": (r.get("harbor") or {}).get("build1"),
                                       "build2": (r.get("harbor") or {}).get("build2")},
                          "tree_sha256_build1": (r.get("package_tree_sha256") or [None, None])[0],
                          "tree_sha256_build2": (r.get("package_tree_sha256") or [None, None])[1],
                          "identical": r.get("identical"), "evidence": f"evidence/validation/{vid}"}
    (ROOT / "docs/release/evidence/build-twice-release.json").write_text(
        json.dumps({"compared": ["(a) package files, and build json minus the volatile fields",
                                 "(b) image file trees by content", "(c) Harbor verdicts"],
                    "volatile_fields": ["build_id", "built_at", "contract_dir", "calibration.image_build_seconds",
                                        "calibration.runs.*.logs", "calibration.runs.*.seconds",
                                        "calibration.env_image_id", "calibration.verifier_image_id"],
                    "contracts": rows}, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(len(pairs), "pairs;", len(rows), "build-twice rows")


if __name__ == "__main__":
    main()
