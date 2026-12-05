"""Phase 4 advisor: candidate ids, answer checks, the controller and decision-log replay. No model, no Docker."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pytest

from repoforge.advisor import questions as Q
from repoforge.advisor.candidates import Index, list_sites, pid, positions, sid
from repoforge.advisor.controller import Budget, replay, search
from repoforge.advisor.rankers import HeuristicRanker, RandomRanker
from repoforge.advisor.templates import enumerate_candidates, materialize
from repoforge.advisor.truth import sites_of_diff
from repoforge.ir import load_feature

ROOT = Path(__file__).resolve().parents[2]
SRC = '''class Base:
    def __init__(self, name):
        self.name = name


class Opt(Base):
    def __init__(self, name, show=False, extra=None):
        super().__init__(name)
        self.show = show
        self.extra = extra

    def render(self, ctx):
        parts = [self.name]
        label = self.extra
        if self.show:
            parts.append("shown")
        parts.append(label)
        return " ".join(str(p) for p in parts)

    def helper(self):
        return self.render(None)
'''
FILES = {"pkg/opt.py": SRC}


@pytest.fixture()
def feature():
    return load_feature(ROOT / "specs" / "click" / "golden" / "conflicts-with.ir.yaml")


def test_candidate_ids_are_stable(feature) -> None:
    a, b = Index(FILES), Index(dict(FILES))
    sa = list_sites(a, ["Opt.render"], {"show", "label"}, limit=10)
    sb = list_sites(b, ["Opt.render"], {"show", "label"}, limit=10)
    assert [s.id for s in sa] == [s.id for s in sb]
    assert sa[0].id == sid("pkg/opt.py", "Opt.render") and sa[0].id.startswith("s-") and len(sa[0].id) == 10
    assert [p.id for p in positions(a, sa[0])] == [p.id for p in positions(b, sb[0])]
    assert all(p.id == pid("pkg/opt.py", "Opt.render", p.kind, p.line) for p in positions(a, sa[0]))
    ca = enumerate_candidates(a, sa, feature, {"show", "label"}, [])
    cb = enumerate_candidates(b, sb, feature, {"show", "label"}, [])
    assert [c.id for c in ca] == [c.id for c in cb] and len({c.id for c in ca}) == len(ca)


def test_call_graph_reaches_callees_and_overrides() -> None:
    idx = Index(FILES)
    keys = {s.qualname for s in list_sites(idx, ["Opt.helper"], set(), limit=20)}
    assert "Opt.render" in keys  # self.render() from helper
    assert "Base.__init__" in {s.qualname for s in list_sites(idx, ["Opt.__init__"], set(), limit=20)}  # super()


def test_answer_checks_reject_unknown_ids_and_bad_json() -> None:
    q = Q.locate("op", [{"id": "s-1", "where": "a", "snippet": "x"}, {"id": "s-2", "where": "b", "snippet": "y"}])
    assert Q.check(q, json.dumps({"ranking": [{"id": "s-2", "reason": "r"}]})) == (["s-2"], None)
    assert Q.check(q, json.dumps({"ranking": [{"id": "s-9", "reason": "r"}]}))[0] is None
    assert Q.check(q, "not json")[0] is None and Q.check(q, None)[0] is None
    assert Q.check(q, "```json\n" + json.dumps({"ranking": [{"id": "s-1", "reason": ""}]}) + "\n```")[0] == ["s-1"]
    f = Q.fill("op", "site", "pred", [{"id": "c-1", "text": "a"}])
    assert Q.check(f, json.dumps({"ranking": [{"id": "c-1", "reason": ""}]}))[0] == ["c-1"]
    assert Q.check(f, json.dumps({"ranking": [{"id": "c-2", "reason": ""}]}))[0] is None
    d = Q.diagnose("op", "failed", [{"id": "d1", "text": "site"}])
    assert d.schema["properties"]["decision"]["enum"] == ["d1"]
    a = Q.assign("op", [{"id": "o1", "text": "x"}], [{"id": "s-1", "where": "w"}])
    assert Q.check(a, json.dumps({"assignments": [{"op": "o1", "site": "s-1"}]}))[0] == [("o1", "s-1")]
    assert Q.check(a, json.dumps({"assignments": [{"op": "o9", "site": "s-1"}]}))[0] is None


@dataclass
class V:
    ok: bool
    first_failure: str | None = None
    seconds: float = 0.0
    tail: str = ""


class FakeOracle:
    """Accepts exactly the edit that guards ``parts.append(label)`` with ``label``."""

    def __init__(self) -> None:
        self.calls = 0

    def check(self, files: dict[str, str]) -> V:
        self.calls += 1
        src = next(iter(files.values()))
        return V("if label:\n            parts.append(label)" in src, "test_x_c001")


def _setup(feature):
    idx = Index(FILES)
    sites = list_sites(idx, ["Opt.render"], {"label", "extra"}, limit=5)
    cands = enumerate_candidates(idx, sites, feature, {"label", "extra"}, [])
    return idx, sites, cands


def test_controller_finds_the_accepted_edit_within_budget_and_logs_it(feature) -> None:
    idx, sites, cands = _setup(feature)
    orc = FakeOracle()
    res = search(idx, sites, cands, orc, HeuristicRanker(), "op", budget=Budget(compiles=60, questions=12),
                 public_failure=lambda v: "a hidden check failed")
    assert res.accepted is not None and res.accepted.template == "guard-wrap" and res.accepted.fills == {"pred": "label"}
    assert res.compiles == orc.calls <= 60 and res.questions == 0  # no model: no questions
    kinds = [e["type"] for e in res.log.entries]
    assert kinds[-1] == "verdict" and res.log.entries[-1]["accepted"] == res.accepted.id
    assert "check" in kinds and "question" not in kinds  # the heuristic is the generator's order: nothing to ask
    rnd = search(idx, sites, cands, FakeOracle(), RandomRanker(3), "op", budget=Budget(compiles=200, questions=12),
                 public_failure=lambda v: "")
    rk = [e["kind"] for e in rnd.log.entries if e["type"] == "question"]
    assert rk[0] == "locate" and rnd.questions == 0  # random answers the same questions; no model, none counted


def test_controller_respects_the_compile_budget(feature) -> None:
    idx, sites, cands = _setup(feature)

    class Never(FakeOracle):
        def check(self, files):  # noqa: ANN001, ANN202
            self.calls += 1
            return V(False, "test_x_c001")

    orc = Never()
    res = search(idx, sites, cands, orc, RandomRanker(1), "op", budget=Budget(compiles=7, questions=12),
                 public_failure=lambda v: "")
    assert res.accepted is None and res.compiles == 7 == orc.calls and res.stopped == "budget: compiles"


def test_model_ranker_counts_invalid_answers_and_falls_back(feature) -> None:
    from repoforge.advisor.rankers import ModelRanker

    class Client:
        def __init__(self) -> None:
            self.n = 0

        def ask(self, q):  # noqa: ANN001, ANN202
            self.n += 1
            return {"text": "{\"ranking\": [{\"id\": \"nope\", \"reason\": \"\"}]}" if q.kind == "locate" else None,
                    "error": None, "calls": 1, "prompt_sha256": "x", "tokens_in": 10, "tokens_out": 5,
                    "cap_hits": 0, "seconds": 0.1}

    idx, sites, cands = _setup(feature)
    r = ModelRanker(Client())
    res = search(idx, sites, cands, FakeOracle(), r, "op", budget=Budget(compiles=60, questions=3),
                 public_failure=lambda v: "")
    q = [e for e in res.log.entries if e["type"] == "question"]
    assert q[0]["kind"] == "locate" and q[0]["valid"] is False and q[0]["invalid"] == 2 and q[0]["fallback"]
    assert res.questions <= 3 and res.invalid >= 2


def test_model_ranker_refuses_a_prompt_with_a_forbidden_line(feature) -> None:
    from repoforge.advisor.rankers import ModelRanker

    class Client:
        def ask(self, q):  # noqa: ANN001, ANN202
            raise AssertionError("must not be called")

    r = ModelRanker(Client(), forbidden=["the secret upstream line"])
    a = r.locate("op mentions the secret upstream line", [{"id": "s-1", "where": "w", "snippet": "x"}])
    assert a.valid is False and a.fallback and a.answer == ["s-1"]


def test_decision_log_replays_to_the_same_patch_with_no_model(feature) -> None:
    idx, sites, cands = _setup(feature)
    res = search(idx, sites, cands, FakeOracle(), HeuristicRanker(), "op", budget=Budget(compiles=60),
                 public_failure=lambda v: "")
    log = json.loads(res.log.dump())
    idx2, sites2, cands2 = _setup(feature)  # regenerated by code alone
    again = replay(log, idx2, cands2)
    assert again is not None and again.id == res.accepted.id and again.new_source == res.accepted.new_source
    bad = [dict(e) for e in log]
    for e in bad:
        if e["type"] == "verdict":
            e["accepted"] = "c-0000000000"
    with pytest.raises(ValueError):
        replay(bad, idx2, cands2)


def test_truth_sites_of_a_diff() -> None:
    diff = """--- a/pkg/opt.py
+++ b/pkg/opt.py
@@ -14,3 +14,4 @@ class Opt(Base):
         if self.show:
             parts.append("shown")
-        parts.append(label)
+        if label:
+            parts.append(label)
"""
    sites = sites_of_diff(diff, lambda p: SRC if p == "pkg/opt.py" else None, src_only=False)
    assert [(s["qualname"], s["kind"]) for s in sites] == [("Opt.render", "edit")]
    doc_only = """--- a/pkg/opt.py
+++ b/pkg/opt.py
@@ -1,2 +1,3 @@
 class Base:
+    # a comment only
     def __init__(self, name):
"""
    assert sites_of_diff(doc_only, lambda p: SRC, src_only=False) == []


def test_diverse_prefers_untried_fill_values() -> None:
    """P4-D20: a block does not spend its edits on one value at many positions or with every helper."""
    from repoforge.advisor.controller import diverse
    from repoforge.advisor.templates import Candidate

    def c(i: str, **fills: str) -> Candidate:
        return Candidate(id=i, site="s", position="p", template="transform-var", fills=fills, path="m.py")

    pool = [c("a", var="ctx", helper="h1"), c("b", var="ctx", helper="h2"), c("c", var="ctx", helper="h3"),
            c("d", var="help", helper="h1"), c("e", var="help", helper="h2")]
    assert [x.id for x in diverse(pool, 3, {})] == ["a", "e", "c"]
    assert diverse(pool, 1, {"ctx": 2})[0].id == "d"


DOC_SRC = '''class Param:
    def process(self, value):
        """Process the value:

        1. cast it;
        2. check it.
        """
        value = self.cast(value)
        return value

    def only_doc(self):
        """Nothing else here."""
'''


def test_no_position_sits_above_or_inside_a_docstring() -> None:
    import ast as _ast

    from repoforge.advisor import create

    idx = Index({"pkg/param.py": DOC_SRC})
    for qual, doc_end in (("Param.process", 7), ("Param.only_doc", 12)):
        site = list_sites(idx, [qual], set(), limit=5)[0]
        ps = positions(idx, site)
        assert ps and all(p.line > doc_end for p in ps), [(p.kind, p.line) for p in ps]
        assert next(p for p in ps if p.kind == "body-start").line == doc_end + 1
    # an inserted statement at any position keeps the docstring the function's first statement
    site = list_sites(idx, ["Param.process"], set(), limit=5)[0]
    for p in positions(idx, site):
        lines = DOC_SRC.splitlines()
        lines.insert(p.line - 1, " " * p.indent + "pass")
        fn = _ast.parse("\n".join(lines)).body[0].body[0]
        assert _ast.get_docstring(fn) is not None, p.kind
    assert create  # the code rung's kinds use these positions
