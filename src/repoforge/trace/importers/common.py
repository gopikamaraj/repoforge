"""Shared machinery for the backfill importers.

An importer reads what a past run left on disk and writes trace events with ``source: backfill``. It never invents a
value: a step the run did not record is written as ``status: skip`` with ``reason_code: not_recorded`` and lowers the
run's completeness. Free-text failures are classified by :mod:`repoforge.trace.reasons`; the texts no rule matched
are counted so the rule table can be improved.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from repoforge.trace import reasons as R
from repoforge.trace import template_sha
from repoforge.trace.redact import secret_named
from repoforge.trace.store import Writer

FAIL_STATUSES = ("fail", "reject", "error")


def read_json(path: Path) -> Any:
    if secret_named(path.name):
        raise ValueError(f"refusing to read {path.name}")
    return json.loads(path.read_text(encoding="utf-8"))


def try_json(path: Path) -> Any:
    try:
        return read_json(path) if path.is_file() else None
    except (ValueError, OSError):
        return None


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    out = []
    if not path.is_file() or secret_named(path.name):
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


def split_prompt(text: str) -> tuple[str | None, str]:
    """The drafter writes ``[system]\\n...\\n\\n[user]\\n...``; split it back."""
    m = re.match(r"\[system\]\n(.*?)\n\n\[user\]\n(.*)\Z", text, re.S)
    if m:
        return m.group(1), m.group(2).rstrip("\n")
    return None, text


@dataclass
class Stats:
    units: int = 0
    steps: int = 0
    calls: int = 0
    artifacts: int = 0
    failures: int = 0
    unclassified: Counter = field(default_factory=Counter)
    codes: Counter = field(default_factory=Counter)


class Importer:
    """Base: one instance per imported run."""

    flow = ""

    def __init__(self, root: Path, run_id: str, trace_root: Path | str | None, *, label: str | None = None,
                 writer: Writer | None = None) -> None:
        self.root = Path(root)
        self.run_id = run_id
        self.w = writer if writer is not None else Writer(run_id, trace_root, fresh=True)
        self.stats = Stats()
        self.label = label
        self.missing: list[str] = []
        self._expected = 0
        self._recorded = 0
        self._arts: set[str] = set()

    # -- helpers ---------------------------------------------------------------------------------------

    def rel(self, p: Path) -> str:
        try:
            return p.resolve().relative_to(self.root.resolve()).as_posix()
        except ValueError:
            return p.as_posix()

    def art(self, data: bytes | str | Path | None, kind: str = "text", name: str | None = None) -> dict[str, Any] | None:
        if data is None:
            return None
        if isinstance(data, Path):
            if not data.is_file() or secret_named(data.name):
                return None
            ref = self.w.artifact(data, kind, self.rel(data), name or data.name)
        else:
            if isinstance(data, (dict, list)):
                data = json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False, default=str)
            ref = self.w.artifact(data, kind, None, name)
        self._arts.add(ref["sha256"])
        return ref

    def unit(self, uid: str, kind: str, label: str, *, parent: str | None = None, cell: str | None = None,
             **data: Any) -> str:
        self.w.emit("unit", unit_id=uid, kind=kind, label=label, grid_cell=cell, parent_id=parent, data=data)
        self.stats.units += 1
        return uid

    def step(self, unit_id: str | None, step: str, status: str, *, substep: str | None = None,
             rung: str | None = None, reason_code: str | None = None, reason_text: str | None = None,
             inputs: list[dict[str, Any] | None] | None = None, outputs: list[dict[str, Any] | None] | None = None,
             metrics: dict[str, Any] | None = None, round: int | None = None, t_start: str | None = None,
             duration_ms: int | None = None, expected: bool = True) -> None:
        if status in FAIL_STATUSES or (status == "skip" and reason_text):
            if reason_code is None:
                reason_code = R.classify(reason_text)
            if status in FAIL_STATUSES:
                self.stats.failures += 1
                self.stats.codes[reason_code] += 1
                if reason_code == "unclassified":
                    self.stats.unclassified[(reason_text or "")[:160]] += 1
        if reason_code:
            R.check(reason_code)
        if expected:
            self._expected += 1
            if not (status == "skip" and reason_code == "not_recorded"):
                self._recorded += 1
        self.w.emit("step", step_id=self.w.next_id("s"), unit_id=unit_id, step=step, substep=substep, rung=rung,
                    status=status, reason_code=reason_code, reason_text=reason_text,
                    inputs=[i for i in (inputs or []) if i], outputs=[o for o in (outputs or []) if o],
                    metrics=metrics or {}, round=round, t_start=t_start, duration_ms=duration_ms)
        self.stats.steps += 1

    def not_recorded(self, unit_id: str | None, step: str, what: str) -> None:
        self.step(unit_id, step, "skip", reason_code="not_recorded", reason_text=what)
        if what not in self.missing:
            self.missing.append(what)

    def model_call(self, *, unit_id: str | None, step: str | None, substep: str | None, role: str,
                   model: str | None, system: str | None, prompt: str | None, response: str | None,
                   params: dict[str, Any] | None = None, tokens_in: int | None = None, tokens_out: int | None = None,
                   hit_output_cap: bool | None = None, duration_ms: int | None = None, parse_ok: bool | None = None,
                   validator: str | None = None, accepted: bool | None = None, reason_text: str | None = None,
                   reason_code: str | None = None, round: int | None = None, record_path: str | None = None,
                   status: str | None = None, t_start: str | None = None, template: str | None = None) -> str:
        cid = self.w.next_id("mc")
        if reason_code is None and reason_text and accepted is not True:
            reason_code = R.classify(reason_text)
        if reason_code:
            R.check(reason_code)
        tpl = template or (template_sha(role, system, prompt) if (system or prompt) else None)
        self.w.emit("model_call", call_id=cid, unit_id=unit_id, step=step, substep=substep, role=role, model=model,
                    params=params or {}, system=self.art(system, "prompt", f"{cid}.system"),
                    prompt=self.art(prompt, "prompt", f"{cid}.prompt"),
                    response=self.art(response, "response", f"{cid}.response"), tokens_in=tokens_in,
                    tokens_out=tokens_out, hit_output_cap=hit_output_cap, duration_ms=duration_ms, parse_ok=parse_ok,
                    validator=validator, accepted=accepted, reason_code=reason_code, reason_text=reason_text,
                    round=round, prompt_template_sha=tpl, record_path=record_path, status=status, t_start=t_start)
        self.stats.calls += 1
        return cid

    def fact(self, kind: str, key: str, **data: Any) -> None:
        self.w.emit("fact", kind=kind, key=key, data=data)

    def drafter_call(self, rec_path: Path, *, unit_id: str | None, step: str | None, substep: str | None,
                     accepted: bool | None = None, reason_text: str | None = None, round: int | None = None,
                     validator: str | None = None) -> str | None:
        """A ``repoforge-draft-call/1`` record and its prompt file as one model call."""
        rec = try_json(rec_path)
        if not isinstance(rec, dict):
            return None
        pf = rec_path.with_name(rec.get("prompt_file") or rec_path.name.replace(".json", ".prompt.txt"))
        system, user = (None, None)
        if pf.is_file():
            system, user = split_prompt(pf.read_text(encoding="utf-8"))
        opts = rec.get("options") or {}
        meta = rec.get("meta") or {}
        status = rec.get("status")
        cap = None
        if meta.get("done_reason") is not None or rec.get("tokens_out") is not None:
            cap = meta.get("done_reason") == "length" or bool(
                opts.get("num_predict") and rec.get("tokens_out") and rec["tokens_out"] >= opts["num_predict"])
        if status in ("infra_error", "client_error", "context_overflow", "budget_refused") and reason_text is None:
            reason_text = f"{status}: {rec.get('error') or ''}"[:500]
        if status == "invalid_output" and reason_text is None:
            reason_text = f"output failed schema validation: {(rec.get('error') or '')[:400]}"
        if cap and reason_text is None and accepted is False:
            reason_text = "answer hit the output cap"
        params = {k: opts.get(k) for k in ("temperature", "seed", "num_ctx", "num_predict", "think", "format")
                  if k in opts}
        params.setdefault("temperature", rec.get("temperature"))
        params.setdefault("seed", rec.get("seed"))
        params["backend"] = rec.get("backend")
        if meta.get("server"):
            params["server"] = meta.get("server")
        secs = rec.get("seconds")
        return self.model_call(unit_id=unit_id, step=step, substep=substep, role=rec.get("role") or "?",
                               model=rec.get("model_reported") or rec.get("model_requested"), system=system,
                               prompt=user, response=rec.get("raw_response"), params=params,
                               tokens_in=rec.get("tokens_in"), tokens_out=rec.get("tokens_out"), hit_output_cap=cap,
                               duration_ms=int(secs * 1000) if isinstance(secs, (int, float)) else None,
                               parse_ok=None if status in ("infra_error", "client_error") else status != "invalid_output",
                               validator=validator, accepted=accepted if status == "ok" else False,
                               reason_text=reason_text, round=round, record_path=self.rel(rec_path), status=status,
                               t_start=rec.get("started_at"))

    # -- finish ----------------------------------------------------------------------------------------

    def run_fields(self) -> dict[str, Any]:
        return {}

    def finish(self, **fields: Any) -> dict[str, Any]:
        base = {"flow": self.flow, "source": "backfill", "label": self.label, "worktree": self.root.as_posix(),
                "status": "complete"}
        base.update(self.run_fields())
        base.update(fields)
        recorded = self._recorded / self._expected if self._expected else 0.0
        if not self._expected and self.stats.calls:  # calls only, not linked to any step
            base["completeness"] = 0.5
            base["missing"] = list(base.get("missing") or []) + ["step context of these calls"]
            fields = {**fields, "completeness": 0.5}
        if "completeness" not in fields:
            base["completeness"] = round(recorded * base.pop("completeness_cap", 1.0), 3)
        else:
            base.pop("completeness_cap", None)
        base["missing"] = sorted(set(self.missing + list(base.get("missing") or [])))
        base["counts"] = {"units": self.stats.units, "steps": self.stats.steps, "model_calls": self.stats.calls,
                          "artifacts": len(self._arts), "failures": self.stats.failures,
                          "unclassified": sum(self.stats.unclassified.values())}
        base["redactions"] = self.w.redactions
        self.w.emit("run", **base)
        self.stats.artifacts = len(self._arts)
        return {"run_id": self.run_id, **base, "codes": dict(self.stats.codes),
                "unclassified_top": self.stats.unclassified.most_common(10)}
