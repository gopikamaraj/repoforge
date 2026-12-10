"""The operation catalogue is one source: every operation's effect tags live in ir/effects.py, keyed to the IR's
``Operation`` union, and the brief and the guardrails read them from there (the v1.9 operations once crashed the
brief with a KeyError)."""

from __future__ import annotations

import pytest

from repoforge.ir import effects as M
from repoforge.ir import models as IR
from repoforge.irloop import brief as B
from repoforge.world import guard as G


def test_every_operation_in_the_active_catalogue_has_effect_tags():
    kinds = M.catalogue_kinds()
    assert set(kinds) == set(IR.OUTPUT_KIND) == set(IR.INPUT_KINDS)
    for k in kinds:
        tags = M.op_effects(k)
        assert tags, k
        assert set(tags) <= G.catalogue_effects()


def test_a_missing_effect_entry_fails_naming_the_operation(monkeypatch):
    monkeypatch.delitem(M.OP_EFFECTS, "default_rule")
    with pytest.raises(M.CatalogueError, match="'default_rule'"):
        M.op_effects("default_rule")
    with pytest.raises(M.CatalogueError, match="'default_rule'"):
        B.catalogue()


def test_the_brief_lists_every_operation_including_v19():
    cat = {c["op"]: c for c in B.catalogue()}
    assert list(cat) == list(M.catalogue_kinds())
    assert cat["config_lookup"]["effects"] == ["reads-config"]
    assert cat["default_rule"]["effects"] == ["pure"]


def test_the_guard_reads_the_same_tags():
    for k in M.catalogue_kinds():
        if k == "read_source":
            for src, tags in M.READ_SOURCE_EFFECTS.items():
                assert G.OP_EFFECTS[f"read_source:{src}"] == tags
        else:
            assert G.OP_EFFECTS[k] == M.op_effects(k)
