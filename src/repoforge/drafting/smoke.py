"""Backend smoke tests (STEP3_PROMPT §0.3): one tiny JSON-schema call, and optionally one long generation.

Each backend is called on its own (no fallback), so the result says whether that backend works.
Paid backends run only with ``allow_paid=True``. The CLI requires ``--allow-paid``, given only after
the user approves the first paid call.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict

from repoforge.drafting.backends import make_backend
from repoforge.drafting.base import DraftRequest, DraftingError
from repoforge.drafting.chain import Budget, Drafter
from repoforge.drafting.redact import Redactor
from repoforge.drafting.settings import PAID_BACKENDS, LoadedSettings


class SmokeAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sum: int
    word: str


def tiny_request() -> DraftRequest:
    return DraftRequest(
        role="smoke-json", system="You answer with JSON only.",
        prompt='Return a JSON object with "sum" set to 17 + 25 and "word" set to the lowercase word "ready".',
        inputs={"task": "tiny arithmetic"}, output_model=SmokeAnswer, max_output_tokens=200)


def long_request() -> DraftRequest:
    return DraftRequest(
        role="smoke-long", system="You are a careful technical writer.",
        prompt=("Write exactly 90 numbered lines. Each line is one distinct, practical tip about writing Python "
                "command-line tools, 15 to 20 words long. No introduction and no conclusion."),
        inputs={"task": "long generation, about 2000 output tokens"}, max_output_tokens=2600)


def tunnel_request() -> DraftRequest:
    """A generation that streams for well over 100 s, past Cloudflare's idle cut-off (HTTP 524)."""
    return DraftRequest(
        role="smoke-tunnel", system="You are a careful technical writer.",
        prompt=("Write exactly 700 numbered lines. Each line is one distinct, practical tip about writing Python "
                "command-line tools, 15 to 20 words long. No introduction and no conclusion."),
        inputs={"task": "streamed generation lasting longer than 100 s"}, max_output_tokens=16000)


def run_smoke(loaded: LoadedSettings, backend: str, out: Path, *, long: bool = False, tunnel: bool = False,
              allow_paid: bool = False, seed: int = 0) -> dict[str, Any]:
    if backend in PAID_BACKENDS and not allow_paid:
        raise DraftingError(f"{backend} is a paid backend; run with --allow-paid after approval")
    s = loaded.settings
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + f"-smoke-{backend}-" + uuid.uuid4().hex[:6]
    drafter = Drafter([make_backend(backend, s)], out, run_id, seed=seed, redactor=Redactor(s.secret_values()),
                      budget=Budget.from_ledger(s.repoforge_budget_total_usd, s.repoforge_budget_per_attempt_usd,
                                                out, run_id))
    results: dict[str, Any] = {"run_id": run_id, "backend": backend, "calls": []}
    reqs = [tiny_request()] + ([long_request()] if long else []) + ([tunnel_request()] if tunnel else [])
    for req in reqs:
        entry: dict[str, Any] = {"role": req.role}
        try:
            res = drafter.call("smoke", req)
            c = res.completion
            entry.update(ok=True, seconds=c.seconds, tokens_in=c.tokens_in, tokens_out=c.tokens_out,
                         cost_usd=c.cost_usd, model_reported=c.model_reported,
                         meta={k: v for k, v in c.meta.items() if k != "thinking"},
                         record=res.record_path.as_posix())
            if isinstance(res.parsed, SmokeAnswer):
                entry["validated"] = True
                entry["correct"] = res.parsed.sum == 42 and res.parsed.word == "ready"
            elif req.output_model is None:
                lines = [ln for ln in c.text.splitlines() if ln.strip()]
                entry["output_lines"] = len(lines)
        except DraftingError as exc:
            entry.update(ok=False, error=exc.message, details=exc.details)
        results["calls"].append(entry)
    results["drafter_calls"] = drafter.calls
    return results
