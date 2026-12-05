"""A ranker that answers every advisor question from a recorded decision log, with no model.

Used to rebuild a model-ranked advisor patch with the *current* code: the controller, the candidate generators and
the gates all run again; only the model's answers come from the log. A question is matched by the SHA-256 of its
full prompt (system + user text, exactly as :class:`~repoforge.advisor.rankers.AdvisorClient` hashes it), so a
question whose prompt differs from every recorded one (because the current code lists other candidates) is not
answered: :class:`LogMiss` is raised and the rebuild stops, which is the signal that the code has drifted from the
log. Invalid recorded answers are replayed as the same fallback, so the controller takes the same path.

The ranker keeps ``asks = True`` and ``guides = True``, as the model ranker had, so the question budget and the
re-weighting of the generator's order are exactly those of the recorded run.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from repoforge.advisor import questions as Q
from repoforge.advisor.rankers import Asked, ModelRanker
from repoforge.core.hashing import sha256_bytes


class LogMiss(RuntimeError):
    """A question the log has no answer for: the current code asked something the recorded run did not."""


def prompt_sha(q: Q.Question) -> str:
    return sha256_bytes(f"[system]\n{Q.SYSTEM}\n\n[user]\n{q.prompt}\n".encode())


def _questions(obj: Any) -> list[dict[str, Any]]:
    """Every ``question`` entry of every advisor log inside a JSON record (a pipeline.json, or a list of logs)."""
    out: list[dict[str, Any]] = []

    def walk(o: Any) -> None:
        if isinstance(o, dict):
            if o.get("type") == "question" and o.get("prompt_sha256"):
                out.append(o)
                return
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(obj)
    return out


class LogRanker(ModelRanker):
    name = "log-replay"
    asks = True
    guides = True

    def __init__(self, records: list[Path] | list[Any]) -> None:
        super().__init__(client=None)
        self.answers: dict[str, dict[str, Any]] = {}
        for r in records:
            obj = json.loads(Path(r).read_text(encoding="utf-8")) if isinstance(r, (str, Path)) else r
            for e in _questions(obj):
                for sha in e["prompt_sha256"]:
                    prev = self.answers.get(sha)
                    if prev is not None and prev["answer"] != e["answer"]:
                        raise ValueError(f"the log answers prompt {sha[:12]} two ways: {prev['answer']} / {e['answer']}")
                    self.answers[sha] = e
        self.used: list[str] = []

    def _ask(self, q: Q.Question, fallback: Any) -> Asked:
        sha = prompt_sha(q)
        e = self.answers.get(sha)
        if e is None:
            raise LogMiss(f"no recorded answer for a {q.kind} question (prompt {sha[:12]}, {len(q.ids)} options)")
        if e.get("kind") != q.kind:
            raise LogMiss(f"prompt {sha[:12]} was a {e.get('kind')} question, now a {q.kind} question")
        ans = e["answer"]
        if q.kind == "assign" and isinstance(ans, list):
            ans = [tuple(x) for x in ans]
        self.used.append(sha)
        a = Asked(q.kind, q.ids, ans, valid=bool(e.get("valid", True)), invalid=int(e.get("invalid") or 0),
                  reason=e.get("reason"), fallback=bool(e.get("fallback")))
        a.prompt_sha256 = [sha]
        return a
