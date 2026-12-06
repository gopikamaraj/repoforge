"""``--validate quick``: the local pytest runner, the Harbor plan, the marking, and the RAM floor."""

from __future__ import annotations

import subprocess
from pathlib import Path
from types import SimpleNamespace

from repoforge.intent import quick
from repoforge.packaging import validate as V

PATCH = ("--- a/src/mini/__init__.py\n+++ b/src/mini/__init__.py\n@@ -1 +1 @@\n-VALUE = 1\n+VALUE = 2\n")
TESTS = "import mini\n\ndef test_value():\n    assert mini.VALUE == 2\n"


def make_checkout(tmp_path: Path) -> Path:
    app = tmp_path / "pin"
    (app / "src" / "mini").mkdir(parents=True)
    (app / "src" / "mini" / "__init__.py").write_text("VALUE = 1\n", encoding="utf-8", newline="\n")
    (app / "pyproject.toml").write_text("[tool.pytest.ini_options]\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=app, check=True)
    return app


def test_local_pytest_fails_at_the_pin_and_passes_with_the_patch(tmp_path):
    ck = make_checkout(tmp_path)
    at_pin = quick.run_tests({"test_feature.py": TESTS}, None, checkout=ck, keep=tmp_path / "keep")
    assert at_pin.applied and at_pin.counts() == {"failed": 1}
    with_patch = quick.run_tests({"test_feature.py": TESTS}, PATCH, checkout=ck)
    assert with_patch.applied and with_patch.counts() == {"passed": 1}
    assert (ck / "src/mini/__init__.py").read_text(encoding="utf-8") == "VALUE = 1\n"     # the checkout is never touched
    assert (tmp_path / "keep" / "junit.xml").is_file()


def test_a_patch_that_does_not_apply_is_reported_not_run(tmp_path):
    ck = make_checkout(tmp_path)
    r = quick.run_tests({"test_feature.py": TESTS}, PATCH.replace("VALUE = 1", "VALUE = 9"), checkout=ck)
    assert not r.applied and r.outcomes == {} and r.returncode == 90


def test_quick_plan_is_one_nop_and_one_oracle_full_plan_is_the_whole_matrix():
    wrong = [SimpleNamespace(id="m1", expect_failing=("a",)), SimpleNamespace(id="m2", expect_failing=())]
    labels = lambda q: [p[0] for p in V._plan(wrong, Path("pkg"), q)]  # noqa: E731
    assert labels(True) == ["oracle", "nop"]
    assert labels(False) == ["oracle", "nop", "wrong-m1", "wrong-m2", "oracle-repeat"]


def test_a_quick_report_says_it_is_quick():
    report = {"package": "p", "verdict": "QUICK_OK", "validation": "quick", "validation_id": "v", "build_id": "b",
              "contract_sha256": "0" * 64, "total_wall_seconds": 1, "runs": [], "reasons": []}
    text = V.summary_markdown(report)
    assert "Quick validation" in text and "QUICK_OK" in text and "not the full matrix" in text
    assert "Quick validation" not in V.summary_markdown({**report, "verdict": "ACCEPTED", "validation": "full"})


def test_ram_floor_is_two_gb_and_the_env_var_overrides_it(monkeypatch):
    from repoforge.instance import run as inst
    from repoforge.irloop import stages

    monkeypatch.delenv("REPOFORGE_MIN_FREE_GB", raising=False)
    assert stages.min_free_gb() == 2.0 and inst.min_free_gb() == 2.0
    monkeypatch.setenv("REPOFORGE_MIN_FREE_GB", "5.5")
    assert stages.min_free_gb() == 5.5 and inst.min_free_gb() == 5.5
    monkeypatch.setenv("REPOFORGE_MIN_FREE_GB", "lots")
    assert stages.min_free_gb() == 2.0


def test_harbor_keeps_its_environment_between_runs_unless_told_not_to(monkeypatch):
    monkeypatch.delenv("REPOFORGE_HARBOR_DELETE", raising=False)
    assert V.keep_environment() == ["--no-delete"]
    monkeypatch.setenv("REPOFORGE_HARBOR_DELETE", "1")
    assert V.keep_environment() == []
