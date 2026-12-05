"""Tracing: record what every step of a run got, produced, and why it passed or failed.

Off by default. ``REPOFORGE_TRACE=1`` turns it on; then every call below writes events under
``.repoforge/traces/<run_id>/`` (``REPOFORGE_TRACE_DIR`` moves the root). When it is off, every call does nothing and
returns an inert object, so instrumented code behaves exactly as before.

    from repoforge import trace

    with trace.run(flow="phase3", prompt_doc="PHASE3_PROMPT.md"):
        uid = trace.unit("spec", "option-hint")
        with trace.step("code", unit_id=uid, substep="compile", rung="search") as s:
            s.input(spec_path, kind="ir")
            ...
            s.output(patch_text, kind="patch", name="reference.diff")
            s.fail("binding_missing", "no binding for help_option")   # or leave it: status pass
        trace.model_call(role="patch", model="...", system=..., prompt=..., response=..., ...)

Importers (``repoforge trace import``) use :class:`repoforge.trace.store.Writer` directly with ``source=backfill``.
"""

from __future__ import annotations

import atexit
import contextvars
import os
import subprocess
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterator
from contextlib import contextmanager

from repoforge.trace import reasons as _reasons
from repoforge.trace.store import Writer

ENV = "REPOFORGE_TRACE"

_writer: contextvars.ContextVar[Writer | None] = contextvars.ContextVar("repoforge_trace_writer", default=None)
_unit: contextvars.ContextVar[str | None] = contextvars.ContextVar("repoforge_trace_unit", default=None)
_step: contextvars.ContextVar["StepHandle | None"] = contextvars.ContextVar("repoforge_trace_step", default=None)
_auto: dict[str, Any] = {}
# a debug session (repoforge.stepper) traces its own worker thread into its own writer, whatever REPOFORGE_TRACE says
_forced: contextvars.ContextVar[bool] = contextvars.ContextVar("repoforge_trace_forced", default=False)


def enabled() -> bool:
    return _forced.get() or os.environ.get(ENV, "").strip().lower() in ("1", "true", "yes", "on")


@contextmanager
def bind(writer: Writer) -> Iterator[Writer]:
    """Trace everything in this context (thread) into ``writer``: used by debug sessions for their worker thread."""
    t1, t2 = _writer.set(writer), _forced.set(True)
    try:
        yield writer
    finally:
        _forced.reset(t2)
        _writer.reset(t1)


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def _git(*args: str) -> str | None:
    try:
        out = subprocess.run(["git", *args], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return (out.stdout.strip() or None) if out.returncode == 0 else None


def template_sha(role: str, system: str | None, prompt: str | None) -> str:
    """A prompt template's identity: role + system prompt + the user prompt's field tags + its answer-format text.

    Filled-in values (code, cases, anchors, rendered instructions with their own headings, errors) change from call
    to call. What changes only when the template does: the system text, the ``<field>`` tags that open a line, and the
    text of an "answer format" / "output format" section (where Phase 3's edit format 1 vs 2 lives). Retry-feedback
    fields (error, previous answer, result) are optional parts of one template and are left out. Digits are
    normalised so a changed limit inside a sentence keeps the template."""
    import re

    from repoforge.core.hashing import sha256_bytes

    tags: list[str] = []
    fmt: list[str] = []
    in_fmt = fenced = False
    for ln in (prompt or "").splitlines():
        s = ln.strip()
        if s.startswith("```"):
            fenced = not fenced
            if in_fmt:
                fmt.append(s)
            continue
        if not fenced and re.match(r"^#{1,6} ", s):
            in_fmt = bool(re.search(r"\b(answer|output) format\b", s, re.I))
            if in_fmt:
                fmt.append(s)
            continue
        if in_fmt:
            fmt.append(s)
            continue
        m = None if fenced else re.match(r"^<([a-z_]+)>$", s)
        if m and not re.search(r"error|previous|feedback|result|retry", m.group(1)) and m.group(1) not in tags:
            tags.append(m.group(1))
    norm = [re.sub(r"\d+", "N", x) for x in (system or "", *sorted(tags), *fmt)]
    return sha256_bytes(("\x1f".join([role, *norm])).encode("utf-8"))


class _Null:
    """What every call returns when tracing is off: accepts anything, records nothing."""

    run_id = None
    unit_id = None
    metrics: dict[str, Any] = {}

    def __getattr__(self, _name: str) -> Any:
        return lambda *a, **k: None

    def __enter__(self) -> "_Null":
        return self

    def __exit__(self, *exc: object) -> bool:
        return False


NULL = _Null()


class RunHandle:
    def __init__(self, writer: Writer, fields: dict[str, Any]) -> None:
        self.writer, self.fields, self.run_id = writer, fields, writer.run_id
        self._token: contextvars.Token | None = None

    def __enter__(self) -> "RunHandle":
        self._token = _writer.set(self.writer)
        return self

    def update(self, **fields: Any) -> None:
        self.fields.update(fields)

    def close(self, status: str = "complete") -> None:
        self.fields.update(ended=now(), status=status, redactions=self.writer.redactions)
        self.writer.emit("run", **self.fields)

    def __exit__(self, exc_type: Any, exc: Any, _tb: Any) -> bool:
        self.close("error" if exc_type else "complete")
        if self._token is not None:
            _writer.reset(self._token)
        return False


def run(flow: str, *, run_id: str | None = None, prompt_doc: str | None = None, models: list[str] | None = None,
        settings: dict[str, Any] | None = None, root: Path | str | None = None, **extra: Any) -> RunHandle | _Null:
    """Start a traced run; use as a context manager (the run event is written at start and updated at the end)."""
    if not enabled():
        return NULL
    rid = run_id or f"{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}-{flow}-{uuid.uuid4().hex[:6]}"
    w = Writer(rid, root)
    fields = {"flow": flow, "prompt_doc": prompt_doc, "branch": _git("rev-parse", "--abbrev-ref", "HEAD"),
              "commit": _git("rev-parse", "HEAD"), "worktree": Path.cwd().as_posix(), "started": now(),
              "ended": None, "models": models or [], "settings": settings or {}, "source": "live",
              "completeness": 1.0, "status": "running", **extra}
    w.emit("run", **fields)
    return RunHandle(w, fields)


def _current() -> Writer | None:
    if not enabled():
        return None
    w = _writer.get()
    if w is None:  # a traced call outside any run: one ad-hoc run per process
        if "handle" not in _auto:
            h = run(os.environ.get("REPOFORGE_TRACE_FLOW", "live"))
            assert isinstance(h, RunHandle)
            _auto["handle"] = h
            atexit.register(h.close)
        w = _auto["handle"].writer
    return w


def current_run_id() -> str | None:
    w = _current()
    return w.run_id if w else None


def unit(kind: str, label: str, *, unit_id: str | None = None, parent_id: str | None = None,
         grid_cell: str | None = None, set_current: bool = True, **data: Any) -> str | None:
    """Record a unit (what flows through the pipeline) and return its id."""
    w = _current()
    if w is None:
        return None
    uid = unit_id or f"{w.run_id}:{kind}:{label}"
    w.emit("unit", unit_id=uid, kind=kind, label=label, grid_cell=grid_cell, parent_id=parent_id, data=data)
    if set_current:
        _unit.set(uid)
    return uid


def artifact(data: bytes | str | Path, kind: str = "text", *, original_path: str | None = None,
             name: str | None = None) -> dict[str, Any] | None:
    """Store bytes, text or a file by content hash; returns ``{sha256, kind, name}``."""
    w = _current()
    return w.artifact(data, kind, original_path, name) if w else None


class StepHandle:
    def __init__(self, writer: Writer, fields: dict[str, Any]) -> None:
        self.writer = writer
        self.fields = fields
        self.inputs: list[dict[str, Any]] = []
        self.outputs: list[dict[str, Any]] = []
        self.metrics: dict[str, Any] = {}
        self.status: str | None = None
        self.reason_code: str | None = None
        self.reason_text: str | None = None
        self._t0 = 0.0
        self._token: contextvars.Token | None = None

    def input(self, data: bytes | str | Path, kind: str = "text", name: str | None = None) -> None:
        self.inputs.append(self.writer.artifact(data, kind, name=name))

    def output(self, data: bytes | str | Path, kind: str = "text", name: str | None = None) -> None:
        self.outputs.append(self.writer.artifact(data, kind, name=name))

    def set(self, status: str, reason_code: str | None = None, reason_text: str | None = None) -> None:
        self.status = status
        if reason_code is None and reason_text and status != "pass":
            reason_code = _reasons.classify(reason_text)
        self.reason_code = _reasons.check(reason_code) if reason_code else None
        self.reason_text = reason_text

    def fail(self, reason_code: str | None = None, reason_text: str | None = None) -> None:
        self.set("fail", reason_code, reason_text)

    def reject(self, reason_code: str | None = None, reason_text: str | None = None) -> None:
        self.set("reject", reason_code, reason_text)

    def skip(self, reason_code: str | None = None, reason_text: str | None = None) -> None:
        self.set("skip", reason_code, reason_text)

    def __enter__(self) -> "StepHandle":
        self._t0 = time.monotonic()
        self.fields["t_start"] = now()
        self._token = _step.set(self)
        return self

    def __exit__(self, exc_type: Any, exc: Any, _tb: Any) -> bool:
        if exc_type is not None and self.status is None:
            text = f"{exc_type.__name__}: {exc}"
            self.set("error", _reasons.classify(text), text[:4000])
        self.writer.emit("step", step_id=self.writer.next_id("s"), **self.fields, status=self.status or "pass",
                         reason_code=self.reason_code, reason_text=self.reason_text, inputs=self.inputs,
                         outputs=self.outputs, metrics=self.metrics,
                         duration_ms=int((time.monotonic() - self._t0) * 1000))
        if self._token is not None:
            _step.reset(self._token)
        return False


def step(step: str, *, unit_id: str | None = None, substep: str | None = None, rung: str | None = None,
         round: int | None = None) -> StepHandle | _Null:
    """A step boundary (context manager). An exception inside marks it ``error`` and is re-raised."""
    from repoforge.trace.steps import STEPS

    w = _current()
    if w is None:
        return NULL
    if step not in STEPS:
        raise ValueError(f"unknown step {step!r}; use one of {STEPS}")
    return StepHandle(w, {"step": step, "substep": substep, "rung": rung, "round": round,
                          "unit_id": unit_id or _unit.get()})


def current_step() -> StepHandle | None:
    return _step.get() if enabled() else None


def model_call(*, role: str, model: str | None, system: str | None, prompt: str | None, response: str | None,
               params: dict[str, Any] | None = None, tokens_in: int | None = None, tokens_out: int | None = None,
               hit_output_cap: bool | None = None, duration_ms: int | None = None, parse_ok: bool | None = None,
               validator: str | None = None, accepted: bool | None = None, reason_code: str | None = None,
               reason_text: str | None = None, round: int | None = None, prompt_template_sha: str | None = None,
               step: str | None = None, substep: str | None = None, unit_id: str | None = None,
               record_path: str | None = None, status: str | None = None) -> str | None:
    """Record one model call with its full prompt and response (both stored as artefacts)."""
    w = _current()
    if w is None:
        return None
    cur = _step.get()
    call_id = w.next_id("mc")
    refs = {k: (w.artifact(v, kind, name=f"{call_id}.{k}") if v is not None else None)
            for k, v, kind in (("system", system, "prompt"), ("prompt", prompt, "prompt"),
                               ("response", response, "response"))}
    if reason_code is None and reason_text:
        reason_code = _reasons.classify(reason_text)
    w.emit("model_call", call_id=call_id, unit_id=unit_id or _unit.get(),
           step=step or (cur.fields["step"] if cur else None),
           substep=substep or (cur.fields.get("substep") if cur else None), role=role, model=model,
           params=params or {}, system=refs["system"], prompt=refs["prompt"], response=refs["response"],
           tokens_in=tokens_in, tokens_out=tokens_out, hit_output_cap=hit_output_cap, duration_ms=duration_ms,
           parse_ok=parse_ok, validator=validator, accepted=accepted,
           reason_code=_reasons.check(reason_code) if reason_code else None, reason_text=reason_text,
           round=round, prompt_template_sha=prompt_template_sha, record_path=record_path, status=status, t_start=now())
    return call_id


def fact(kind: str, key: str, **data: Any) -> None:
    """A coverage fact: ``op``, ``binding``, ``replay`` or ``task``."""
    w = _current()
    if w is not None:
        w.emit("fact", kind=kind, key=key, data=data)


@contextmanager
def unit_scope(unit_id: str | None) -> Iterator[None]:
    token = _unit.set(unit_id)
    try:
        yield
    finally:
        _unit.reset(token)
