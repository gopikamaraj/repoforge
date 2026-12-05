"""The drafter chain: per-role backends, per-call fallback, budget enforcement, call records, and replay.

Each role has its own chain (``REPOFORGE_DRAFTER_<ROLE>``, else ``REPOFORGE_DRAFTER``). Fallback
is per call. A call moves to the next backend only on an infrastructure failure (unreachable,
timeout, 5xx, Cloudflare 52x) or when its output fails parsing or schema validation, after one
retry on the same backend. A 4xx is a configuration problem and stops the chain. A draft that
parses but is wrong (its patch fails tests) is not handled here: the pipeline sends it back to the
same backend in a repair round.

Budget (paid, per-token backends only). Before each paid call, its **worst-case** cost (estimated
input + the full output budget, thinking included) is checked against the per-attempt and total
caps. After the call, the reported usage is charged, thinking tokens as output. A paid call that
fails or times out without reporting usage is charged at that same worst case, because the provider
may still bill it. Every charge is appended to a ledger (``<drafts>/paid-ledger.jsonl``) and the
total cap counts every run in that ledger, not just the current one.

Every backend call, whether it succeeded or failed, writes
``<drafts>/<run-id>/<attempt-id>/<role>-<n>.json`` and its prompt
``<role>-<n>.prompt.txt``. Records are redacted and written deterministically (sorted keys, LF).
Replay re-reads them in order and rewrites them unchanged, so a replayed run's draft directory is
byte-identical to the original (``replay.json`` at the run root says it was a replay).
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from repoforge import trace as _trace
from repoforge.core.hashing import sha256_bytes
from repoforge.drafting import http
from repoforge.drafting.base import (BudgetExceededError, Completion, ContextOverflowError, DraftRequest,
                                     DraftingError, EndpointError, OutputInvalid, parse_output)
from repoforge.drafting.backends import ReplayBackend
from repoforge.drafting.redact import Redactor
from repoforge.drafting.settings import REPO_ROOT
from repoforge.stepper import gate as _gate

RECORD_SCHEMA = "repoforge-draft-call/1"
LEDGER = "paid-ledger.jsonl"


@dataclass
class Budget:
    """Caps paid spend. Checked before each paid call with the call's worst-case cost.

    ``spent_before`` is what earlier runs already spent (from the ledger), so the total cap holds
    across runs."""

    total_usd: float
    per_attempt_usd: float
    spent_total: float = 0.0
    spent_attempt: dict[str, float] = field(default_factory=dict)
    refusals: list[dict[str, Any]] = field(default_factory=list)
    spent_before: float = 0.0
    ledger: Path | None = None
    run_id: str = ""

    @classmethod
    def from_ledger(cls, total_usd: float, per_attempt_usd: float, drafts_root: Path, run_id: str) -> Budget:
        committed = Path(drafts_root) / LEDGER
        # the repository's own drafts/ holds a committed ledger: new charges go to a git-ignored one beside it, and
        # the total cap still counts both
        local = committed.with_name("paid-ledger.local.jsonl")
        ledger = local if Path(drafts_root).resolve() == REPO_ROOT / "drafts" else committed
        before = 0.0
        for source in {committed, ledger}:
            if source.is_file():
                for line in source.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        before += float(json.loads(line).get("charged_usd") or 0.0)
        return cls(total_usd, per_attempt_usd, spent_before=before, ledger=ledger, run_id=run_id)

    def check(self, attempt_id: str, backend: str, worst_case: float) -> None:
        attempt = self.spent_attempt.get(attempt_id, 0.0)
        total = self.spent_before + self.spent_total
        problem = None
        if total + worst_case > self.total_usd:
            problem = (f"total cap ${self.total_usd:.2f}: spent ${total:.4f} (all runs in the ledger) + up to "
                       f"${worst_case:.4f}")
        elif attempt + worst_case > self.per_attempt_usd:
            problem = f"per-attempt cap ${self.per_attempt_usd:.2f}: spent ${attempt:.4f} + up to ${worst_case:.4f}"
        if problem:
            self.refusals.append({"attempt": attempt_id, "backend": backend, "reason": problem})
            raise BudgetExceededError("Paid call refused by the budget", attempt=attempt_id, backend=backend,
                                      reason=problem)

    def add(self, attempt_id: str, cost: float, *, backend: str = "", role: str = "", basis: str = "reported usage",
            record: str = "") -> None:
        self.spent_total += cost
        self.spent_attempt[attempt_id] = self.spent_attempt.get(attempt_id, 0.0) + cost
        if self.ledger is not None and cost > 0:
            self.ledger.parent.mkdir(parents=True, exist_ok=True)
            with self.ledger.open("a", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps({"at": datetime.now(UTC).isoformat(), "run_id": self.run_id,
                                     "attempt": attempt_id, "backend": backend, "role": role,
                                     "charged_usd": round(cost, 6), "basis": basis, "record": record},
                                    sort_keys=True) + "\n")


@dataclass
class CallResult:
    completion: Completion
    parsed: BaseModel | None
    record_path: Path
    fallback: bool
    fallback_reason: str | None


def _dump(obj: Any) -> str:
    return json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, default=str) + "\n"


class Drafter:
    def __init__(self, backends: list[Any], drafts_root: Path, run_id: str, *, budget: Budget, redactor: Redactor,
                 seed: int = 0, role_backends: dict[str, list[Any]] | None = None, tries_per_backend: int = 2) -> None:
        if not backends:
            raise DraftingError("empty drafter chain")
        self.backends = backends
        self.role_backends = {r: list(b) for r, b in (role_backends or {}).items() if b}
        self.replay: ReplayBackend | None = backends[0] if isinstance(backends[0], ReplayBackend) else None
        if self.replay is not None and (len(backends) > 1 or self.role_backends):
            raise DraftingError("replay cannot be combined with other backends")
        self.run_dir = Path(drafts_root) / run_id
        self.run_id = run_id
        self.budget = budget
        self.redact = redactor
        self.seed = seed
        self.tries = tuple(range(1, tries_per_backend + 1))  # the local flow retries itself, with the error
        self.counters: dict[tuple[str, str], int] = {}
        self.calls: list[dict[str, Any]] = []  # summaries for the factory report
        self.run_dir.mkdir(parents=True, exist_ok=True)
        if self.replay is not None:
            (self.run_dir / "replay.json").write_text(
                _dump({"replay_of": self.replay.source.as_posix(), "network": False}), encoding="utf-8", newline="\n")

    def backends_for(self, role: str) -> list[Any]:
        return self.role_backends.get(role, self.backends)

    def chain_names_for(self, role: str) -> list[str]:
        return [b.name for b in self.backends_for(role)]

    @property
    def chain_names(self) -> list[str]:
        """A label for reports: the default chain, or ``role:chain`` pairs when roles differ."""
        if not self.role_backends:
            return [b.name for b in self.backends]
        return [f"{r}:{'+'.join(b.name for b in bs)}" for r, bs in sorted(self.role_backends.items())]

    def _next(self, attempt_id: str, role: str) -> int:
        key = (attempt_id, role)
        self.counters[key] = self.counters.get(key, 0) + 1
        return self.counters[key]

    def _write(self, attempt_id: str, role: str, n: int, record: dict[str, Any], prompt_text: str) -> Path:
        d = self.run_dir / attempt_id
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{role}-{n}.prompt.txt").write_text(self.redact(prompt_text), encoding="utf-8", newline="\n")
        path = d / f"{role}-{n}.json"
        path.write_text(_dump(self.redact.obj(record)), encoding="utf-8", newline="\n")
        # complete capture (repoforge.stepper.capture): the call record, prompt and response on the current step
        from repoforge.stepper import capture as _capture

        _capture.model_call(self.redact.obj(record), self.redact(prompt_text))
        if _trace.enabled():  # REPOFORGE_TRACE=1: the call with its full prompt and response, linked by hash
            from repoforge.trace.live import drafter_record

            drafter_record(self.redact.obj(record), self.redact(prompt_text), path)
        meta = record.get("meta") or {}
        self.calls.append({"attempt": attempt_id, "role": role, "n": n, "backend": record["backend"],
                           "status": record["status"], "cost_usd": record.get("cost_usd", 0.0),
                           "cost_basis": record.get("cost_basis"),
                           "notional_cost_usd": meta.get("notional_cost_usd"),
                           "seconds": record.get("seconds"), "tokens_in": record.get("tokens_in"),
                           "tokens_out": record.get("tokens_out"), "fallback": record.get("fallback", False),
                           "fallback_reason": record.get("fallback_reason"), "candidate": record.get("candidate", 0),
                           "context": meta.get("context") or record.get("context"),
                           # Ollama's model (re)load time inside this call; a shared server swaps models
                           "load_s": (round(meta["load_duration_ns"] / 1e9, 2) if meta.get("load_duration_ns")
                                      else None),
                           # which Ollama server and model answered (a label, never the URL)
                           "server": meta.get("server"), "model": record.get("model_requested"),
                           "think_capped": bool(meta.get("think_capped"))})
        return path

    @staticmethod
    def prompt_text(req: DraftRequest) -> str:
        return f"[system]\n{req.system}\n\n[user]\n{req.prompt}\n"

    def call(self, attempt_id: str, req: DraftRequest) -> CallResult:
        if self.replay is not None:
            return self._replay(attempt_id, req)
        prompt_text = self.prompt_text(req)
        prompt_sha = sha256_bytes(prompt_text.encode())
        schema = req.json_schema()
        chain = self.backends_for(req.role)
        base = {"schema": RECORD_SCHEMA, "run_id": self.run_id, "attempt_id": attempt_id, "role": req.role,
                "prompt_file": None, "prompt_sha256": prompt_sha, "allowed_inputs": req.allowed_inputs,
                "inputs_sha256": {k: sha256_bytes(_dump(v).encode()) for k, v in sorted(req.inputs.items())},
                "output_schema_sha256": sha256_bytes(_dump(schema).encode()) if schema else None,
                "seed": self.seed, "chain": [b.name for b in chain], "candidate": req.candidate,
                "temperature": req.temperature}
        failures: list[str] = []
        infra_only = True  # every try failed to reach a backend: an outage, not a bad answer
        for index, backend in enumerate(chain):
            for try_no in self.tries:
                n = self._next(attempt_id, req.role)
                record = {**base, "n": n, "backend": backend.name, "paid": backend.paid, "try": try_no,
                          "timeout_s": backend.timeout_s, "started_at": datetime.now(UTC).isoformat(),
                          "fallback": index > 0, "fallback_reason": "; ".join(failures) or None,
                          "prompt_file": f"{req.role}-{n}.prompt.txt"}
                worst = backend.max_cost_usd(req) if backend.paid else 0.0
                if backend.paid:
                    record["worst_case_usd"] = round(worst, 6)
                    try:
                        self.budget.check(attempt_id, backend.name, worst)
                    except BudgetExceededError as exc:
                        record.update(status="budget_refused", error=exc.details.get("reason"))
                        self._write(attempt_id, req.role, n, record, prompt_text)
                        raise
                try:
                    # the debug session's model gate (repoforge.stepper.gate); outside a session it calls the
                    # backend directly, exactly as before
                    comp = _gate.complete(backend, req, seed=self.seed, attempt_id=attempt_id, n=n)
                except http.InfraError as exc:
                    failures.append(f"{backend.name} try {try_no}: infrastructure: {exc}")
                    record.update(status="infra_error", error=str(exc), http_status=exc.status,
                                  error_body=exc.body[:500])
                    self._charge_failed(attempt_id, req.role, backend, worst, record, n)
                    self._write(attempt_id, req.role, n, record, prompt_text)
                    continue
                except ContextOverflowError as exc:
                    # fail loudly: the prompt would be (or was) truncated. Not infrastructure, so no fallback.
                    record.update(status="context_overflow", error=exc.message, context=exc.details)
                    self._write(attempt_id, req.role, n, record, prompt_text)
                    raise
                except http.ClientError as exc:
                    record.update(status="client_error", error=str(exc), http_status=exc.status,
                                  error_body=exc.body[:500])
                    self._charge_failed(attempt_id, req.role, backend, worst, record, n)
                    self._write(attempt_id, req.role, n, record, prompt_text)
                    raise DraftingError(f"{backend.name} refused the request (configuration problem)",
                                        status=exc.status, body=self.redact(exc.body[:500])) from None
                infra_only = False
                record.update(self._completion_fields(comp))
                if backend.paid:
                    self.budget.add(attempt_id, comp.cost_usd, backend=backend.name, role=req.role,
                                    basis=comp.cost_basis, record=f"{attempt_id}/{req.role}-{n}.json")
                try:
                    parsed = parse_output(req, comp.text)
                except OutputInvalid as exc:
                    failures.append(f"{backend.name} try {try_no}: output failed schema validation: {str(exc)[:600]}")
                    record.update(status="invalid_output", error=str(exc)[:2000])
                    self._write(attempt_id, req.role, n, record, prompt_text)
                    continue
                record.update(status="ok")
                path = self._write(attempt_id, req.role, n, record, prompt_text)
                return CallResult(comp, parsed, path, fallback=index > 0, fallback_reason=record["fallback_reason"])
        redacted = [self.redact(f) for f in failures]
        if infra_only and failures:
            raise EndpointError.because("did not answer", role=req.role, attempt=attempt_id, failures=redacted)
        raise DraftingError("Every backend in the chain failed for this call", role=req.role, attempt=attempt_id,
                            failures=redacted)

    def _charge_failed(self, attempt_id: str, role: str, backend: Any, worst: float, record: dict[str, Any],
                       n: int) -> None:
        """A paid call that failed without reporting usage may still be billed: charge its worst case."""
        if not backend.paid:
            return
        basis = ("worst case (estimated input + full output budget incl. thinking): the call failed or timed out "
                 "without reporting usage, and the provider may still bill it")
        record.update(cost_usd=round(worst, 6), cost_basis=basis)
        self.budget.add(attempt_id, worst, backend=backend.name, role=role, basis=basis,
                        record=f"{attempt_id}/{role}-{n}.json")

    @staticmethod
    def _completion_fields(c: Completion) -> dict[str, Any]:
        return {"raw_response": c.text, "model_requested": c.model_requested, "model_reported": c.model_reported,
                "model_digest": c.model_digest, "tokens_in": c.tokens_in, "tokens_out": c.tokens_out,
                "cost_usd": c.cost_usd, "cost_basis": c.cost_basis, "seconds": c.seconds, "options": c.options,
                "meta": c.meta}

    def _replay(self, attempt_id: str, req: DraftRequest) -> CallResult:
        assert self.replay is not None
        prompt_sha = sha256_bytes(self.prompt_text(req).encode())
        while True:
            n = self._next(attempt_id, req.role)
            rec = self.replay.load(attempt_id, req.role, n)
            if rec["prompt_sha256"] != prompt_sha:
                raise DraftingError("Replay diverged: this prompt differs from the recorded one", role=req.role,
                                    attempt=attempt_id, n=n)
            src = self.replay.source / attempt_id
            dst = self.run_dir / attempt_id
            dst.mkdir(parents=True, exist_ok=True)
            for name in (f"{req.role}-{n}.json", f"{req.role}-{n}.prompt.txt"):
                shutil.copyfile(src / name, dst / name)
            from repoforge.stepper import capture as _capture

            _capture.model_call({**rec, "backend": f"replay:{rec.get('backend')}"}, self.prompt_text(req))
            self.calls.append({"attempt": attempt_id, "role": req.role, "n": n, "backend": rec["backend"],
                               "status": rec["status"], "cost_usd": 0.0, "seconds": 0.0, "replayed": True,
                               "tokens_in": rec.get("tokens_in"), "tokens_out": rec.get("tokens_out"),
                               "fallback": rec.get("fallback", False), "fallback_reason": rec.get("fallback_reason")})
            if rec["status"] in ("budget_refused", "client_error", "context_overflow"):
                raise DraftingError(f"recorded call ended with {rec['status']}", role=req.role, n=n)
            if rec["status"] != "ok":
                continue
            comp = Completion(text=rec["raw_response"], backend=rec["backend"],
                              model_requested=rec.get("model_requested") or "", model_reported=rec.get("model_reported"),
                              tokens_in=rec.get("tokens_in"), tokens_out=rec.get("tokens_out"), seconds=0.0,
                              model_digest=rec.get("model_digest"), cost_usd=0.0, cost_basis="replayed (no call)")
            parsed = parse_output(req, comp.text)
            return CallResult(comp, parsed, dst / f"{req.role}-{n}.json", fallback=rec.get("fallback", False),
                              fallback_reason=rec.get("fallback_reason"))
