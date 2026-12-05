"""Pure rendering of a package from the golden contract (no Docker)."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

from repoforge.adapters import get_adapter
from repoforge.contracts.loader import load_contract
from repoforge.packaging.render import package_name, render

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "contracts" / "click" / "conflicts-with"


def test_render_produces_every_harbor_file_with_lf_and_no_placeholders(tmp_path):
    loaded = load_contract(GOLDEN)
    files = render(loaded, tmp_path)
    assert set(files) == {
        ".gitignore", "task.toml", "instruction.md", "README.md", "environment/Dockerfile", "solution/patch.diff",
        "solution/solve.sh", "tests/Dockerfile", "tests/test.sh", "tests/score.py", "tests/test_feature.py",
        "tests/verifier.json",
    }
    assert "tests/test_outputs.py" not in files  # Step 1 leftover is gone
    for rel, data in files.items():
        assert b"\r" not in data, rel
        assert b"{{" not in data or rel in ("tests/test_feature.py",), rel
    assert files["solution/patch.diff"] == (GOLDEN / "reference.diff").read_bytes()
    assert package_name(loaded) == "click-conflicts-with"


def test_task_toml_is_valid_and_carries_the_pin(tmp_path):
    loaded = load_contract(GOLDEN)
    toml = tomllib.loads(render(loaded, tmp_path)["task.toml"].decode())
    assert toml["task"]["name"] == "repoforge/click-conflicts-with"
    assert toml["artifacts"] == ["/app"] and toml["verifier"]["environment_mode"] == "separate"
    meta = toml["metadata"]
    assert meta["repo_commit"] == "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1" and meta["repo_tag"] == "8.5.1"
    assert meta["task_type"] == "feature" and meta["contract_sha256"] == loaded.contract_sha256
    assert meta["variation_rule_kinds"] == ["source-precedence", "cross-parameter", "ordering", "error-format"]
    assert meta["public_prior_attempt"] == "none" and meta["public_prior_attempt_urls"] == []
    assert "upstream_issue" not in meta


def test_test_sh_has_the_stall_fix_and_adapter_values(tmp_path):
    files = render(load_contract(GOLDEN), tmp_path)
    sh = files["tests/test.sh"].decode()
    adapter = get_adapter("click")
    # precheck output goes to a file, never through a $(...) pipe that a daemon could hold open
    assert '> "$WORK/import-check.txt" 2>&1' in sh
    assert "CLICK_FILE=$(" not in sh and "as_verifier python -c" in sh
    assert sh.count("kill_verifier_processes\n") >= 3
    assert f"PRISTINE={adapter.pristine_dir}" in sh and "/app/src/click/" in sh
    assert json.loads(files["tests/verifier.json"]) == {"feature_id": "name", "regression_id": "classname"}


def test_dockerfiles_are_pinned_and_verifier_has_no_app(tmp_path):
    files = render(load_contract(GOLDEN), tmp_path)
    env, ver = files["environment/Dockerfile"].decode(), files["tests/Dockerfile"].decode()
    for text in (env, ver):
        assert "FROM python:3.12-slim@sha256:" in text and "uv:0.13.1@sha256:" in text
        assert "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1" in text
    assert "rm -rf /app" in ver and "COPY . /tests/" in ver and "useradd --uid 10001" in ver
    assert "rm -rf /app" not in env and "test_feature" not in env and "patch.diff" not in env
