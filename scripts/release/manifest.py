"""Release Stage 2.4: ``tasks/MANIFEST.json``, one row per shipped package, checked against its ``task.toml``.

Row: id, tier, package path, contract, repo URL, tag, full commit SHA (from ``task.toml [metadata]``, checked to be
40 hex characters and equal to the contract's pin), spec hash (the IR spec's SHA-256 for spec-compiled tasks;
the contract's ``contract_sha256`` for contract-only tasks), and the package hash: the SHA-256 of the sorted list of
``<path> <sha256>`` of every package file except ``repoforge-build.json`` (the same tree hash the build-twice check
compares, so it is reproducible from a rebuild).

    python scripts/release/manifest.py <set.json> tasks/MANIFEST.json
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def tree(pkg: Path) -> str:
    rows = sorted(f"{p.relative_to(pkg).as_posix()} {hashlib.sha256(p.read_bytes()).hexdigest()}"
                  for p in pkg.rglob("*") if p.is_file() and p.name != "repoforge-build.json")
    return hashlib.sha256("\n".join(rows).encode()).hexdigest()


def main() -> None:
    items = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    rows, problems = [], []
    for it in items:
        pkg = ROOT / it["package"]
        tt = tomllib.loads((pkg / "task.toml").read_text(encoding="utf-8"))
        md = tt.get("metadata", {})
        ct = tomllib.loads((ROOT / it["contract"] / "contract.toml").read_text(encoding="utf-8"))
        sha = md.get("repo_commit", "")
        if not re.fullmatch(r"[0-9a-f]{40}", sha):
            problems.append(f"{it['id']}: repo_commit is not a full SHA: {sha!r}")
        if sha != ct["repo"]["commit"] or md.get("repo_tag") != ct["repo"]["tag"]:
            problems.append(f"{it['id']}: task.toml pin {md.get('repo_tag')}@{sha} differs from the contract's")
        if not md.get("repo_url"):
            problems.append(f"{it['id']}: task.toml has no repo_url")
        spec = ROOT / it["contract"] / "spec.ir.yaml"
        rows.append({"id": it["id"], "tier": it["tier"], "origin": it.get("origin", it["tier"]),
                     "path": it["package"], "contract": it["contract"],
                     "repo": md.get("repo_url"), "tag": md.get("repo_tag"), "commit": sha,
                     "spec_sha256": hashlib.sha256(spec.read_bytes()).hexdigest() if spec.is_file() else None,
                     "contract_sha256": md.get("contract_sha256"),
                     "package_sha256": tree(pkg), "task_name": tt.get("task", {}).get("name")})
    Path(sys.argv[2]).write_text(json.dumps({"tasks": rows, "count": len(rows),
                                             "package_sha256": "sha256 of sorted '<path> <sha256>' lines of every "
                                                               "package file except repoforge-build.json"},
                                            indent=1) + "\n", encoding="utf-8", newline="\n")
    print(len(rows), "rows;", "problems:", problems or "none")
    if problems:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
