"""Bugfix tasks: the extra spec mutants, the code search's edits, the contract rules and the image templates."""

from __future__ import annotations

from pathlib import Path

import pytest

from repoforge.adapters import get_adapter
from repoforge.contracts.loader import load_contract
from repoforge.contracts.models import FeatureContract, RepoRef
from repoforge.ir import load_feature
from repoforge.packaging.cards import changed_ops
from repoforge.packaging.render import render
from repoforge.synth.bug_mutants import bug_mutants
from repoforge.synth.bug_search import candidates, suspiciousness
from repoforge.synth.mutants import mutants

ROOT = Path(__file__).resolve().parents[2]
SOURCE = '''def pick(cli, env, limit):
    value = cli
    if value is None:
        value = env
    if value < limit:
        raise ValueError("small {value!r}")
    return value
'''


def test_each_bug_mutant_changes_one_operation_and_mutants_is_unchanged() -> None:
    f = load_feature(ROOT / "specs" / "click" / "era-probe" / "era-flags.ir.yaml")
    made = bug_mutants(f)
    assert made, "flag activation rules are mutable"
    for m in made:
        assert len(changed_ops(f, m.feature)) == 1, m.id
        assert m.id.startswith("b")
    assert all(m.id.startswith("m") for m in mutants(f))


def test_code_search_edits_compile_and_each_is_one_edit_of_the_source() -> None:
    ranked = [("mod.py", n) for n in range(1, 8)]
    edits = list(candidates({"mod.py": SOURCE}, ranked))
    kinds = {e.operator for e in edits}
    assert {"force-true", "force-false", "swap-compare", "delete-statement", "negate", "conversion",
            "swap-branches"} <= kinds
    for e in edits:
        compile(e.source, "mod.py", "exec")
        assert e.source != SOURCE
    flipped = next(e for e in edits if e.operator == "swap-compare" and e.line == 5)
    assert "value <= limit" in flipped.source


def test_code_search_order_is_deterministic_and_most_specific_lines_come_first() -> None:
    traces = {"t1": {("a.py", 1), ("a.py", 2)}, "t2": {("a.py", 1)}, "t3": {("a.py", 1)}}
    assert suspiciousness(traces, {"t1"})[0] == ("a.py", 2)
    ranked = [("mod.py", 5)]
    assert list(candidates({"mod.py": SOURCE}, ranked)) == list(candidates({"mod.py": SOURCE}, ranked))


def test_a_setup_patch_is_for_bugfix_tasks_only() -> None:
    data = load_contract(ROOT / "contracts" / "research-ir" / "max-uses").contract.model_dump(mode="json")
    data["setup_patch"] = "setup.diff"
    with pytest.raises(ValueError, match="only valid for a bugfix task"):
        FeatureContract.model_validate(data)


def test_the_bugfix_image_keeps_neither_the_pin_nor_the_patch() -> None:
    adapter = get_adapter("click")
    repo = RepoRef(url="https://example.invalid/r", tag="1", commit="a" * 40, adapter="click")
    text = adapter.bugfix_dockerfile(repo)
    final = text.split("FROM ")[-1]
    assert "rm -rf .git" in text and "git commit -q -m 'project snapshot'" in text
    assert "setup.patch" not in final and "git fetch" not in final
    assert "COPY --from=source /app /app" in final


def test_existing_packages_render_without_the_bugfix_template() -> None:
    loaded = load_contract(ROOT / "contracts" / "research-ir" / "max-uses")
    files = render(loaded, ROOT / "unused")
    assert "environment/setup.patch" not in files
    assert b" AS source" not in files["environment/Dockerfile"]
