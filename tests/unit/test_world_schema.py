"""World graph schema: validator, stable ids, deterministic serialisation (no model, no network)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from repoforge.world import schema as S


def _graph() -> S.WorldGraph:
    dom = S.Domain(id=S.make_id("dom", "Widget parsing"), name="Widget parsing", description="Parsing widgets.")
    app = S.Application(id=S.make_id("app", "python", "widgetlib"), name="widgetlib", domain_ids=[dom.id],
                        language="python", repo_url="https://example.invalid/widgetlib", licence="MIT", version="1.0")
    cap = S.Capability(id=S.make_id("cap", "widget-parsing", "Bounded length"), domain_id=dom.id, name="Bounded length",
                       rule=S.Rule(given="a text value", when="it has more than N characters", then="it is rejected"),
                       examples=[S.Example(input="'abcd' with N=3", outcome="error"),
                                 S.Example(input="'abc' with N=3", outcome="'abc'")])
    ev = S.DocsEvidence(id="ev:" + S.short_hash("c", "x"), cache_entry="c", excerpt="max length", offset=10)
    return S.WorldGraph(domains=[dom], applications=[app], capabilities=[cap], evidence=[ev],
                        edges=[S.Has(application=app.id, capability=cap.id, status="full", evidence_ids=[ev.id])])


def test_valid_graph_has_no_errors() -> None:
    assert S.validate(_graph()) == []


def test_ids_derive_from_names_not_order() -> None:
    assert S.make_id("cap", "widget-parsing", "Bounded  Length!") == "cap:widget-parsing:bounded-length"
    g = _graph()
    g.domains[0].id = "dom:1"
    errs = S.validate(g)
    assert any("not derived from its name" in e for e in errs)


def test_edge_endpoints_must_exist_and_has_needs_evidence() -> None:
    g = _graph()
    g.edges.append(S.Has(application="app:python:nope", capability=g.capabilities[0].id, status="full"))
    errs = S.validate(g)
    assert any("unknown application" in e for e in errs)
    assert any("no evidence" in e for e in errs)


def test_lacks_needs_checks_and_conflicts_with_has() -> None:
    g = _graph()
    g.edges.append(S.Lacks(application=g.applications[0].id, capability=g.capabilities[0].id))
    errs = S.validate(g)
    assert any("no absence checks" in e for e in errs)
    assert any("both has and lacks" in e for e in errs)


def test_capability_needs_two_examples() -> None:
    with pytest.raises(ValidationError):
        S.Capability(id="cap:x:y", domain_id="dom:x", name="y", rule=S.Rule(given="a", when="b", then="c"),
                     examples=[S.Example(input="1", outcome="2")])


def test_scenario_sentence_count() -> None:
    with pytest.raises(ValidationError):
        S.Scenario(id="scn:x", capability_id="cap:x:y", text="Only one sentence.")
    S.Scenario(id="scn:x", capability_id="cap:x:y", text="A tool author needs it. Users paste values with spaces.")


def test_dump_is_byte_identical_and_round_trips(tmp_path) -> None:
    g = _graph()
    g2 = S.WorldGraph(**{k: list(reversed(v)) for k, v in g.model_dump().items()})  # another order
    a, b = tmp_path / "a", tmp_path / "b"
    g.dump(a)
    g2.dump(b)
    for p in a.iterdir():
        assert p.read_bytes() == (b / p.name).read_bytes()
    assert S.validate(S.WorldGraph.load(a)) == []
