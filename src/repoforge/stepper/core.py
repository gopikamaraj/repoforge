"""Steps, flows and the engine that runs them.

A **step** wraps existing pipeline code: ``run(ctx) -> StepResult``. It declares the state keys it reads and writes,
its canonical step (one of the trace tool's 15), whether it may call a model, its loops, and what pass/fail means.
A **flow** is the ordered steps plus loop definitions and the routing after a failure.

The **engine** runs a flow over a state dict:

* **batch** (``store=None``): what the CLI does. No checkpoints, no gate, objects stay in memory; an exception a
  step does not turn into a result propagates exactly as it did before the refactor (after the flow's ``finally``
  step has run, if it declares one).
* **interactive** (with a :class:`~repoforge.stepper.store.SessionStore`): after every step the whole state is
  checkpointed (each value stored once, by content hash) and the result is recorded; any step can be re-run from
  the checkpoint before it, in this process or a new one.
"""

from __future__ import annotations

import dataclasses
import time
import traceback
from collections.abc import Callable, Iterable
from typing import Any

STATUSES = ("pass", "fail", "skip", "error", "cancelled")
FIRST = object()  # Engine(start=FIRST): begin at the flow's first step (None means the flow has ended)


class StopFlow(Exception):
    """Raised inside a step to end the flow at once with an exit code (the original script's ``return n``)."""

    def __init__(self, code: int, text: str = "", metrics: dict[str, Any] | None = None,
                 reason_code: str | None = None) -> None:
        super().__init__(text)
        self.code, self.metrics, self.reason_code = code, dict(metrics or {}), reason_code


@dataclasses.dataclass
class StepResult:
    status: str = "pass"  # pass | fail | skip | error | cancelled
    reason_code: str | None = None
    reason_text: str | None = None
    metrics: dict[str, Any] = dataclasses.field(default_factory=dict)
    next: str | None = None  # jump to this step next (loops); None = the flow's routing
    stop: bool = False  # end the flow after this step
    exit_code: int | None = None  # the batch exit code when the flow ends here

    def __post_init__(self) -> None:
        if self.status not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}")


@dataclasses.dataclass(frozen=True)
class Step:
    id: str
    name: str
    canonical: str
    reads: tuple[str, ...]
    writes: tuple[str, ...]
    run: Callable[["Ctx"], StepResult]
    wraps: tuple[str, ...] = ()  # the existing functions it calls (documentation and STEPS.md)
    model: bool = False  # may call a model (through the gate)
    long: bool = False  # Docker, Harbor or many model calls: the UI shows a log tail
    loops: str = ""  # its internal loops (retry rounds, best-of-N, arbitration), one line
    passes: str = ""  # what counts as pass / fail, with reason codes
    explain: str = ""  # what it does and why, for the debug view
    harbor: bool = False  # validation step: "skip validation" in a debug session skips it
    finally_: bool = False  # always runs at the end (the original code's ``finally``)
    editable: tuple[str, ...] = ()  # state keys the debug view offers for editing before this step

    def contract(self) -> dict[str, Any]:
        return {"id": self.id, "name": self.name, "canonical": self.canonical, "reads": list(self.reads),
                "writes": list(self.writes), "wraps": list(self.wraps), "model": self.model, "long": self.long,
                "loops": self.loops, "passes": self.passes, "explain": self.explain, "harbor": self.harbor,
                "finally": self.finally_, "editable": list(self.editable)}


@dataclasses.dataclass(frozen=True)
class Loop:
    id: str
    label: str
    steps: tuple[str, ...]  # the steps inside the loop, in order
    limit: str  # how many times it can go round, as the code says
    driver: str  # the step that decides whether to go round again


@dataclasses.dataclass
class Flow:
    id: str
    name: str
    steps: list[Step]
    loops: list[Loop] = dataclasses.field(default_factory=list)
    # where to go after a step that did not pass (``fail``/``error``); None ends the flow (after the finally step)
    on_fail: Callable[[Step, StepResult, dict[str, Any]], str | None] = lambda _s, _r, _st: None
    # runtime objects (clients, checkers, caches) for a state; rebuilt after a restore
    runtime: Callable[[dict[str, Any], dict[str, Any]], Any] = lambda _state, _opts: None
    before: Callable[[Any, dict[str, Any], bool], None] = lambda _rt, _state, _restored: None
    after: Callable[[Any, dict[str, Any]], None] = lambda _rt, _state: None
    # turn an exception into a result (e.g. the local flow's IdeaFailed); None = not handled
    catch: Callable[[Step, BaseException, dict[str, Any]], StepResult | None] = lambda _s, _e, _st: None

    def step(self, step_id: str) -> Step:
        for s in self.steps:
            if s.id == step_id:
                return s
        raise KeyError(f"flow {self.id} has no step {step_id!r}")

    def index(self, step_id: str) -> int:
        return [s.id for s in self.steps].index(step_id)

    def following(self, step_id: str) -> str | None:
        i = self.index(step_id) + 1
        while i < len(self.steps) and self.steps[i].finally_:
            i += 1
        return self.steps[i].id if i < len(self.steps) else self.final()

    def final(self) -> str | None:
        return next((s.id for s in self.steps if s.finally_), None)

    def contract(self) -> dict[str, Any]:
        return {"id": self.id, "name": self.name, "steps": [s.contract() for s in self.steps],
                "loops": [dataclasses.asdict(lp) for lp in self.loops]}


class StateView:
    """The state a step sees: it may read its ``reads`` and ``writes`` and set only its ``writes``."""

    def __init__(self, state: dict[str, Any], step: Step, strict: bool = True) -> None:
        self._state, self._step, self._strict = state, step, strict
        self.written: set[str] = set()

    def _check(self, key: str, write: bool) -> None:
        if not self._strict:
            return
        ok = key in self._step.writes or (not write and key in self._step.reads)
        if not ok:
            raise KeyError(f"step {self._step.id} does not declare {'writing' if write else 'reading'} {key!r}")

    def __getitem__(self, key: str) -> Any:
        self._check(key, False)
        return self._state[key]

    def get(self, key: str, default: Any = None) -> Any:
        self._check(key, False)
        return self._state.get(key, default)

    def __contains__(self, key: str) -> bool:
        return key in self._state

    def __setitem__(self, key: str, value: Any) -> None:
        self._check(key, True)
        self._state[key] = value
        self.written.add(key)


@dataclasses.dataclass
class Ctx:
    state: StateView
    rt: Any
    step: Step
    opts: dict[str, Any]
    substep: Callable[..., None] = lambda *a, **k: None  # (name, status, reason_code=None, reason_text=None, **metrics)
    log: Callable[[str], None] = lambda _t: None


@dataclasses.dataclass
class Executed:
    n: int
    step: str
    status: str
    reason_code: str | None
    reason_text: str | None
    metrics: dict[str, Any]
    seconds: float
    started: float
    checkpoint: str | None = None
    model_seconds: float = 0.0
    error_trace: str | None = None


class Engine:
    """Runs a flow over ``state``. ``position`` is the next step to run (None: the flow has ended)."""

    def __init__(self, flow: Flow, state: dict[str, Any], *, opts: dict[str, Any] | None = None,
                 store: Any | None = None, rt: Any | None = None, start: Any = FIRST,
                 restored: bool = False) -> None:
        self.flow, self.state, self.opts, self.store = flow, state, dict(opts or {}), store
        self.rt = rt if rt is not None else flow.runtime(state, self.opts)
        self.position: str | None = flow.steps[0].id if start is FIRST else start
        self.history: list[Executed] = []
        self.exit_code: int | None = None
        self._restored = restored
        self._finally_done = False
        self.on_substep: Callable[..., None] | None = None
        self.on_log: Callable[[str, str], None] | None = None
        self.next_n: Callable[[], int] | None = None  # a session numbers executed steps globally
        self.nested = False  # a flow run inside another session's step (checkpoints go to that session)
        self.scope: str | None = None  # e.g. the attempt id of a nested local-flow run
        self.runtime_opts: dict[str, Any] | None = None  # a nested flow's runtime options (for Debug from here)
        self.last_checkpoint: str | None = None  # the checkpoint the next step starts from

    @property
    def done(self) -> bool:
        return self.position is None

    def run_batch(self) -> int:
        """Run to the end the way the CLI does: no pauses, exceptions propagate (after the finally step)."""
        while self.position is not None:
            self.step(batch=True)
        return self.exit_code if self.exit_code is not None else 0

    def step(self, *, batch: bool = False) -> Executed:
        from repoforge.stepper import capture as _cap

        if self.position is None:
            raise RuntimeError("the flow has ended")
        s = self.flow.step(self.position)
        view = StateView(self.state, s, strict=not batch)
        ctx = Ctx(state=view, rt=self.rt, step=s, opts=self.opts,
                  substep=(lambda *a, **k: self.on_substep(s, *a, **k)) if self.on_substep else (lambda *a, **k: None),
                  log=(lambda t: self.on_log(s.id, t)) if self.on_log else (lambda _t: None))
        self.flow.before(self.rt, self.state, self._restored)
        self._restored = False
        t0 = time.monotonic()
        started = time.time()
        err_trace = None
        name = f"{self.flow.id}.{s.id}" if self.nested else s.id
        with _cap.substep("step", name) as node:
            if node is not _cap.NULL:
                node.metrics.update(flow=self.flow.id, step=s.id, canonical=s.canonical, model=s.model,
                                    version=_cap.step_version(s.run), scope=self.scope)
                # the values themselves are in the checkpoints (before: ``from``, after: this step's), by hash
                node.inputs.update({k: {"$state": k} for k in s.reads if k in self.state})
            try:
                if s.harbor and self.opts.get("skip_validation"):
                    res = StepResult("skip", None, "validation skipped in this debug session")
                else:
                    res = s.run(ctx)
            except StopFlow as exc:
                from repoforge.trace.reasons import classify

                text = str(exc) or f"stopped with exit code {exc.code}"
                res = StepResult("fail", exc.reason_code or classify(text, default="stopped"), text,
                                 metrics=exc.metrics, stop=True, exit_code=exc.code)
            except BaseException as exc:  # noqa: BLE001 - routed below
                handled = self.flow.catch(s, exc, self.state)
                if handled is not None:
                    res = handled
                elif batch:
                    if self.store is not None:  # a captured batch run: record the failed step, then raise as before
                        text = f"{type(exc).__name__}: {exc}"[:2000]
                        node.set("error", None, text)
                        node.close()
                        self._finish(s, StepResult("error", None, text), t0, started, traceback.format_exc()[-6000:],
                                     node, position=s.id)
                    self._run_finally_after_exception(s)
                    raise
                else:
                    from repoforge.stepper.gate import GateCancelled

                    err_trace = traceback.format_exc()[-6000:]
                    if isinstance(exc, GateCancelled):
                        res = StepResult("cancelled", None, "cancelled while paused at a model call")
                    else:
                        res = StepResult("error", None, f"{type(exc).__name__}: {exc}"[:2000])
            finally:
                self.flow.after(self.rt, self.state)
            if node is not _cap.NULL:
                node.set(res.status, res.reason_code, res.reason_text)
                node.metrics.update(res.metrics if isinstance(res.metrics, dict) else {})
                node.outputs.update({k: {"$state": k} for k in s.writes if k in self.state})
        return self._finish(s, res, t0, started, err_trace, node)

    def _finish(self, s: Step, res: StepResult, t0: float, started: float, err_trace: str | None, node: Any,
                position: Any = FIRST) -> Executed:
        from repoforge.stepper import capture as _cap

        seconds = round(time.monotonic() - t0, 2)
        ex = Executed(n=self.next_n() if self.next_n else len(self.history) + 1, step=s.id, status=res.status,
                      reason_code=res.reason_code, reason_text=res.reason_text, metrics=res.metrics, seconds=seconds,
                      started=started, error_trace=err_trace)
        self.history.append(ex)
        if position is FIRST:
            if s.finally_:
                self._finally_done = True
            self.position = self._next(s, res)
            if res.exit_code is not None:
                self.exit_code = res.exit_code
            position = self.position
        if self.store is not None:
            extra = {"flow": self.flow.id, "scope": self.scope, "from": self.last_checkpoint,
                     "nested": self.nested, "runtime_opts": self.runtime_opts}
            ex.checkpoint = self.store.checkpoint(ex, self.state, position, extra=extra)
            if node is not _cap.NULL:
                self.store.write_capture(ex.checkpoint, node.to_json())
            self.last_checkpoint = ex.checkpoint
        return ex

    def _next(self, s: Step, res: StepResult) -> str | None:
        if res.status in ("cancelled",) or (res.status == "error" and not s.finally_ and res.next is None
                                            and self._interactive_error(res)):
            return s.id  # stay on this step: the owner can fix and re-run it
        if s.finally_:
            return None
        if res.next is not None:
            return res.next
        if res.stop:
            return self.flow.final() if not self._finally_done else None
        if res.status in ("fail", "error"):
            nxt = self.flow.on_fail(s, res, self.state)
            return nxt if nxt is not None else self.flow.final()
        return self.flow.following(s.id)

    def _interactive_error(self, res: StepResult) -> bool:
        """An unhandled exception in a session (a bug, a cancelled call): stay on the step."""
        return self.history[-1].error_trace is not None if self.history else False

    def _run_finally_after_exception(self, failed: Step) -> None:
        final = self.flow.final()
        if final is None or failed.finally_ or self._finally_done:
            return
        s = self.flow.step(final)
        self._finally_done = True
        s.run(Ctx(state=StateView(self.state, s, strict=False), rt=self.rt, step=s, opts=self.opts))

    def iter_until(self, stop: Callable[[Executed], bool]) -> Iterable[Executed]:
        while self.position is not None:
            ex = self.step()
            yield ex
            if stop(ex):
                return
