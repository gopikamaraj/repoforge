"""Participant Guide rule 6: partial credit on fail-to-pass tests, 0.0 if any pass-to-pass test fails."""
import json
import subprocess
import sys
from pathlib import Path

SCORE = Path(__file__).resolve().parents[2] / "src/repoforge/packaging/assets/score.py"


def junit(path: Path, cases: dict[str, bool], classname: str = "t") -> None:
    body = "".join(
        f'<testcase classname="{classname}" name="{n}">' + ("" if ok else "<failure/>") + "</testcase>"
        for n, ok in cases.items())
    bad = sum(not ok for ok in cases.values())
    path.write_text(f'<testsuites><testsuite tests="{len(cases)}">{body}</testsuite></testsuites>', encoding="utf-8")
    return 1 if bad else 0


def run(tmp_path, feat, reg):
    tests, logs = tmp_path / "tests", tmp_path / "logs"
    tests.mkdir(), logs.mkdir()
    (tests / "verifier.json").write_text(json.dumps({"feature_id": "name", "regression_id": "classname"}))
    (tests / "feature_tests.txt").write_text("\n".join(["f1", "f2", "f3", "f4", "g1"]) + "\n")
    (tests / "fail_to_pass.json").write_text(json.dumps(["f1", "f2", "f3", "f4"]))
    (tests / "regression_baseline.txt").write_text("t::r1\nt::r2\n")
    frc = junit(logs / "feature-junit.xml", feat)
    rrc = junit(logs / "regression-junit.xml", reg)
    subprocess.run([sys.executable, "-I", str(SCORE), str(tests), str(logs), str(frc), str(rrc), "ok"],
                   check=True, capture_output=True)
    return json.loads((logs / "reward.json").read_text())["reward"]


ALL = {"f1": True, "f2": True, "f3": True, "f4": True, "g1": True}
REG = {"r1": True, "r2": True}


def test_oracle_is_one(tmp_path):
    assert run(tmp_path, ALL, REG) == 1.0


def test_nop_is_zero(tmp_path):
    assert run(tmp_path, {**ALL, "f1": False, "f2": False, "f3": False, "f4": False}, REG) == 0.0


def test_partial_credit(tmp_path):
    assert run(tmp_path, {**ALL, "f4": False}, REG) == 0.75


def test_regression_failure_zeroes(tmp_path):
    assert run(tmp_path, ALL, {**REG, "r2": False}) == 0.0


def test_guard_failure_zeroes(tmp_path):
    assert run(tmp_path, {**ALL, "g1": False}, REG) == 0.0
