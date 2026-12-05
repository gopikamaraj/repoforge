"""Choosing among what code listed: typed questions (JSON-schema enums), three rankers, a decision log, replay.

Questions (each answer is ids from the list given, checked by ``advisor.questions.check``):
- ``pick_shape(cell, shapes[])``: rank up to 20 filtered compositions by how plausible each is as a real feature of
  the library. The model sees a code-rendered description of each shape and the owner class's existing keywords
  (``study.json``), never tests or cases.
- ``pick_name(slot, names[])``, ``pick_value(slot, options[])``, ``pick_template(slot, templates[])``: one id each.

An unknown id or invalid JSON is retried once and counted; a second invalid answer falls back to the heuristic's
order and is logged as such.

Rankers, all given the same lists:
- ``model``: the local model through ``advisor.rankers.AdvisorClient``;
- ``heuristic``: the fewest new concepts first (fewer rules, the parameter's own class before ``Parameter``),
  then the names closest to the library's lexicon (more name tokens the library already uses);
- ``random``: a seeded shuffle.

The decision log records every list (its ids and their digest), every question's prompt digest, every answer and
every fallback. ``replay(log)`` re-enumerates and re-filters with no model, checks that the lists are the same,
applies the recorded answers and returns the spec, which must be byte-identical.
"""

from __future__ import annotations

import hashlib
import json
import random
import re
from dataclasses import asdict, dataclass, field
from typing import Any

from repoforge.advisor import questions as Q
from repoforge.specgen import enumerate as E

SYSTEM_HINT = ("You choose among options a code generator listed for a new feature of a Python command-line library. "
               "Answer only with ids from the lists.")


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


@dataclass
class Decision:
    question: str  # shape | name | value | template | error_class
    slot: str
    ids: list[str]
    ids_sha256: str
    answer: list[str]  # ranking (shape) or [one id]
    ranker: str
    valid: bool = True
    invalid: int = 0
    fallback: bool = False
    calls: int = 0
    prompt_sha256: list[str] = field(default_factory=list)
    reason: str | None = None


def lexicon() -> set[str]:
    """Name tokens the library already uses (its classes' keyword parameters and members)."""
    study = json.loads(E.STUDY.read_text(encoding="utf-8"))
    words: set[str] = set()
    for cls in study["index"]["classes"].values():
        for n in (cls.get("init_params") or []) + (cls.get("members") or []):
            words.update(t for t in re.split(r"_+", str(n).lower()) if t)
    return words


def owner_keywords(owner: str) -> list[str]:
    study = json.loads(E.STUDY.read_text(encoding="utf-8"))
    cls = study["index"]["classes"]
    names = list((cls.get(owner) or {}).get("init_params") or [])
    if owner == "Parameter":
        return names
    return names + [n for n in (cls.get("Parameter") or {}).get("init_params") or [] if n not in names]


class Heuristic:
    name = "heuristic"
    asks = False

    def __init__(self) -> None:
        self.words = lexicon()

    def _name_score(self, name: str) -> int:
        return sum(t in self.words for t in name.lower().split("_"))

    def rank_shapes(self, cands: list[E.Candidate]) -> list[str]:
        def concepts(c: E.Candidate) -> tuple:
            s = c.shape
            return (len(s.rules), s.owner == "Parameter", s.id)

        return [c.shape.id for c in sorted(cands, key=concepts)]

    def pick(self, slot: E.Slot) -> str:
        if slot.kind == "name":
            return max(slot.options, key=lambda o: (self._name_score(o["id"]), -slot.options.index(o)))["id"]
        return slot.options[0]["id"]


class Random(Heuristic):
    name = "random"

    def __init__(self, seed: int = E.SEED) -> None:
        super().__init__()
        self.rng = random.Random(seed)

    def rank_shapes(self, cands: list[E.Candidate]) -> list[str]:
        ids = [c.shape.id for c in cands]
        self.rng.shuffle(ids)
        return ids

    def pick(self, slot: E.Slot) -> str:
        return self.rng.choice(slot.options)["id"]


class Model(Heuristic):
    name = "model"
    asks = True

    def __init__(self, client: Any) -> None:
        super().__init__()
        self.client = client

    def ask(self, q: Q.Question, fallback: list[str]) -> tuple[list[str], Decision]:
        d = Decision(q.kind, "", list(q.ids), _sha(json.dumps(q.ids)), [], self.name)
        for _attempt in (1, 2):
            r = self.client.ask(q)
            d.calls += r["calls"]
            d.prompt_sha256.append(r["prompt_sha256"])
            ans, why = Q.check(q, r["text"])
            if ans is not None:
                d.answer = list(ans)
                return list(ans), d
            d.invalid += 1
            d.reason = why if r["text"] is not None else (r.get("error") or why)
        d.valid, d.fallback, d.answer = False, True, list(fallback)
        return list(fallback), d


def shape_question(cell: Any, cands: list[E.Candidate], k: int = 20) -> Q.Question:
    items = cands[:k]
    lines = [f"{c.shape.id}: {E.describe(c.shape)}" for c in items]
    owners = sorted({c.shape.owner for c in items})
    related = "\n".join(f"- {o}: {', '.join(owner_keywords(o))}" for o in owners)
    prompt = (f"{SYSTEM_HINT}\n\nA new feature for the area '{cell.area}', rule kind '{cell.rule_kind}', "
              f"{cell.rule_count} rule(s). The library's existing keyword parameters of the classes involved:\n"
              f"{related}\n\nCandidate features (id: what it does):\n" + "\n".join(lines) +
              "\n\nRank the candidates by how plausible each is as a real feature a maintainer of this library would "
              "accept, most plausible first (up to 5).")
    schema = {"type": "object", "required": ["ranking"], "additionalProperties": False, "properties": {
        "ranking": {"type": "array", "minItems": 1, "maxItems": min(5, len(items)),
                    "items": {"type": "string", "enum": [c.shape.id for c in items]}}}}
    return Q.Question("template", prompt, schema, [c.shape.id for c in items], max_tokens=300)


def slot_question(shape: E.Shape, slot: E.Slot, chosen: dict[str, str]) -> Q.Question:
    lines = [f"{o['id']}: {o['text']}" for o in slot.options]
    what = {"name": "the keyword's name", "value": "the value", "template": "the error or help message",
            "error_class": "the error class (bad_parameter: 'Invalid value for ...'; usage: a usage error)"}[slot.kind]
    prompt = (f"{SYSTEM_HINT}\n\nFeature: {E.describe(shape, chosen)}\n\nChoose {what} for slot '{slot.id}'. "
              f"Options (id: text):\n" + "\n".join(lines) + "\n\nRank up to 2, best first.")
    schema = {"type": "object", "required": ["ranking"], "additionalProperties": False, "properties": {
        "ranking": {"type": "array", "minItems": 1, "maxItems": min(2, len(slot.options)),
                    "items": {"type": "string", "enum": [o["id"] for o in slot.options]}}}}
    return Q.Question("template", prompt, schema, [o["id"] for o in slot.options], max_tokens=200)


@dataclass
class Choice:
    shape_id: str
    choices: dict[str, str]
    decisions: list[Decision]
    spec: dict[str, Any]


def choose(cell: Any, cands: list[E.Candidate], ranker: Heuristic, *, k: int = 20) -> Choice:
    """Pick a shape, then every slot of it, recording each decision."""
    decisions: list[Decision] = []
    listed = cands[:k]
    if isinstance(ranker, Model):
        fallback = Heuristic().rank_shapes(listed)
        ranking, d = ranker.ask(shape_question(cell, listed, k), fallback)
        ranking = ranking + [i for i in fallback if i not in ranking]
    else:
        ranking = ranker.rank_shapes(listed)
        d = Decision("shape", "shape", [c.shape.id for c in listed], _sha(json.dumps([c.shape.id for c in listed])),
                     ranking, ranker.name)
    d.question, d.slot = "shape", "shape"
    decisions.append(d)
    cand = next(c for c in listed if c.shape.id == ranking[0])
    chosen: dict[str, str] = {}
    for raw in cand.slots:
        opts = E.slot_options(raw, chosen)  # FM-D2: no value-echoing template for a secret-named parameter
        if not opts:
            raise ValueError(f"slot {raw.id}: no option left after the secret-echo policy")
        slot = raw if opts is raw.options else E.Slot(raw.id, raw.kind, opts)
        ids = [o["id"] for o in slot.options]
        if isinstance(ranker, Model) and len(ids) > 1:
            ans, d = ranker.ask(slot_question(cand.shape, slot, chosen), [Heuristic().pick(slot)])
            pick = ans[0]
        else:
            pick = ranker.pick(slot)
            d = Decision(slot.kind, slot.id, ids, _sha(json.dumps(ids)), [pick], ranker.name)
        d.question, d.slot = slot.kind, slot.id
        decisions.append(d)
        chosen[slot.id] = pick
    return Choice(cand.shape.id, chosen, decisions, E.fill(cand, chosen))


def log_record(cell: Any, cands: list[E.Candidate], ch: Choice, spec_text: str) -> dict[str, Any]:
    return {"schema": "repoforge-specgen-log/1", "cell": asdict(cell), "seed": E.SEED,
            "listed": [c.shape.id for c in cands[:20]], "shape": ch.shape_id, "choices": ch.choices,
            "decisions": [asdict(d) for d in ch.decisions], "spec_sha256": _sha(spec_text)}


def replay(log: dict[str, Any], cands: list[E.Candidate]) -> dict[str, Any]:
    """Rebuild the spec dict from a decision log with no model; checks every recorded list against the lists code
    produces now (raises ``ValueError`` on any difference)."""
    listed = [c.shape.id for c in cands[:20]]
    if listed != log["listed"]:
        raise ValueError("the shape list differs from the recorded one")
    cand = next(c for c in cands if c.shape.id == log["shape"])
    for d in log["decisions"]:
        if d["question"] == "shape":
            continue
        slot = next(s for s in cand.slots if s.id == d["slot"])
        if [o["id"] for o in E.slot_options(slot, log["choices"])] != d["ids"]:
            raise ValueError(f"slot {slot.id}: the options differ from the recorded ones")
        if log["choices"][slot.id] not in d["ids"]:
            raise ValueError(f"slot {slot.id}: the recorded answer is not an option")
    return E.fill(cand, log["choices"])
