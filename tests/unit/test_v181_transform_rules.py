"""v1.8.1: strip and lower appear in the numbered Rules, in spec order; the shipped instructions are what the code
renders; older runs can still be rendered as they were."""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

import pytest

from repoforge.ir import load_feature

ROOT = Path(__file__).resolve().parents[2]
TASKS = ("strip-value", "trim-whitespace", "trim-value-min-size-value-regex")


@pytest.fixture(scope="module")
def pipe():
    sys.path.insert(0, str(ROOT / "scripts" / "research"))
    spec = importlib.util.spec_from_file_location("pipeline_v181", ROOT / "scripts/research/pipeline.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("task", TASKS)
def test_whitespace_rule_is_listed_before_the_checks(pipe, task: str) -> None:
    contract = ROOT / "contracts/click/specgen" / task
    f = load_feature(contract / "spec.ir.yaml")
    cases = pipe.derive_cases(f)
    text = pipe.render_instruction(f, cases, pipe.STYLE)
    assert text == (contract / "instruction.md").read_bytes().decode("utf-8")
    assert text == (ROOT / f"tasks/specgen/click-{task}/instruction.md").read_bytes().decode("utf-8")
    rules = re.findall(r"^\d+\. \*\*([^.]+?) \(", text.split("## Rules", 1)[1].split("## Errors", 1)[0], re.M)
    at = rules.index("Whitespace")
    assert all(rules.index(r) > at for r in rules if r in ("Length", "Pattern", "Choice"))
    old = pipe.render_instruction(f, cases, pipe.STYLE, transform_rules=False)
    assert "**Whitespace" not in old and old != text
