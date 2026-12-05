"""The Lean layer's Python side, offline and without Lean: the generator is deterministic and reads the committed
tests, the committed manifests are consistent, the certify step skips cleanly without Lean, and the law and task
sources contain no banned construct."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
LEAN = ROOT / "lean"


def test_generator_is_deterministic_and_matches_the_committed_module():
    from repoforge.lean import certify as C
    from repoforge.lean import spec_to_lean as S

    ts = C.contract_task("contracts/research-ir/max-uses")
    killing, source = C.killing_evidence(ts)
    src = (ROOT / ts.tests).read_text(encoding="utf-8")
    a = S.generate(ts.task, ROOT / ts.spec, src, ts.shipped, killing)
    b = S.generate(ts.task, ROOT / ts.spec, src, ts.shipped, killing)
    assert a.lean == b.lean
    assert a.lean == (LEAN / "RepoForgeIR" / "Tasks" / "MaxUses.lean").read_text(encoding="utf-8")


def test_test_module_reader_finds_every_case():
    from repoforge.lean import testcases as TC

    tm = TC.parse((ROOT / "contracts/research-ir/max-uses/test_feature.py").read_text(encoding="utf-8"))
    assert len(tm.rows) == 40 and len(tm.invocations) == 18 and not tm.other
    assert sum(c.plain for c in tm.invocations) == 3


def test_interpreter_agrees_with_every_committed_test_of_the_certified_tasks():
    for man in sorted((LEAN / "certificates").glob("*.json")):
        if man.stem in ("summary", "check-times"):
            continue
        m = json.loads(man.read_text(encoding="utf-8"))
        assert m.get("interpreter_vs_tests", []) == [], man.stem


def test_committed_manifests_are_all_checked_with_standard_axioms():
    standard = {"propext", "Quot.sound", "Classical.choice"}
    for man in sorted((LEAN / "certificates").glob("*.json")):
        if man.stem in ("summary", "check-times"):
            continue
        m = json.loads(man.read_text(encoding="utf-8"))
        for c in m["certificates"]:
            assert c["checked"] is True, (man.stem, c["id"])
            assert set(c["axioms"]) <= standard, (man.stem, c["id"], c["axioms"])


def test_no_banned_construct_in_lean_sources():
    from repoforge.lean import certify as C

    assert C.scan_banned() == []


def test_certify_step_skips_without_lean(monkeypatch):
    from repoforge.lean import certify as C

    monkeypatch.setenv("REPOFORGE_LEAN", "off")
    assert C.lake() is None


def test_crosscheck_reports_have_no_disagreement():
    reports = sorted((LEAN / "crosscheck").glob("*.json"))
    assert reports
    for r in reports:
        d = json.loads(r.read_text(encoding="utf-8"))
        assert d["disagreements"] == [], r.stem
        assert d["compared"]["random"] + d["compared"]["wide"] >= 1000, r.stem


@pytest.mark.parametrize("key,text,expected", [
    ("count", "3", {"nat": 3}), ("raw.repr", "'a=b'", {"repr": {"one": {"str": "a=b"}}}),
    ("choices.repr", "'fast', 'slow'", {"reprs": ["fast", "slow"]}), ("envvar", "None", {"envvar": None})])
def test_field_inversion(key, text, expected):
    import yaml

    from repoforge.ir.models import Feature
    from repoforge.lean import crosscheck as X

    f = Feature.model_validate(yaml.safe_load((ROOT / "contracts/research-ir/max-uses/spec.ir.yaml").read_text()))
    assert X._arg(f, key, text) == expected  # noqa: SLF001
