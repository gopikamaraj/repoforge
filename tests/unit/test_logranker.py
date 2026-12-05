"""The log-replay ranker answers recorded questions exactly and refuses any question the log does not hold."""

from __future__ import annotations

import pytest

from repoforge.advisor import questions as Q
from repoforge.advisor.logranker import LogMiss, LogRanker, prompt_sha


def _sites() -> list[dict[str, str]]:
    return [{"id": "s-1", "where": "core.py Option.__init__", "snippet": "def __init__(self):"},
            {"id": "s-2", "where": "core.py Parameter.process_value", "snippet": "def process_value(self, ctx, v):"}]


def _record(q: Q.Question, answer, **kw):  # noqa: ANN001, ANN003
    return {"reference": {"advisor": {"log": [{"seq": 1, "type": "question", "kind": q.kind, "answer": answer,
                                                "valid": True, "invalid": 0, "fallback": False,
                                                "prompt_sha256": [prompt_sha(q)], **kw}]}}}


def test_a_recorded_question_gets_its_recorded_answer() -> None:
    q = Q.locate("check the value", _sites())
    r = LogRanker([_record(q, ["s-2", "s-1"])])
    a = r.locate("check the value", _sites())
    assert a.answer == ["s-2", "s-1"]
    assert a.calls == 0 and a.prompt_sha256 == [prompt_sha(q)]


def test_a_question_with_other_candidates_is_refused() -> None:
    q = Q.locate("check the value", _sites())
    r = LogRanker([_record(q, ["s-2", "s-1"])])
    other = _sites() + [{"id": "s-3", "where": "core.py Argument.__init__", "snippet": "def __init__(self):"}]
    with pytest.raises(LogMiss):
        r.locate("check the value", other)


def test_assign_answers_come_back_as_pairs() -> None:
    sites = [{"id": "s-1", "where": "core.py a (line 1)"}, {"id": "s-2", "where": "core.py b (line 2)"}]
    ops = [{"id": "op1", "text": "check"}]
    q = Q.assign("x", ops, sites)
    r = LogRanker([_record(q, [["op1", "s-2"]])])
    assert r.assign("x", ops, sites).answer == [("op1", "s-2")]


def test_two_different_answers_to_one_prompt_are_an_error() -> None:
    q = Q.locate("check the value", _sites())
    rec = _record(q, ["s-2", "s-1"])
    rec2 = _record(q, ["s-1", "s-2"])
    with pytest.raises(ValueError):
        LogRanker([rec, rec2])
