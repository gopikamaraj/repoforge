"""Intent synthesis. Tests that need a repository checkout (git-ignored) are skipped without one."""

from __future__ import annotations

import pytest

from repoforge.intent import model as M
from repoforge.irloop import common as K

HAS_PIN = (K.ROOT / K.repo_conf("click")["checkout"] / "src").is_dir()


def test_catalogue_slot_domains_are_finite_sets():
    domains = M.slot_domains()
    assert domains["read_source"]["source"] == ["cli", "env", "config", "default"]
    assert {"range", "one_of", "regex", "length"} <= set(domains["validate"]["predicate"])
    assert all(v for per_op in domains.values() for v in per_op.values())


def test_zod_model_builds_from_existing_data_with_no_bindings():
    conf = K.repo_conf("zod")
    rows = M.surfaces(conf)
    assert rows and not any(r["binding"] for r in rows)
    assert M.hooks(conf["adapter"]) is None
    assert M.BR.capability_map(conf)


@pytest.mark.skipif(not HAS_PIN, reason="no pinned checkout")
def test_model_is_deterministic_within_budget_and_states_the_source_rule():
    a = M.build("click", force=True)
    b = M.build("click", force=True)
    assert a["model_sha256"] == b["model_sha256"] and a["brief_sha256"] == b["brief_sha256"]
    assert a["brief_tokens_estimate"] <= M.TOKEN_BUDGET
    m = M.load("click")
    assert "param-sources" in [r["id"] for r in m["implied_rules"]]
    option = next(s for s in m["surfaces"] if s["name"] == "Option")
    assert option["binding"] and "multiple" in option["keywords"] and "is_flag" in option["attributes"]


def _bare_spec():
    return {"schema_version": "repoforge-ir/1", "id": "demo-max", "kind": "feature", "title": "t", "summary": "s",
            "provenance": "search", "repo": {"adapter": "click", "commit": "0" * 40, "tag": "x"},
            "api": [{"kind": "new_parameter", "owner": "Option", "name": "top_value", "value_type": "int",
                     "signature": "Option(..., top_value=None)"}],
            "command": {"name": "cli", "params": [{"name": "level", "type": "int", "api_args": {"top_value": 3}}]},
            "ops": [{"id": "level_cli", "op": "read_source", "param": "level", "source": "cli"},
                    {"id": "level_top", "op": "validate", "param": "level", "on_error": "msg",
                     "predicate": {"kind": "range", "max": 3}},
                    {"id": "msg", "op": "format_error", "error_class": "bad_parameter", "template": "too big"}]}


def test_builder_inserts_the_implied_reads_and_edges_without_removing_anything():
    from repoforge.intent import builder as B

    before = _bare_spec()
    assert B.findings(before, "click")
    done, changes = B.complete(before, "click")
    assert before == _bare_spec()  # the input is not modified
    assert not B.findings(done, "click")
    ids = [o["id"] for o in done["ops"]]
    assert {"level_cli", "level_top", "msg"} <= set(ids)
    resolve = next(o for o in done["ops"] if o["op"] == "resolve_precedence")
    assert resolve["order"] == ["cli", "config", "default"]
    assert next(o for o in done["ops"] if o["id"] == "level_top")["after"] == [resolve["id"]]
    assert {"param-sources", "standard-precedence", "data-edge", "decls"} <= {c["rule"] for c in changes}
    assert B.complete(done, "click") == (done, [])  # nothing left to insert


def test_findings_are_machine_readable():
    from repoforge.intent import builder as B

    rows = B.findings(_bare_spec(), "click")
    assert all(set(r) == {"rule", "node", "expected", "found"} for r in rows)


def test_menu_assembles_a_checked_choice_into_a_valid_spec():
    from repoforge.intent import builder as B
    from repoforge.intent import menu as MN
    from repoforge.specgen import enumerate as E

    m = MN.menu(lambda n: True, lambda n: True)
    choice = {"target": "opt-int", "param_name": "level",
              "rules": [{"rule": "range-max", "name": m["names"]["range-max"][0], "limit": "5"},
                        {"rule": "clamp-max", "name": m["names"]["clamp-max"][0], "limit": "10"}]}
    assert MN.choice_problems(choice, m) == []
    spec, filled = MN.assemble(choice, dict(E.PIN))
    spec, _ = B.complete(spec, E.PIN["adapter"])
    assert B.findings(spec, E.PIN["adapter"]) == []
    assert filled  # the slots the choice left out got their first option
    wrong = {"target": "type-opt", "param_name": "limit", "type_name": m["type_names"][0],
             "rules": [{"rule": "units"}, {"rule": "key-value"}]}
    assert any("only one of" in f["expected"] for f in MN.choice_problems(wrong, m))
    assert MN.choice_problems({"target": "nope"}, m)[0]["rule"] == "menu"


def test_a_rejected_answer_is_repaired_and_an_inexpressible_one_adapted_once(monkeypatch):
    from repoforge.intent import propose as P

    run = object.__new__(P.Run)
    run.menu = {"targets": {"opt-text": {}, "opt-int": {}}, "names": {}}
    run.used_names = set()
    asked: list[str] = []
    monkeypatch.setattr(P.Run, "compile_prompt", lambda *a: "p")
    monkeypatch.setattr(P.Run, "compile_schema", lambda *a: {})
    monkeypatch.setattr(P.Run, "ask", lambda self, role, *a: asked.append(role.split("-")[0]) or {})
    answers = iter(["menu", "menu", "menu", "menu", "menu"])
    monkeypatch.setattr(P.Run, "attempt", lambda *a: ([{"rule": next(answers)}], None, [], None))
    assert run.compile("x", {"target": "opt-text"}, {})["status"] == "failed"
    assert asked == ["compile", "compile", "compile", "compile", "adapt"]  # 3 repairs, then one adaptation
    asked.clear()
    answers = iter(["not-expressible", "not-expressible"])
    assert len(run.compile("x", {"target": "opt-text"}, {})["trials"]) == 2 and asked == ["compile", "adapt"]


def test_portfolio_prefers_new_cells_and_caps_a_surface():
    from repoforge.intent import portfolio as PF

    model = {"coverage": {"counted_cells": {"pattern x 1": ["t"]}}, "gaps": [{"gap_id": "g", "peers": ["a", "b"]}],
             "capabilities": []}

    def rec(pid, family, n, target, dist):
        return {"pid": pid, "cell": {"family": family, "interacting": n}, "idea": {"anchor": "g", "target": target},
                "steps": {"certified": {"ok": True}, "distinct": {"ir_distance_to_counted": dist}}}

    records = [rec("a", "pattern", "1", "t1", 0.99), rec("b", "source", "1", "t1", 0.5),
               rec("c", "source", "2", "t1", 0.9), rec("d", "pattern", "1", "t2", 0.2)]
    got = PF.select(model, records, 3, per_surface=2)
    assert [c["pid"] for c in got["chosen"]] == ["c", "b", "d"]  # t1 is full after c and b, so a is not taken
    assert got["new_cells"] == ["source x 1", "source x 2"]
    assert PF.select(model, records, 3) == PF.select(model, list(reversed(records)), 3)
