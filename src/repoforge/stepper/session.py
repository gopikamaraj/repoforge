"""The session controller the debug view drives.

A session wraps an :class:`~repoforge.stepper.core.Engine` with a :class:`~repoforge.stepper.store.SessionStore`
and a :class:`~repoforge.stepper.gate.Gate`. Controls:

* ``step``: run the next step; ``run_to(step)``; ``run_to_breakpoint``; ``run_to_first_failure``;
* ``rerun(step)``: go back to the checkpoint before that step's latest run and run it again;
* ``edit(step, key, value)``: go back to before ``step`` (if it already ran), set a state value, and mark every
  later executed step stale;
* ``fork(entry)``: a new session whose initial state is this session's checkpoint after that entry;
* ``cancel``: stop at the next model call (a pending call is cancelled at once); a running Docker or Harbor
  command is not killed, the run stops after it.

Long steps run in a background worker; the UI polls. One step runs at a time in the whole process (``RUN_LOCK``).
Inside the worker the gate, the sub-step sink, the trace binding (the session's ``events.jsonl``) and the stdout
capture (``logs/<n>-<step>.log``) are installed for that thread only.
"""

from __future__ import annotations

import io
import json
import shutil
import sys
import threading
import time
import traceback
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from repoforge.stepper import capture, codec, entry as entry_mod, gate as gate_mod, starts
from repoforge.stepper.core import Engine, Executed
from repoforge.stepper.store import SessionStore, list_sessions, new_sid, sessions_root

RUN_LOCK = threading.Lock()
_OPEN: dict[str, "Session"] = {}
_OPEN_LOCK = threading.Lock()


# -- stdout routing: a step's prints go to its log file (only inside a session worker) --------------

class _Router(io.TextIOBase):
    def __init__(self, base: Any) -> None:
        self.base = base
        self.local = threading.local()

    def write(self, s: str) -> int:
        fh = getattr(self.local, "fh", None)
        if fh is not None:
            fh.write(s)
            fh.flush()
            return len(s)
        return self.base.write(s)

    def flush(self) -> None:
        fh = getattr(self.local, "fh", None)
        (fh or self.base).flush()

    @property
    def encoding(self) -> str:  # type: ignore[override]
        return getattr(self.base, "encoding", "utf-8")


_ROUTER: _Router | None = None


def _router() -> _Router:
    global _ROUTER
    if _ROUTER is None or sys.stdout is not _ROUTER:
        _ROUTER = _Router(sys.stdout)
        sys.stdout = _ROUTER
    return _ROUTER


# -- sessions -----------------------------------------------------------------------------------------

def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Session:
    def __init__(self, sid: str, app: dict[str, Any]) -> None:
        self.app = app  # {"root": sessions root, "data_dir", "trace_dir", "env_file"}
        self.store = SessionStore(sid, app.get("root"))
        self.sid = sid
        self.meta = self.store.meta()
        if not self.meta:
            raise ValueError("no such session")
        self.flow = starts.FLOWS[self.meta["flow"]]
        self.engine: Engine | None = None
        self.worker: threading.Thread | None = None
        self.status = "idle"  # idle | running | paused-model | ended | error
        self.message = ""
        self.stop_requested = False
        self.recorded = self._recorded_source()
        # Phase 5 (P5-D18): a captured script/CLI session records gate_mode "pass-through" (no gate ran); opening it
        # in the debugger must not fail on that. It is never resumed under its own gate (fork/verify set new options).
        mode = self.meta.get("gate_mode", "pause")
        self.gate = gate_mod.Gate(self.store.dir, mode=mode if mode in gate_mod.MODES else "pause",
                                  step_name=lambda: (self.engine.position or "") if self.engine else "",
                                  recorded=self.recorded.by_hash,
                                  replay=self.recorded.next_for if self.recorded.available() else None,
                                  on_change=self._changed)
        self.gate.model_seconds = float(self.meta.get("model_seconds") or 0.0)
        self.current_n: int | None = None
        self.substeps_path = self.store.dir / "substeps.jsonl"

    # -- construction -------------------------------------------------------------------------

    @classmethod
    def create(cls, app: dict[str, Any], flow: str, start: dict[str, Any], *, options: dict[str, Any] | None = None,
               parent: dict[str, Any] | None = None, initial: dict[str, Any] | None = None,
               position: str | None = None, sid: str | None = None) -> "Session":
        if flow not in starts.FLOWS:
            raise ValueError(f"unknown flow {flow!r}")
        sid = sid or new_sid(flow)
        store = SessionStore(sid, app.get("root"))
        options = dict(options or {})
        state = initial if initial is not None else _initial_state(flow, start, store.dir, options)
        meta = {"sid": sid, "flow": flow, "start": start, "created": now(), "parent": parent,
                "gate_mode": options.pop("gate_mode", "pause"), "skip_validation": bool(options.pop("skip_validation", False)),
                "breakpoints": list(options.pop("breakpoints", [])), "stale": [], "model_seconds": 0.0,
                "options": options, "counter": 0}
        store.write_meta(meta)
        first = position or starts.FLOWS[flow].steps[0].id
        store.initial(state, first)
        s = cls(sid, app)
        # a session started from a checkpoint (fork, "from here") restores the runtime from that state (the local
        # flow's drafter counters and calls, its context): restored=True, as when a session is reopened
        s.engine = s._new_engine(state, first, restored=initial is not None)
        with _OPEN_LOCK:
            _OPEN[sid] = s
        return s

    @classmethod
    def open(cls, sid: str, app: dict[str, Any]) -> "Session":
        with _OPEN_LOCK:
            s = _OPEN.get(sid)
            if s is None:
                s = cls(sid, app)
                _OPEN[sid] = s
            return s

    def _recorded_source(self) -> starts.Recorded:
        by_role: dict[str, list[dict[str, Any]]] = {}
        o = self.meta.get("options") or {}
        tdir = Path(self.app["trace_dir"]) if self.app.get("trace_dir") else None
        if o.get("recorded_session"):  # "Debug from here" / verify: answer from the original run's own calls
            return starts.Recorded.from_session(SessionStore(o["recorded_session"], self.app.get("root")), tdir)
        src = o.get("recorded_attempt")
        if src:
            by_role = starts.recorded_calls_for_attempt(Path(src["run_dir"]), src["attempt"])
        return starts.Recorded(by_role, tdir)

    def _runtime(self, state: dict[str, Any]) -> Any:
        if self.meta["flow"] == "entry":
            from repoforge.stepper.entry import EntryRuntime

            return EntryRuntime((self.meta.get("options") or {}).get("entry") or self.meta.get("entry"))
        if self.meta["flow"] == "spec_compiled":
            return starts.sc_mod.Runtime(starts.sc_mod.load_pipeline())
        return _localflow_runtime(self)

    def _opts(self) -> dict[str, Any]:
        o = dict(self.meta.get("options") or {})
        o.update(skip_validation=self.meta.get("skip_validation", False), data_dir=str(self.app["data_dir"]),
                 tasks_out=str(self.store.dir / "tasks"), validation_out=str(self.store.dir / "validations"))
        if self.meta["flow"] == "spec_compiled":
            o["make_model"] = lambda: _session_model(self)
        return o

    def _new_engine(self, state: dict[str, Any], position: str | None, *, restored: bool) -> Engine:
        eng = Engine(self.flow, state, opts=self._opts(), store=self.store, rt=self._runtime(state), start=position,
                     restored=restored)
        eng.on_substep = self._substep
        eng.next_n = self._next_n
        live = self._live_entries()
        eng.last_checkpoint = live[-1]["name"] if live else None  # each step records the checkpoint it starts from
        return eng

    def ensure_engine(self) -> Engine:
        if self.engine is None:
            live = self._live_entries()
            last = live[-1]
            state = self.store.load_state(last["name"])
            self.engine = self._new_engine(state, last["next"], restored=True)
            self.engine.history = [self._executed(c) for c in live if c["n"] > 0 and c["step"]
                                   and not str(c["step"]).startswith("edit-")]
            self.engine.exit_code = None
        return self.engine

    @staticmethod
    def _executed(c: dict[str, Any]) -> Executed:
        r = c.get("result") or {}
        return Executed(n=c["n"], step=c["step"], status=r.get("status", "pass"), reason_code=r.get("reason_code"),
                        reason_text=r.get("reason_text"), metrics=r.get("metrics") or {},
                        seconds=r.get("seconds") or 0.0, started=r.get("started") or 0.0, checkpoint=c["name"],
                        error_trace=r.get("error_trace"))

    # -- what the UI polls --------------------------------------------------------------------

    def view(self) -> dict[str, Any]:
        eng = self.ensure_engine()
        stale = set(self.meta.get("stale", []))
        timeline = []
        for c in self.store.checkpoints():
            r = c.get("result") or {}
            if c.get("label"):  # a nested flow's start snapshot: shown through its steps
                continue
            timeline.append({"n": c["n"], "step": c["step"], "checkpoint": c["name"], "next": c["next"],
                             "nested": bool(c.get("nested")), "flow": c.get("flow"), "scope": c.get("scope"),
                             "status": "start" if c["n"] == 0 else r.get("status"),
                             "reason_code": r.get("reason_code"), "reason_text": r.get("reason_text"),
                             "metrics": r.get("metrics") or {}, "seconds": r.get("seconds"),
                             "stale": c["n"] in stale, "not_stored": sorted((c.get("not_stored") or {}).keys())})
        pend = self.gate.pending
        elapsed = sum((t["seconds"] or 0) for t in timeline if not t["stale"])
        return {"sid": self.sid, "flow": self.meta["flow"], "flow_name": self.flow.name, "start": self.meta["start"],
                "parent": self.meta.get("parent"), "created": self.meta["created"], "status": self.status,
                "message": self.message, "position": eng.position, "running_step": self.current_step(),
                "gate_mode": self.gate.mode, "skip_validation": self.meta.get("skip_validation", False),
                "breakpoints": self.meta.get("breakpoints", []), "timeline": timeline,
                "pending": pend.public() if pend else None, "elapsed_s": round(elapsed, 1),
                "model_s": round(self.gate.model_seconds, 1), "exit_code": eng.exit_code,
                "steps": [s.contract() for s in self.flow.steps],
                "loops": [lp.__dict__ for lp in self.flow.loops],
                "calls": self.gate.history[-400:], "recorded": self.meta.get("options", {}).get("recorded_steps")}

    def current_step(self) -> str | None:
        return self.engine.position if self.status in ("running", "paused-model") and self.engine else None

    def _changed(self) -> None:
        if self.status in ("running", "paused-model"):
            self.status = "paused-model" if self.gate.pending and self.gate.pending.state == "pending" else "running"

    def _substep(self, step: Any, name: str, status: str, reason_code: str | None = None,
                 reason_text: str | None = None, **metrics: Any) -> None:
        self._write_substep({"n": self.current_n, "step": step.id, "name": name, "status": status,
                             "reason_code": reason_code, "reason_text": reason_text, "metrics": metrics})

    def _sink(self, kind: str, data: dict[str, Any]) -> None:
        """Rounds reported by the wrapped code (model tries, local runs, settle rounds)."""
        step = self.engine.position if self.engine else None
        if kind == "model-try":
            ok = bool(data.get("ok"))
            probs = list(data.get("problems") or [])
            if not ok and not probs and data.get("public_failures"):  # D: the public cases the draft still fails
                probs = [f"public case fails: {c}" for c in data["public_failures"]]
            name = f"{data.get('step')} try {data.get('try')} (candidate {data.get('candidate', 0)})"
            if data.get("infra_retry"):
                name += " infra retry"
            self._write_substep({"n": self.current_n, "step": step, "name": name, "kind": kind,
                                 "status": "pass" if ok else "fail", "reason_text": "; ".join(map(str, probs))[:1500],
                                 "metrics": {k: data.get(k) for k in ("gap", "n", "tokens_in", "tokens_out",
                                                                      "temperature", "think", "wall_s", "status",
                                                                      "public_passed", "phase")}})
            if data.get("n") is not None and self.engine is not None:
                attempt = self.engine.state.get("attempt_id", "")
                parsed = not any("schema validation" in str(p) or "parse" in str(p).lower() for p in probs) \
                    if not ok else True
                self.gate.note_outcome(attempt, str(data.get("step")), int(data["n"]), parsed=parsed,
                                       check={"ok": ok, "problems": probs[:8]})
        elif kind == "local-run":
            self._write_substep({"n": self.current_n, "step": step, "kind": kind,
                                 "name": f"local run {data.get('label')}", "status": "pass",
                                 "metrics": {k: v for k, v in data.items() if k != "label"}})
        else:
            self._write_substep({"n": self.current_n, "step": step, "kind": kind,
                                 "name": f"{data.get('loop', kind)} round {data.get('round')}", "status": "pass",
                                 "metrics": data})

    def _write_substep(self, entry: dict[str, Any]) -> None:
        from repoforge.trace.redact import redact_obj

        entry["at"] = now()
        clean, _ = redact_obj(entry)
        with self.substeps_path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(clean, ensure_ascii=False, default=str) + "\n")

    def substeps(self, n: int | None = None) -> list[dict[str, Any]]:
        if not self.substeps_path.is_file():
            return []
        out = [json.loads(x) for x in self.substeps_path.read_text(encoding="utf-8").splitlines() if x.strip()]
        return [e for e in out if n is None or e.get("n") == n]

    # -- controls -----------------------------------------------------------------------------

    def start(self, action: str, **args: Any) -> None:
        """Run ``action`` in the background worker (step / run_to / breakpoint / first_failure / rerun)."""
        if self.worker is not None and self.worker.is_alive():
            raise ValueError("this session is already running")
        if not RUN_LOCK.acquire(blocking=False):
            raise ValueError("another session is running a step; one step runs at a time")
        try:
            eng = self.ensure_engine()
            if action == "rerun":
                self._rewind_to(args["step"])
            elif eng.position is None:
                raise ValueError("the flow has ended; re-run a step or fork")
        except BaseException:
            RUN_LOCK.release()
            raise
        self.stop_requested = False
        self.gate.reset_cancel()
        self.status, self.message = "running", ""
        self.worker = threading.Thread(target=self._work, args=(action, args), daemon=True,
                                       name=f"debug-{self.sid}")
        self.worker.start()

    def _work(self, action: str, args: dict[str, Any]) -> None:
        from repoforge import trace

        router = _router()
        tok_gate = gate_mod.install(self.gate)
        tok_sink = gate_mod.install_sink(self._sink)
        try:
            with trace.bind(self.store.writer()):
                first = True
                while self.engine is not None and self.engine.position is not None:
                    pos = self.engine.position
                    if action == "run_to" and pos == args.get("step"):
                        break
                    if not first:
                        if self.stop_requested:
                            break
                        if action in ("step", "rerun"):
                            break
                        if action == "run_to" and pos == args.get("step"):
                            break
                        if action == "breakpoint" and pos in set(self.meta.get("breakpoints", [])):
                            break
                    first = False
                    ex = self._run_one(router)
                    if ex.status == "cancelled" or ex.error_trace:
                        break
                    if action == "first_failure" and ex.status in ("fail", "error"):
                        break
            self.status = "ended" if self.engine and self.engine.position is None else "idle"
        except Exception as exc:  # noqa: BLE001 - a bug in the controller: report it on the session
            self.status, self.message = "error", f"{type(exc).__name__}: {exc}\n{traceback.format_exc()[-3000:]}"
        finally:
            gate_mod.uninstall(tok_gate)
            gate_mod._sink.reset(tok_sink)
            self.meta = {**self.store.meta(), "model_seconds": self.gate.model_seconds}
            self.store.write_meta(self.meta)
            RUN_LOCK.release()

    def _run_one(self, router: _Router) -> Executed:
        from repoforge import trace

        eng = self.engine
        assert eng is not None
        self.meta["counter"] = int(self.meta.get("counter", 0)) + 1
        n = self._next_n()
        self.current_n = n
        step = eng.flow.step(eng.position)  # type: ignore[arg-type]
        log = self.store.log_path(n, step.id)
        fh = log.open("a", encoding="utf-8", newline="\n")
        router.local.fh = fh
        cap = self._capture()
        act = entry_mod.Active(self.store, cap, self.meta)
        entry_mod._ACTIVE.append(act)
        o = self.meta.get("options") or {}
        try:
            if o.get("protect") and o.get("hide_created"):
                cap.hide(list(o["hide_created"]))  # the files as they were before the original step
            put = cap.put_inputs(list(o["restore_inputs"])) if o.get("protect") and o.get("restore_inputs") else None
            with trace.step(step.canonical, substep=step.id, unit_id=f"{self.sid}:session") as ts, \
                    capture.root(cap, "session-step", f"{n}", batch=False):
                ex = eng.step()
            if put and (put["restored"] or put["unavailable"]) and getattr(ex, "checkpoint", None):
                tree = self.store.capture(ex.checkpoint)  # inputs changed since the run: their recorded content
                if tree is not None:
                    tree.setdefault("events", []).insert(0, {"type": "rerun.inputs", "at": capture.now(), **put})
                    self.store.write_capture(ex.checkpoint, tree)
                if ex.status in ("fail", "error", "cancelled"):
                    ts.set("error" if ex.status == "error" else "fail", ex.reason_code, ex.reason_text)
                elif ex.status == "skip":
                    ts.skip(None, ex.reason_text)
                ts.metrics.update({"n": n, "step": step.id})
        finally:
            if act in entry_mod._ACTIVE:
                entry_mod._ACTIVE.remove(act)
            if (self.meta.get("options") or {}).get("protect"):
                cap.restore()
                cap.unhide()
                cap.take_inputs()
            router.local.fh = None
            fh.close()
        return ex

    def _capture(self) -> Any:
        """This session's capture (complete capture is on for debug sessions too); the environment once."""
        if getattr(self, "_cap", None) is None:
            o = self.meta.get("options") or {}
            self._cap = capture.Capture(self.store.root, self.sid, protect=bool(o.get("protect")))
            if self.store.capture("session") is None:
                self.store.write_capture("session", {"environment": self._cap.environment(
                    o.get("entry") or {"kind": "debug", "flow": self.meta["flow"]})})
        return self._cap

    def _next_n(self) -> int:
        cps = self.store.checkpoints()
        return (max(c["n"] for c in cps) + 1) if cps else 1

    def wait(self, timeout: float = 3600.0) -> None:
        if self.worker is not None:
            self.worker.join(timeout)

    def cancel(self) -> None:
        self.stop_requested = True
        self.gate.cancel()

    def set_option(self, key: str, value: Any) -> None:
        meta = self.store.meta()
        if key == "gate_mode":
            if value == "recorded" and not self.recorded.available():
                raise ValueError("test mode needs a recorded attempt (start the session from a trace unit)")
            self.gate.set_mode(value)
            meta["gate_mode"] = value
        elif key == "skip_validation":
            meta["skip_validation"] = bool(value)
            if self.engine:
                self.engine.opts["skip_validation"] = bool(value)
        elif key == "breakpoints":
            ids = {s.id for s in self.flow.steps}
            meta["breakpoints"] = [b for b in value if b in ids]
        else:
            raise ValueError(f"unknown option {key!r}")
        self.meta = meta
        self.store.write_meta(meta)

    def _busy(self) -> None:
        if self.worker is not None and self.worker.is_alive():
            raise ValueError("the session is running; cancel or wait")

    def _live_entries(self) -> list[dict[str, Any]]:
        """The session's own flow's checkpoints (not stale; nested flows' checkpoints and snapshots left out)."""
        stale = set(self.meta.get("stale", []))
        return [c for c in self.store.checkpoints() if c["n"] not in stale and not c.get("nested")
                and not c.get("label")]

    def _rewind_to(self, step_id: str) -> None:
        """Back to the state just before ``step_id``'s latest live run (or keep the state if it is next)."""
        eng = self.ensure_engine()
        if eng.position == step_id and not any(c["step"] == step_id for c in self._live_entries()):
            return
        live = self._live_entries()
        idx = max((i for i, c in enumerate(live) if c["step"] == step_id), default=None)
        if idx is None:
            if eng.position == step_id:
                return
            raise ValueError(f"step {step_id!r} has not run in this session")
        before = live[idx - 1]
        later = [c["n"] for c in live[idx:]]
        meta = self.store.meta()
        meta["stale"] = sorted(set(meta.get("stale", [])) | set(later))
        self.meta = meta
        self.store.write_meta(meta)
        state = self.store.load_state(before["name"])
        self.engine = self._new_engine(state, step_id, restored=True)
        self.engine.history = [self._executed(c) for c in live[:idx] if c["n"] > 0 and c["step"]
                               and not str(c["step"]).startswith("edit-")]

    def rewind(self, step_id: str) -> None:
        self._busy()
        self._rewind_to(step_id)
        self.status = "idle"

    def edit(self, step_id: str, key: str, value_json: Any) -> None:
        """Set a state value as an input of ``step_id`` (going back to before it if it already ran)."""
        self._busy()
        eng = self.ensure_engine()
        step = self.flow.step(step_id)
        if key == "spec_yaml":
            self._rewind_to(step_id)
            spec = Path(self.ensure_engine().state["argv"][0])
            if self.store.dir.resolve() not in spec.resolve().parents:
                raise ValueError("the session's spec copy is not inside the session")
            spec.write_text(str(value_json), encoding="utf-8", newline="\n")
            self._record_edit(step_id, key)
            return
        if key not in step.reads and key not in step.editable:
            raise ValueError(f"{key!r} is not an input of step {step_id}")
        self._rewind_to(step_id)
        eng = self.ensure_engine()
        old = eng.state.get(key)
        new = codec.decode(value_json)
        if old is not None and type(new) is not type(old) and not (isinstance(old, (list, tuple)) and isinstance(new, (list, tuple))):
            raise ValueError(f"the new value is a {type(new).__name__}; {key} holds a {type(old).__name__}")
        eng.state[key] = new
        self._record_edit(step_id, key)

    def _record_edit(self, step_id: str, key: str) -> None:
        eng = self.ensure_engine()
        n = self._next_n()
        ex = Executed(n=n, step=f"edit-{key}", status="pass", reason_code=None, reason_text=f"edited {key} before "
                      f"{step_id}", metrics={"key": key}, seconds=0.0, started=time.time())
        name = self.store.checkpoint(ex, eng.state, eng.position)
        # later live entries (if any remain after the rewind) are stale
        meta = self.store.meta()
        meta["stale"] = sorted(set(meta.get("stale", [])) | {c["n"] for c in self._live_entries() if c["n"] > n})
        self.meta = meta
        self.store.write_meta(meta)
        self.status = "idle"
        _ = name

    def state_keys(self, checkpoint: str | None = None) -> dict[str, Any]:
        cps = self.store.checkpoints()
        c = next((x for x in cps if x["name"] == checkpoint), None) if checkpoint else (cps[-1] if cps else None)
        if c is None:
            raise ValueError("no such checkpoint")
        return {"checkpoint": c["name"], "keys": c["keys"], "not_stored": c.get("not_stored") or {}}

    def value(self, sha: str) -> Any:
        return self.store.get_raw(sha)

    def fork(self, checkpoint: str) -> "Session":
        """A new session that starts from this session's ``checkpoint`` (its state and next step)."""
        self._busy()
        m = self.store.manifest(checkpoint)
        child_sid = new_sid(self.meta["flow"])
        child_dir = sessions_root(self.app.get("root")) / child_sid
        # copy the session-local folders and rewrite paths that point into the parent session
        for sub in ("inputs", "drafts", "contracts", "evidence", "tasks"):
            src = self.store.dir / sub
            if src.is_dir():
                shutil.copytree(src, child_dir / sub, dirs_exist_ok=True)
        drafts_parent = child_dir / "drafts" / self.sid
        if drafts_parent.is_dir():
            drafts_parent.rename(child_dir / "drafts" / child_sid)
        state = {}
        p_abs, c_abs = self.store.dir.resolve().as_posix(), child_dir.resolve().as_posix()
        p_rel, c_rel = self.store.dir.as_posix(), child_dir.as_posix()
        for k, sha in m["keys"].items():
            text = json.dumps(self.store.get_raw(sha), ensure_ascii=False)
            for a, b in ((f"{p_abs}/drafts/{self.sid}", f"{c_abs}/drafts/{child_sid}"),
                         (f"{p_rel}/drafts/{self.sid}", f"{c_rel}/drafts/{child_sid}"), (p_abs, c_abs), (p_rel, c_rel)):
                text = text.replace(a, b)
            state[k] = codec.decode(json.loads(text))
        options = {**(self.meta.get("options") or {}), "gate_mode": self.gate.mode,
                   "skip_validation": self.meta.get("skip_validation", False),
                   "breakpoints": self.meta.get("breakpoints", [])}
        if options["gate_mode"] == "recorded":
            options["gate_mode"] = "pause"  # the recorded sequence is consumed; the child pauses at calls
        child = Session.create(self.app, self.meta["flow"], self.meta["start"], options=options,
                               parent={"sid": self.sid, "checkpoint": checkpoint}, initial=state,
                               position=m["next"], sid=child_sid)
        return child


# -- building a session's initial state and runtime -----------------------------------------------

def _initial_state(flow: str, start: dict[str, Any], sdir: Path, options: dict[str, Any]) -> dict[str, Any]:
    kind = start.get("kind")
    if flow == "spec_compiled":
        if kind not in ("spec", "trace"):
            raise ValueError("the spec-compiled flow starts from a spec")
        return starts.spec_start(sdir, start["spec"], model=bool(start.get("model")), args=start.get("args"))
    if kind in ("cell", "planner", "trace"):
        brief = start.get("brief") or starts.cell_brief(start.get("cell") if kind == "cell" else None,
                                                        seed=int(options.get("seed", 0)))
        return {"brief": brief, "attempt_id": start.get("attempt_id") or "a01"}
    raise ValueError("the local flow starts from a grid cell, the planner, or a trace unit")


_STUDY_CACHE: dict[tuple[str, str], Any] = {}


def _localflow_runtime(sess: Session) -> Any:
    """LocalFlow for a session, built as ``factory generate --flow local`` builds it (run_local)."""
    from repoforge.adapters import get_adapter
    from repoforge.cli import _pin_from
    from repoforge.drafting.chain import Budget, Drafter
    from repoforge.drafting.local_flow.flow import LocalFlow
    from repoforge.drafting.local_flow.tuning import tuning_for
    from repoforge.drafting.redact import Redactor
    from repoforge.generation.generate import existing_contracts
    from repoforge.generation.study import study, write_study
    from repoforge.stepper.flows.localflow import Runtime

    o = sess.meta.get("options") or {}
    root = starts.REPO_ROOT
    ad = get_adapter(starts.default_adapter(root))
    contract_roots = [Path(p) for p in o.get("contract_roots") or [root / "contracts" / ad.name]]
    clone = Path(o.get("clone") or starts.full_clone(root))
    pin = _pin_from(contract_roots[0], ad.name)
    key = (clone.resolve().as_posix(), pin.commit)
    if key not in _STUDY_CACHE:
        _STUDY_CACHE[key] = study(clone, pin.commit, ad)
    data = _STUDY_CACHE[key]
    backend, secrets = _local_backend(sess)
    seed = int(o.get("seed", 0))
    drafter = Drafter([backend], sess.store.dir / "drafts", sess.sid, seed=seed, redactor=Redactor(secrets),
                      budget=Budget(0.0, 0.0), tries_per_backend=1)
    if not (drafter.run_dir / "study.json").is_file():
        write_study(data, drafter.run_dir / "study.json")
    _covered, _listing, ids = existing_contracts(contract_roots)
    tuning = tuning_for(o.get("tuning") or "none", reference_best_of=o.get("reference_best_of"))
    flow = LocalFlow(adapter=ad, repo=pin, clone=clone, study=data, drafter=drafter,
                     work=sess.store.dir / "work", contracts_out=sess.store.dir / "contracts" / "generated",
                     tasks_out=sess.store.dir / "tasks", evidence=sess.store.dir / "validations",
                     data_dir=Path(sess.app["data_dir"]), contract_roots=contract_roots,
                     existing_ids=set(ids) | set(o.get("extra_existing_ids") or []),
                     validate=bool(o.get("validate", True)),
                     code_model=o.get("code_model"), seed=seed, idea_candidates=int(o.get("idea_candidates", 8)),
                     tuning=tuning, examples_root=Path(o["examples_root"]) if o.get("examples_root") else None)
    if tuning.keep_alive and getattr(backend, "name", "") == "ollama" and hasattr(backend, "keep_alive"):
        backend.keep_alive = tuning.keep_alive
    rt = Runtime(flow)
    if sess.meta.get("gate_mode") == "recorded":
        orig = flow.runner_for

        def runner_for(attempt_id: str, adir: Path) -> Any:  # test mode: recorded infra retries need no wait
            r = orig(attempt_id, adir)
            r.sleep = lambda _s: None
            return r

        flow.runner_for = runner_for  # type: ignore[method-assign]
    return rt


class _NoLiveBackend:
    """Stands in for Ollama when the session cannot (or must not) send: test mode, or no local model configured.
    Recorded / pasted answers still work through the gate; sending live raises."""

    name = "ollama"
    paid = False
    local = True
    timeout_s = 0.0
    num_ctx = 65536
    keep_alive = None

    def __init__(self, model: str | None, why: str) -> None:
        self.model, self.why = model, why

    def complete(self, req: Any, *, seed: int) -> Any:
        from repoforge.drafting.base import DraftingError

        raise DraftingError(f"no live model in this session: {self.why}")

    def max_cost_usd(self, req: Any) -> float:
        return 0.0

    def unload(self, models: Any = None) -> list[Any]:
        return []


def _local_backend(sess: Session) -> tuple[Any, list[str]]:
    """Ollama from the drafting settings (local only), or a stand-in that cannot send."""
    o = sess.meta.get("options") or {}
    if sess.meta.get("gate_mode") == "recorded":
        from repoforge.drafting.settings import default_model

        return _NoLiveBackend(o.get("model") or default_model(), "test mode answers from recorded calls"), {}
    from repoforge.drafting.backends import OllamaBackend
    from repoforge.drafting.local_flow.run import require_local
    from repoforge.drafting.settings import load_settings

    env_file = sess.app.get("env_file")  # None: the loader's one settings file
    try:
        s = load_settings({}, env_file=env_file).settings
        require_local(s)
        return OllamaBackend(s), s.secret_values()
    except Exception as exc:  # noqa: BLE001 - no model configured: recorded and pasted answers still work
        return _NoLiveBackend(o.get("model"), f"{type(exc).__name__}: {str(exc)[:200]}"), {}


def _session_model(sess: Session) -> Any:
    """Phase 3 (--model) for a spec-compiled session: the local model client, its calls through the gate."""
    from repoforge.synth.model import LocalModel, ModelUnavailable

    env_file = sess.app.get("env_file")  # None: the loader's one settings file
    log = sess.store.dir / "model-calls.jsonl"
    lock = starts.REPO_ROOT / "workspace" / "p3-model.lock"
    try:
        if sess.meta.get("gate_mode") == "recorded":
            raise ModelUnavailable("test mode")
        return LocalModel.from_env_file(env_file, sess.store.dir / "drafts", log, budget=800, lock=lock)
    except ModelUnavailable as exc:
        from repoforge.drafting.chain import Budget, Drafter
        from repoforge.drafting.redact import Redactor
        from repoforge.drafting.settings import default_model
        from repoforge.synth.model import SEED

        d = Drafter([_NoLiveBackend(default_model(), str(exc))], sess.store.dir / "drafts", sess.sid, seed=SEED,
                    redactor=Redactor({}), budget=Budget(0.0, 0.0))
        return LocalModel(d, default_model(), "-", log, budget=800, lock=lock)


def sessions(app: dict[str, Any]) -> list[dict[str, Any]]:
    return list_sessions(app.get("root"))
