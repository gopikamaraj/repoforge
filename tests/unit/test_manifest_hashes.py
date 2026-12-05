"""``tasks/MANIFEST.json``: every ``package_sha256`` is the hash of the shipped package (UB1: v1.6 shipped stale values)."""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("release_manifest", ROOT / "scripts" / "release" / "manifest.py")
_manifest = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_manifest)


def test_every_manifest_package_hash_matches_the_shipped_package():
    data = json.loads((ROOT / "tasks" / "MANIFEST.json").read_text(encoding="utf-8"))
    rows = data["tasks"]
    assert rows and len(rows) == data["count"]
    wrong = {r["id"]: (r["package_sha256"][:12], got[:12]) for r in rows
             if (got := _manifest.tree(ROOT / r["path"])) != r["package_sha256"]}
    assert not wrong, f"stale package_sha256 (manifest, recomputed): {wrong}"


def test_every_shipped_package_has_a_manifest_row():
    rows = json.loads((ROOT / "tasks" / "MANIFEST.json").read_text(encoding="utf-8"))["tasks"]
    shipped = {p.parent.relative_to(ROOT).as_posix() for p in (ROOT / "tasks").rglob("task.toml")}
    assert shipped == {r["path"] for r in rows}
