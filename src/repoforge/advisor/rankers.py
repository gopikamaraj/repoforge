"""Rankers: who orders the controller's choices. Same interface, same controller, same budgets.

* ``ModelRanker``: asks the typed questions (``questions.py``) through the local model with structured output. An
  invalid answer (no JSON, wrong schema, an id not in the list) is retried once; if it is still invalid the question
  falls back to the heuristic order. Counts questions, invalid answers, output-cap hits and tokens.
* ``HeuristicRanker`` (no model): the generator's own order (call-graph distance to the API symbol, then the spec's
  terms in names and code).
* ``RandomRanker`` (no model): a seeded shuffle of every list.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field
from typing import Any

from repoforge.advisor import questions as Q


@dataclass
class Asked:
    kind: str
    ids: list[str]
    answer: Any = None
    valid: bool = True
    invalid: int = 0
    reason: str | None = None
    calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    cap_hits: int = 0
    seconds: float = 0.0
    prompt_sha256: list[str] = field(default_factory=list)
    fallback: bool = False


class HeuristicRanker:
    name = "heuristic"
    asks = False  # sends questions to a model (counted against the question budget)
    guides = False  # its answers re-weight the generator's order

    def locate(self, op_text: str, sites: list[dict]) -> Asked:
        return Asked("locate", [s["id"] for s in sites], [s["id"] for s in sites])

    def template(self, op_text: str, site_text: str, templates: list[dict]) -> Asked:
        return Asked("template", [t["id"] for t in templates], [t["id"] for t in templates])

    def fill(self, op_text: str, site_text: str, slot: str, options: list[dict]) -> Asked:
        return Asked("fill", [o["id"] for o in options], [options[0]["id"]])

    def diagnose(self, op_text: str, failure: str, decisions: list[dict]) -> Asked:
        # without a model: blame the most recent decision (the fill, then the template, then the site)
        return Asked("diagnose", [d["id"] for d in decisions], [decisions[-1]["id"]])

    def assign(self, op_text: str, ops: list[dict], sites: list[dict]) -> Asked:
        return Asked("assign", [s["id"] for s in sites], [(o["id"], sites[0]["id"]) for o in ops])


class RandomRanker(HeuristicRanker):
    name = "random"
    guides = True  # answers the same questions, at random

    def __init__(self, seed: int) -> None:
        self.rng = random.Random(seed)

    def _sh(self, ids: list[str]) -> list[str]:
        out = list(ids)
        self.rng.shuffle(out)
        return out

    def locate(self, op_text: str, sites: list[dict]) -> Asked:
        return Asked("locate", [s["id"] for s in sites], self._sh([s["id"] for s in sites]))

    def template(self, op_text: str, site_text: str, templates: list[dict]) -> Asked:
        return Asked("template", [t["id"] for t in templates], self._sh([t["id"] for t in templates]))

    def fill(self, op_text: str, site_text: str, slot: str, options: list[dict]) -> Asked:
        ids = [o["id"] for o in options]
        return Asked("fill", ids, self.rng.sample(ids, min(3, len(ids))))  # P4-D20: a ranking of up to 3, as asked

    def diagnose(self, op_text: str, failure: str, decisions: list[dict]) -> Asked:
        return Asked("diagnose", [d["id"] for d in decisions], [self.rng.choice([d["id"] for d in decisions])])


class ModelRanker(HeuristicRanker):
    name = "model"
    asks = True
    guides = True

    def __init__(self, client: Any, *, forbidden: list[str] | None = None) -> None:
        self.client = client
        self.forbidden = [f for f in (forbidden or []) if len(f.strip()) >= 12]

    def _ask(self, q: Q.Question, fallback: Any) -> Asked:
        a = Asked(q.kind, q.ids)
        for line in self.forbidden:  # the model never sees what the upstream commit added
            if line.strip() in q.prompt:
                a.valid, a.reason, a.answer, a.fallback = False, "prompt refused by the leak check", fallback, True
                return a
        for attempt in (1, 2):
            r = self.client.ask(q)
            a.calls += r["calls"]
            a.tokens_in += r["tokens_in"]
            a.tokens_out += r["tokens_out"]
            a.cap_hits += r["cap_hits"]
            a.seconds += r["seconds"]
            a.prompt_sha256.append(r["prompt_sha256"])
            ans, why = Q.check(q, r["text"])
            if ans is not None:
                a.answer = ans
                return a
            a.invalid += 1
            a.reason = why if r["text"] is not None else (r.get("error") or why)
        a.valid, a.answer, a.fallback = False, fallback, True
        return a

    def locate(self, op_text: str, sites: list[dict]) -> Asked:
        a = self._ask(Q.locate(op_text, sites), [s["id"] for s in sites])
        rest = [s["id"] for s in sites if s["id"] not in a.answer]
        a.answer = list(a.answer) + rest
        return a

    def template(self, op_text: str, site_text: str, templates: list[dict]) -> Asked:
        a = self._ask(Q.template(op_text, site_text, templates), [t["id"] for t in templates])
        a.answer = list(a.answer) + [t["id"] for t in templates if t["id"] not in a.answer]
        return a

    def fill(self, op_text: str, site_text: str, slot: str, options: list[dict]) -> Asked:
        return self._ask(Q.fill(op_text, site_text, slot, options), [options[0]["id"]])

    def diagnose(self, op_text: str, failure: str, decisions: list[dict]) -> Asked:
        return self._ask(Q.diagnose(op_text, failure, decisions), [decisions[-1]["id"]])

    def assign(self, op_text: str, ops: list[dict], sites: list[dict]) -> Asked:
        return self._ask(Q.assign(op_text, ops, sites), [(o["id"], sites[0]["id"]) for o in ops])


class AdvisorClient:
    """The local model behind the hackathon's drafting client, for typed questions: structured output (the
    question's JSON schema as Ollama's ``format``), thinking off, a small output budget, temperature 0 and a fixed
    seed, one try per backend (the ranker retries an invalid answer itself), one request at a time, a call budget."""

    def __init__(self, env_file: Any, drafts_root: Any, log: Any, *, budget: int, lock: Any,
                 model: str | None = None) -> None:
        from repoforge.synth.model import LocalModel

        lm = LocalModel.from_env_file(env_file, drafts_root, log, budget=budget, lock=lock)
        lm.drafter.tries = (1,)
        self.lm = lm
        self.model = model  # a per-request model override (e.g. a smaller installed model)

    def ask(self, q: Q.Question) -> dict[str, Any]:
        from dataclasses import dataclass as _dc

        from repoforge.core.hashing import sha256_bytes
        from repoforge.drafting.base import DraftingError, DraftRequest, EndpointError
        from repoforge.synth.model import ModelBudgetExceeded, _Lock

        @_dc(frozen=True)
        class SchemaRequest(DraftRequest):
            schema: Any = None

            def json_schema(self) -> Any:
                return self.schema

        lm = self.lm
        sha = sha256_bytes(f"[system]\n{Q.SYSTEM}\n\n[user]\n{q.prompt}\n".encode())
        if lm.used() + 1 > lm.budget:
            raise ModelBudgetExceeded(f"{lm.used()} of {lm.budget} model calls used")
        req = SchemaRequest(role=f"advisor-{q.kind}", system=Q.SYSTEM, prompt=q.prompt,
                            inputs={"question": q.kind, "options": len(q.ids)}, max_output_tokens=q.max_tokens,
                            temperature=0.0, think=False, model=self.model, schema=q.schema)
        before = len(lm.drafter.calls)
        text, err = None, None
        t0 = time.monotonic()
        with _Lock(lm.lock):
            try:
                text = lm.drafter.call(f"advisor", req).completion.text
            except EndpointError:
                raise  # an outage is not an invalid answer
            except DraftingError as exc:
                err = f"{exc.code}: {exc.message}"[:300]
        new = lm.drafter.calls[before:]
        out = {"text": text, "error": err, "calls": len(new), "prompt_sha256": sha,
               "tokens_in": sum(c.get("tokens_in") or 0 for c in new),
               "tokens_out": sum(c.get("tokens_out") or 0 for c in new),
               "cap_hits": sum(1 for c in new if (c.get("tokens_out") or 0) >= q.max_tokens),
               "seconds": round(time.monotonic() - t0, 2)}
        import json as _json
        from datetime import UTC, datetime

        lm.log.parent.mkdir(parents=True, exist_ok=True)
        with lm.log.open("a", encoding="utf-8", newline="\n") as fh:
            for c in new:
                fh.write(_json.dumps({"at": datetime.now(UTC).isoformat(timespec="seconds"), "question": q.kind,
                                      "prompt_sha256": sha, "model": self.model or lm.model,
                                      "tokens_in": c.get("tokens_in"), "tokens_out": c.get("tokens_out"),
                                      "result": c.get("status"), "cap_hit": (c.get("tokens_out") or 0) >= q.max_tokens},
                                     sort_keys=True) + "\n")
        return out
