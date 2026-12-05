"""The strength gate of new intent runs: it counts feature tests only and derives extra cases the interpreter judges."""
from __future__ import annotations

from pathlib import Path

from repoforge.adapters.click_bindings.tests_render import render_module
from repoforge.intent import strength
from repoforge.ir import load_feature
from repoforge.synth.cases import derive_cases

ROOT = Path(__file__).resolve().parents[2]


def test_strength_counts_feature_tests_only() -> None:
    kept = [{"id": "weak", "failing": ["test_x[c001]", "test_guard_without_keyword"]},
            {"id": "strong", "failing": ["test_x[c001]", "test_x[c002]", "test_x[c003]"]}]
    assert strength.weak(kept) == {"weak": 1}


def test_extra_cases_follow_the_interpreter() -> None:
    feature = load_feature(ROOT / "contracts/click/specgen/strip-value/spec.ir.yaml")
    cases = derive_cases(feature)
    extra = strength.boundary_cases(feature, cases)
    assert extra and all(c.case_id.startswith("x") for c in extra)
    assert [c.inv for c in extra] == [c.inv for c in strength.boundary_cases(feature, cases)]
    compile(render_module(feature, cases + extra, []), "test_feature.py", "exec")
