"""The world engine's access to the local model, and its decision log.

* Local only: the drafting client's ``OllamaBackend`` (built by ``synth.model.LocalModel.from_env_file``, which reads
  the settings file itself). The second-server failover is switched off, so only the configured model answers.
* Temperature 0, seed 20261201, structured JSON output (the question's JSON schema), thinking off, one request at a
  time (a lock file), and a call budget counted over ``model-calls.jsonl``.
* Every answer is stored in a decision log keyed by the prompt's SHA-256. In ``replay`` mode the log answers and no
  model is built: the whole pipeline reruns with no model and no network. A question the log cannot answer in replay
  mode raises ``NotInLog``.
* Nothing configuration-derived is written except the model name and the redacted host.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from repoforge.core.exceptions import RepoForgeError
from repoforge.core.hashing import sha256_bytes
from repoforge.drafting.settings import default_model

SEED = 20261201
DEFAULT_BUDGET = 900


class NotInLog(Exception):
    """Replay mode: the decision log holds no answer for this prompt."""


class BudgetSpent(Exception):
    """The call budget is spent."""


@dataclass
class Answer:
    data: Any  # the parsed, checked JSON (None when every try was invalid)
    ok: bool
    tries: int
    calls: int  # live model calls this answer used (0 when it came from the log)
    reasons: list[str] = field(default_factory=list)  # why each failed try was rejected


def clean(x: Any) -> Any:
    """Strings from a JSON answer with surrogate escapes joined into real characters and a lone half replaced:
    a lone surrogate cannot be written as UTF-8."""
    if isinstance(x, str):
        return x.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
    if isinstance(x, list):
        return [clean(v) for v in x]
    if isinstance(x, dict):
        return {clean(k): clean(v) for k, v in x.items()}
    return x


def prompt_sha(system: str, prompt: str, schema: Any) -> str:
    return sha256_bytes(("[system]\n" + system + "\n\n[user]\n" + prompt + "\n\n[schema]\n" +
                         json.dumps(schema, sort_keys=True)).encode())


class WorldCallFailed(RepoForgeError):
    """A live call returned no answer (refused, context overflow, ...; outages raise EndpointError first)."""

    code = "WORLD_CALL_FAILED"


class DecisionLog:
    """``<dir>/<stage>.jsonl``: one line per answered question, ``{"sha", "stage", "purpose", "try", "text"}``."""

    def __init__(self, root: Path, also: Sequence[Path] = ()) -> None:
        """Answers are written under ``root``; ``also`` are read-only logs (the committed ones), which win."""
        self.root, self.also = root, list(also)
        self.used_live = False  # an answer was taken from ``root`` while there are committed logs beside it
        self._live_keys: set[tuple[str, int]] = set()
        self._index: dict[tuple[str, int], str] | None = None

    def _load(self) -> dict[tuple[str, int], str]:
        if self._index is None:
            self._index = {}
            for root in (self.root, *self.also):
                if not root.is_dir():
                    continue
                for f in sorted(root.glob("*.jsonl")):
                    for line in f.read_text(encoding="utf-8").splitlines():
                        if line.strip():
                            r = json.loads(line)
                            key = (r["sha"], r["try"])
                            self._index[key] = r["text"]
                            if self.also:
                                (self._live_keys.add if root == self.root else self._live_keys.discard)(key)
        return self._index

    def get(self, sha: str, try_no: int) -> str | None:
        text = self._load().get((sha, try_no))
        self.used_live = self.used_live or (text is not None and (sha, try_no) in self._live_keys)
        return text

    def put(self, stage: str, purpose: str, sha: str, try_no: int, text: str) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        with (self.root / f"{stage}.jsonl").open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps({"sha": sha, "stage": stage, "purpose": purpose, "try": try_no, "text": text},
                                sort_keys=True) + "\n")
        self._load()[(sha, try_no)] = text


class WorldModel:
    """``ask`` = one typed question: schema-constrained JSON, checked by the caller's ``check``; an invalid answer
    (bad JSON, schema miss, unknown id) is retried once with the reason appended, and both tries are counted."""

    def __init__(self, *, mode: str, log_dir: Path, calls_log: Path, env_file: Path | None = None,
                 drafts_root: Path | None = None, lock: Path | None = None, budget: int = DEFAULT_BUDGET,
                 also_logs: Sequence[Path] = (), provider: Any = None) -> None:
        """``provider``: a ``world.providers`` client (anthropic, gemini or vertex). When given, live questions go to
        it instead of the local model; the decision log is the same, so replay needs no key."""
        if mode not in ("live", "replay"):
            raise ValueError("mode must be live or replay")
        self.mode, self.decisions, self.calls_log, self.budget = mode, DecisionLog(log_dir, also_logs), calls_log, budget
        self.env_file, self.drafts_root, self.lock = env_file, drafts_root, lock
        self._lm: Any = None
        self.model_name = default_model()
        self.host = "-"
        self.provider = provider
        if provider is not None:
            self.model_name, self.host = provider.model, provider.name

    @property
    def used_live_log(self) -> bool:
        return self.decisions.used_live

    # -- the live client, built on first use -------------------------------------------------------------
    def _client(self) -> Any:
        if self._lm is None:
            from repoforge.synth.model import LocalModel

            assert self.drafts_root is not None and self.lock is not None
            lm = LocalModel.from_env_file(self.env_file, self.drafts_root, self.calls_log.with_suffix(".raw.jsonl"),
                                          budget=10**9, lock=self.lock)
            lm.drafter.tries = (1,)
            for b in lm.drafter.backends:
                if hasattr(b, "url2"):
                    b.url2 = None  # no failover: only the configured model may answer
            self._lm = lm
            self.model_name, self.host = lm.model, lm.host
        return self._lm

    def used(self) -> int:
        if not self.calls_log.is_file():
            return 0
        return sum(1 for ln in self.calls_log.read_text(encoding="utf-8").splitlines() if ln.strip())

    def _live(self, stage: str, purpose: str, system: str, prompt: str, schema: Any, max_tokens: int,
              sha: str) -> tuple[str | None, str | None]:
        if self.used() + 1 > self.budget:
            raise BudgetSpent(f"{self.used()} of {self.budget} model calls used")
        if self.provider is not None:
            return self._frontier(stage, purpose, system, prompt, schema, max_tokens, sha)
        from repoforge.drafting.base import DraftingError, DraftRequest, EndpointError
        from repoforge.synth.model import _Lock

        @dataclass(frozen=True)
        class SchemaRequest(DraftRequest):
            schema: Any = None

            def json_schema(self) -> Any:
                return self.schema

        lm = self._client()
        req = SchemaRequest(role=f"world-{stage}", system=system, prompt=prompt, inputs={"purpose": purpose},
                            max_output_tokens=max_tokens, temperature=0.0, think=False, schema=schema)
        before = len(lm.drafter.calls)
        text, err = None, None
        t0 = time.monotonic()
        with _Lock(self.lock):
            try:
                text = lm.drafter.call(stage, req).completion.text
            except EndpointError:
                raise
            except DraftingError as exc:
                err = f"{exc.code}: {exc.message}"[:300]
        new = lm.drafter.calls[before:] or [{}]
        self.calls_log.parent.mkdir(parents=True, exist_ok=True)
        with self.calls_log.open("a", encoding="utf-8", newline="\n") as fh:
            for c in new:
                fh.write(json.dumps({
                    "at": datetime.now(UTC).isoformat(timespec="seconds"), "stage": stage, "purpose": purpose,
                    "prompt_sha256": sha, "model": lm.model, "seed": SEED, "temperature": 0.0,
                    "tokens_in": c.get("tokens_in"), "tokens_out": c.get("tokens_out"),
                    "latency_s": c.get("seconds") or round(time.monotonic() - t0, 3),
                    "result": c.get("status") or ("error" if err else "ok"),
                    "cap_hit": (c.get("tokens_out") or 0) >= max_tokens, "error": err}, sort_keys=True) + "\n")
        return text, err

    def _frontier(self, stage: str, purpose: str, system: str, prompt: str, schema: Any, max_tokens: int,
                  sha: str) -> tuple[str | None, str | None]:
        from repoforge.drafting.base import EndpointError
        from repoforge.world.providers import ProviderError

        pv = self.provider
        text, err, rep = None, None, None
        t0 = time.monotonic()
        try:
            rep = pv.complete(system, prompt, schema, max_tokens)
            text = rep.text
        except ProviderError as exc:
            if exc.kind in ("unavailable", "rate-limited"):
                raise EndpointError(f"{pv.name}: {exc.kind}") from None
            err = f"{exc.kind}: {exc.detail}"[:300]
        self.calls_log.parent.mkdir(parents=True, exist_ok=True)
        with self.calls_log.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps({
                "at": datetime.now(UTC).isoformat(timespec="seconds"), "stage": stage, "purpose": purpose,
                "prompt_sha256": sha, "provider": pv.name, "model": pv.model, "credential": pv.credential,
                "model_reported": rep.model_reported if rep else None, "temperature": 0.0,
                "tokens_in": rep.tokens_in if rep else None, "tokens_out": rep.tokens_out if rep else None,
                "latency_s": rep.seconds if rep else round(time.monotonic() - t0, 3),
                "result": "error" if err else "ok", "cap_hit": bool(rep and (rep.tokens_out or 0) >= max_tokens),
                "error": err}, sort_keys=True) + "\n")
        return text, err

    def ask(self, *, stage: str, purpose: str, system: str, prompt: str, schema: Any,
            check: Callable[[Any], str | None], max_tokens: int = 1024, tries: int = 2) -> Answer:
        """``check(parsed) -> None`` (valid) or a reason. Returns the first valid answer, else ``ok=False``."""
        reasons: list[str] = []
        calls = 0
        p = prompt
        for t in range(1, tries + 1):
            sha = prompt_sha(system, p, schema)
            text = self.decisions.get(sha, t)
            if text is None:
                if self.mode == "replay":
                    raise NotInLog(f"{stage}/{purpose}: no logged answer for {sha[:12]} try {t}")
                text, err = self._live(stage, purpose, system, p, schema, max_tokens, sha)
                calls += 1
                if text is None:  # not an answer: never logged, so a later run asks again
                    raise WorldCallFailed(f"world model call failed at {stage}/{purpose}: {err}")
                self.decisions.put(stage, purpose, sha, t, text)
            try:
                data = clean(json.loads(text)) if text else None
            except json.JSONDecodeError as exc:
                data, why = None, f"invalid JSON: {exc.msg}"
            else:
                why = "empty answer" if data is None else check(data)
            if why is None:
                return Answer(data, True, t, calls, reasons)
            reasons.append(why)
            p = prompt + f"\n\nYour previous answer was rejected: {why[:300]}. Answer again, following the rules."
        return Answer(None, False, tries, calls, reasons)


def ids_check(field_name: str, allowed: set[str], *, many: bool = True) -> Callable[[Any], str | None]:
    """A check for answers of the form ``{field: [id, ...]}`` (or a single id when ``many`` is false)."""

    def check(data: Any) -> str | None:
        if not isinstance(data, dict) or field_name not in data:
            return f"missing field {field_name!r}"
        vals = data[field_name] if many else [data[field_name]]
        if not isinstance(vals, list):
            return f"{field_name!r} must be a list"
        bad = [v for v in vals if v not in allowed]
        return f"unknown ids: {bad[:5]}" if bad else None

    return check
