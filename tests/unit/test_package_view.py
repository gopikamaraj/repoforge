"""Stage 1 of the package runner: the package view reads the frozen packages and agrees with their own files."""

import hashlib
import json
from pathlib import Path

import pytest

from repoforge.ui import package_api as P

ROOT = Path(__file__).resolve().parents[2]
ROWS = [r["id"] for r in P.manifest_rows()]


def test_all_21_packages_listed():
    assert len(ROWS) == 21
    assert len(P.packages({}, {})["packages"]) == 21


@pytest.mark.parametrize("mid", ROWS)
def test_package_parts_match_the_files(mid):
    d = P.package({"id": mid}, {})
    base = ROOT / d["path"]
    assert d["instruction"]["sha256"] == hashlib.sha256((base / "instruction.md").read_bytes()).hexdigest()
    assert d["task_toml"]["sha256"] == hashlib.sha256((base / "task.toml").read_bytes()).hexdigest()
    assert d["files_checked_against_build_record"] is True
    f2p = json.loads((base / "tests/fail_to_pass.json").read_text(encoding="utf-8"))
    p2p = json.loads((base / "tests/pass_to_pass.json").read_text(encoding="utf-8"))
    t = d["tests"]
    assert len(t["feature"]) == len(f2p)
    assert t["pass_to_pass_total"] == len(p2p)  # regression + guard tests are the pass-to-pass list
    assert t["regression_count"] == 2434
    assert sum(g["count"] for g in t["groups"]) == 2434
    assert d["task_toml"]["highlight"]["base_commit"] == "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
    assert d["task_toml"]["highlight"]["license"] == "BSD-3-Clause"


def test_counted_tasks_have_53_wrong_solutions():
    n = sum(len(P.package({"id": r["id"]}, {})["wrong_solutions"]) for r in P.manifest_rows() if r.get("counted"))
    assert n == 53


def test_unknown_and_bad_ids_refused():
    with pytest.raises(KeyError):
        P.package({"id": "nope"}, {})
    with pytest.raises(ValueError):
        P.package({"id": "../x"}, {})
