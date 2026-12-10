"""V20-D35: gap coverage is computed by code from the factory's rules and the catalogue's operations, so the Gaps page
offers "Use this gap" exactly where "Create a task" honours the gap."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from repoforge.intent import gates as G
from repoforge.world import paths as P
from repoforge.world.update import coverage as CV
from repoforge.world.update import refit as RF

V19_GAPS = {  # the repo model's scenario id -> the world capability (docs/v19/DESIGN.md §1)
    "scn:inheriting-arguments-from-parent-parsers:1bcba855": "config_lookup",
    "scn:setting-default-values-for-processed-options:b56b1ebb": "default_rule",
    "scn:support-foreign-enum-values:d2bf4eed": "parse(value_map)",
    "scn:flag-value-file-completion-with-extensions:675750d2": "validate(suffix)",
}


@pytest.fixture(scope="module")
def recomputed(tmp_path_factory):
    w = tmp_path_factory.mktemp("world")
    for d in ("graph", "fits", "studies"):
        shutil.copytree(P.WORLD / d, w / d)
    shutil.copy(P.WORLD / "policy.toml", w / "policy.toml")
    return w, CV.recompute(w, ["click", "zod", "jsoncpp"])


def test_each_v19_rule_names_its_new_operation():
    assert CV.rule_operations("config-key") == CV.rule_operations("config-section") == ("config_lookup",)
    assert CV.rule_operations("value-map") == ("parse(value_map)",)
    assert CV.rule_operations("extensions") == ("validate(suffix)",)
    assert CV.rule_operations("default-extend") == ("default_rule",)


def test_the_v19_gaps_are_covered_by_their_operations(recomputed):
    w, counts = recomputed
    model = json.loads((P.ROOT / "docs/research/intent/model/click/repo-model.json").read_text(encoding="utf-8"))
    cap_of = {g["gap_id"]: g["capability_id"] for g in model["gaps"]}
    rows = {r["capability"]: r for r in json.loads((w / "mappings/click.json").read_text(encoding="utf-8"))["mappings"]}
    for scn, op in V19_GAPS.items():
        r = rows[cap_of[scn]]
        assert r["accepted"] and op in r["operations"], scn
        assert RF.catalogue_status({"mappings": list(rows.values())}, r["capability"]).startswith("fits the catalogue")
    assert counts["click"]["covered"] >= 4


def test_covered_means_create_honours_the_gap(recomputed):
    _, counts = recomputed
    model = json.loads((P.ROOT / "docs/research/intent/model/click/repo-model.json").read_text(encoding="utf-8"))
    honoured = {g["capability_id"] for g in G.open_gaps(model)}
    assert set(counts["click"]["covered_gaps"]) <= honoured


def test_a_repo_the_page_cannot_create_for_covers_nothing(recomputed):
    w, counts = recomputed
    for t in ("zod", "jsoncpp"):
        assert counts[t]["covered"] == 0 and counts[t]["gaps"] > 0
        m = json.loads((w / f"mappings/{t}.json").read_text(encoding="utf-8"))
        assert {r["missing"] for r in m["mappings"]} == {CV.NOT_SUPPORTED}


def test_recompute_is_deterministic(recomputed, tmp_path):
    w, _ = recomputed
    first = (w / "mappings/click.json").read_bytes()
    CV.recompute(w, ["click"])
    assert (w / "mappings/click.json").read_bytes() == first


def test_the_gaps_page_offers_use_this_gap_only_where_covered():
    js = (P.ROOT / "src/repoforge/ui/static/world.js").read_text(encoding="utf-8")
    assert 'r.covered ? h("a", { class: "btn small", "data-act": "use-gap"' in js
