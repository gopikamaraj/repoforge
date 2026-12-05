"""Every run is a session: the CLI and every research script start here.

``run_entry`` wraps an entry point (a CLI command line, or a script's ``main``) so a normal batch run is a debug
session: non-interactive, the model gate passes calls straight through, capture on (``REPOFORGE_CAPTURE=0`` turns
it off). Its output, exit code and exceptions are exactly the entry point's own.

* An entry with its own flow (``scripts/research/pipeline.py`` -> the spec-compiled flow) runs its steps as the
  session's steps. Any other entry is the one-step ``entry`` flow (step ``run``).
* A flow that runs *inside* a step (the local flow's attempts inside ``factory generate --flow local``; the spec
  pipeline imported by another script) checkpoints into the same session (``<n>-<flow>.<step>``), so every inner step
  can be opened in the debugger from its checkpoint ("Debug from here").
* A child process started by a captured run records its parent (``REPOFORGE_PARENT_SESSION``), so a shell script's
  or a driver script's runs are linked.

Sessions go to ``REPOFORGE_SESSIONS_DIR`` or ``<repo>/.repoforge/sessions`` (git-ignored).
"""

from __future__ import annotations

import contextlib
import importlib.util
import inspect
import io
import os
import sys
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from repoforge.stepper import capture
from repoforge.stepper.core import Ctx, Engine, Flow, Step, StepResult
from repoforge.stepper.store import SessionStore, new_sid

REPO_ROOT = capture.REPO_ROOT
PARENT_ENV = "REPOFORGE_PARENT_SESSION"
SESSIONS_ENV = "REPOFORGE_SESSIONS_DIR"
# CLI groups that are tools, not pipelines: they are not captured (the UI server, the trace tool, sessions itself)
NOT_CAPTURED = ("ui", "trace", "sessions", "--help", "-h", "--version")


def sessions_dir() -> Path:
    env = os.environ.get(SESSIONS_ENV)
    return Path(env) if env else REPO_ROOT / ".repoforge" / "sessions"


@dataclass
class Active:
    """The session the current process is running (one at a time per process)."""

    store: SessionStore
    cap: capture.Capture
    meta: dict[str, Any]
    nested_count: dict[str, int] = field(default_factory=dict)

    def next_n(self) -> int:
        cps = self.store.checkpoints()
        return (max(int(c["n"]) for c in cps) + 1) if cps else 1


_ACTIVE: list[Active] = []


def active() -> Active | None:
    return _ACTIVE[-1] if _ACTIVE else None


# -- the one-step flow for entry points without their own flow ------------------------------------------------------

@dataclass
class EntryRuntime:
    entry: dict[str, Any]
    call: Callable[[list[str]], Any] | None = None

    def invoke(self, argv: list[str]) -> Any:
        call = self.call or resolve(self.entry)
        return call(argv)


# Phase 5 (P5-D19): environment variables that choose a run's folders and settings. They are part of the session's
# initial state (with argv), and the run step sets them while it runs, so a re-run from the checkpoint (sessions verify,
# Debug from here) uses the original run's values, not the re-running process's. Secret-like names are never kept.
RUN_ENV_PREFIXES = ("RESEARCH_", "ADVISOR_", "P4_")


def run_env() -> dict[str, str]:
    from repoforge.stepper.capture import _SECRETISH

    return {k: v for k, v in sorted(os.environ.items())
            if k.startswith(RUN_ENV_PREFIXES) and not _SECRETISH.search(k)}


@contextlib.contextmanager
def _with_env(env: dict[str, str] | None) -> Iterator[None]:
    """Set the recorded variables, and unset the run-setting variables the original run did not have; restore after."""
    if env is None:  # a session recorded before P5-D19: the process's environment, as before
        yield
        return
    prev = {k: os.environ.get(k) for k in set(env) | {k for k in os.environ if k in run_env()}}
    try:
        for k in prev:
            if k in env:
                os.environ[k] = env[k]
            else:
                os.environ.pop(k, None)
        yield
    finally:
        for k, v in prev.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _run(ctx: Ctx) -> StepResult:
    argv = list(ctx.state["argv"])
    env = ctx.state.get("env")
    code: Any = 0
    exc_out: BaseException | None = None
    out, err = io.StringIO(), io.StringIO()
    so, se = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = _Tee(so, out), _Tee(se, err)
    try:
        with _with_env(env):
            code = ctx.rt.invoke(argv)
    except SystemExit as exc:  # typer and scripts end with SystemExit: keep it, re-raise it after recording
        code = exc.code
        exc_out = exc
    finally:
        sys.stdout, sys.stderr = so, se
        capture.output("stdout", out.getvalue().encode("utf-8"))
        capture.output("stderr", err.getvalue().encode("utf-8"))
    ctx.state["exit_code"] = code if isinstance(code, int) or code is None else 1
    if exc_out is not None:
        ctx.rt.pending_exit = exc_out  # type: ignore[attr-defined]
    rc = code if isinstance(code, int) else (0 if code is None else 1)
    status = "pass" if rc == 0 else "fail"
    return StepResult(status, None if rc == 0 else "exit_nonzero", None if rc == 0 else f"exit code {rc}"
                      + (f": {code}" if isinstance(code, str) else ""), metrics={"exit_code": rc}, exit_code=rc)


ENTRY_FLOW = Flow(
    id="entry", name="Entry point (one step)",
    steps=[Step("run", "Run the entry point", "repo", ("argv", "env"), ("exit_code",), _run,
                wraps=("the script's main() / the CLI command",), long=True,
                passes="passes when the entry point exits 0; fail exit_nonzero otherwise; an exception is an error",
                explain="The whole entry point as one step. Its sub-steps (commands, model calls, decisions, nested "
                        "flows) are captured inside it; nested flows' steps have their own checkpoints.")],
    runtime=lambda state, opts: None,
)


def resolve(entry: dict[str, Any]) -> Callable[[list[str]], Any]:
    """The callable for an entry point recorded in a session (to re-run it)."""
    if entry["kind"] == "cli":
        def call(argv: list[str]) -> Any:
            from repoforge.cli import app

            return app(args=argv, prog_name="repoforge")
        return call
    if entry["kind"] == "script":
        path = (REPO_ROOT / entry["path"]).resolve()
        if REPO_ROOT.resolve() not in path.parents or path.suffix != ".py":
            raise ValueError("a script entry must be a .py file inside the repository")
        name = "repoforge_entry_" + path.stem
        mod = sys.modules.get(name)
        if mod is None:
            spec = importlib.util.spec_from_file_location(name, path)
            assert spec and spec.loader
            mod = importlib.util.module_from_spec(spec)
            sys.modules[name] = mod
            spec.loader.exec_module(mod)
        return script_call(path, mod.main)
    if entry["kind"] == "command":
        def call(argv: list[str]) -> Any:
            import subprocess

            return subprocess.run(argv, check=False).returncode  # noqa: S603 - the owner's own command line
        return call
    raise ValueError(f"unknown entry kind {entry['kind']!r}")


def script_call(path: Path, main: Callable[..., Any]) -> Callable[[list[str]], Any]:
    """Call a script's ``main`` as ``python <script> <argv>`` would (``sys.argv`` set; ``main(argv)`` or ``main()``)."""
    takes = bool(inspect.signature(main).parameters)

    def call(argv: list[str]) -> Any:
        old = sys.argv
        sys.argv = [str(path), *argv]
        try:
            return main(argv) if takes else main()
        finally:
            sys.argv = old
    return call


# -- running an entry as a session ---------------------------------------------------------------------------------

class _Tee(io.TextIOBase):
    """stdout/stderr: written as before, and copied into the session's step log."""

    def __init__(self, base: Any, log: Any) -> None:
        self.base, self.log = base, log

    def write(self, s: str) -> int:
        try:
            self.log.write(s)
        except (ValueError, OSError):
            pass
        return self.base.write(s)

    def flush(self) -> None:
        self.base.flush()
        with contextlib.suppress(ValueError, OSError):
            self.log.flush()

    def isatty(self) -> bool:
        return bool(getattr(self.base, "isatty", lambda: False)())

    def fileno(self) -> int:
        return self.base.fileno()

    @property
    def encoding(self) -> str:  # type: ignore[override]
        return getattr(self.base, "encoding", "utf-8")

    @property
    def errors(self) -> str | None:  # type: ignore[override]
        return getattr(self.base, "errors", None)

    @property
    def buffer(self) -> Any:
        return self.base.buffer

    def __getattr__(self, name: str) -> Any:
        return getattr(self.base, name)


@contextlib.contextmanager
def _tee(store: SessionStore) -> Iterator[None]:
    fh = (store.log_dir / "run.log").open("a", encoding="utf-8", newline="\n", errors="replace")
    o, e = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = _Tee(o, fh), _Tee(e, fh)
    try:
        yield
    finally:
        sys.stdout, sys.stderr = o, e
        fh.close()


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def run_entry(entry: dict[str, Any], argv: list[str], call: Callable[[list[str]], Any] | None = None, *,
              flow: Flow | None = None, state: dict[str, Any] | None = None, rt: Any = None,
              opts: dict[str, Any] | None = None, tags: list[str] | None = None) -> Any:
    """Run ``entry`` as a captured session; returns what the entry returned (its exit code).

    Not captured (returns ``call(argv)`` / runs the flow in plain batch): ``REPOFORGE_CAPTURE=0``, or a session is
    already running in this process (then the work is part of that session's current step)."""
    if not capture.wanted() or active() is not None:
        if flow is not None:
            return Engine(flow, state or {}, rt=rt, opts=opts).run_batch() if active() is None else \
                nested_engine(flow, state or {}, rt=rt, opts=opts).run_batch()
        assert call is not None
        return call(argv)
    flow = flow or ENTRY_FLOW
    root = sessions_dir()
    slug = entry.get("slug") or "run"
    sid = new_sid(slug)
    store = SessionStore(sid, root)
    parent = os.environ.get(PARENT_ENV)
    meta = {"sid": sid, "flow": flow.id, "kind": "run", "entry": entry, "argv": list(argv), "created": _now(),
            "start": {"kind": "run", "entry": entry, "argv": list(argv)}, "parent": _parent(parent),
            "gate_mode": "pass-through", "skip_validation": False, "breakpoints": [], "stale": [],
            "model_seconds": 0.0, "options": dict(opts or {}), "counter": 0, "tags": list(tags or []),
            "status": "running", "batch": True}
    store.write_meta(meta)
    cap = capture.Capture(root, sid)
    st = dict(state) if state is not None else {"argv": list(argv), "env": run_env()}
    first = flow.steps[0].id
    store.initial(st, first)
    rt_obj = rt if rt is not None else EntryRuntime(entry, call)
    eng = Engine(flow, st, store=store, rt=rt_obj, opts=opts)
    act = Active(store, cap, meta)
    eng.next_n = act.next_n
    eng.last_checkpoint = "000-start"
    t0 = time.monotonic()
    result: Any = None
    status = "error"
    prev_parent = os.environ.get(PARENT_ENV)
    _ACTIVE.append(act)
    gate_tok = _test_mode_gate(store)
    try:
        env = cap.environment(entry)
        store.write_capture("session", {"environment": env})
        os.environ[PARENT_ENV] = f"{sid}"
        with _tee(store), capture.root(cap, "run", sid, batch=True):
            result = eng.run_batch()
        status = "ended"
        pending = getattr(rt_obj, "pending_exit", None)
        if pending is not None:
            raise pending
        if flow is ENTRY_FLOW:
            result = st.get("exit_code")
        return result
    except SystemExit as exc:
        status = "ended"
        result = exc.code
        raise
    finally:
        if gate_tok is not None:
            from repoforge.stepper import gate as gate_mod

            gate_mod.uninstall(gate_tok)
        _ACTIVE.pop()
        if prev_parent is None:
            os.environ.pop(PARENT_ENV, None)
        else:
            os.environ[PARENT_ENV] = prev_parent
        meta = store.meta()
        meta.update(status=status, ended=_now(), seconds=round(time.monotonic() - t0, 2),
                    exit_code=result if isinstance(result, int) or result is None else 1,
                    capture=dict(cap.counts), models=cap.models, tools=cap.tools)
        store.write_meta(meta)
        sess = store.capture("session") or {}
        sess.update(models=cap.models, tools=cap.tools, counts=dict(cap.counts))
        store.write_capture("session", sess)


GATE_ENV = "REPOFORGE_GATE"


def _test_mode_gate(store: SessionStore) -> Any:
    """``REPOFORGE_GATE=recorded:<drafts run dir>``: answer every model call of this run from that recorded run
    (test mode; nothing is sent). Fixture tests use it so they need no GPU. Unset: calls pass straight through."""
    v = os.environ.get(GATE_ENV, "")
    if not v.startswith("recorded:"):
        return None
    from repoforge.stepper import gate as gate_mod
    from repoforge.stepper.starts import Recorded

    rec = Recorded.from_drafts(Path(v.split(":", 1)[1]))
    g = gate_mod.Gate(store.dir, mode="recorded", replay=rec.next_for, step_name=lambda: "run")
    meta = store.meta()
    meta["gate_mode"] = "recorded"
    meta["recorded_from"] = Path(v.split(":", 1)[1]).name
    store.write_meta(meta)
    return gate_mod.install(g)


def _parent(v: str | None) -> dict[str, Any] | None:
    if not v:
        return None
    return {"sid": v, "relation": "child process"}


def nested_engine(flow: Flow, state: dict[str, Any], *, rt: Any = None, opts: dict[str, Any] | None = None,
                  scope: str | None = None, runtime_opts: dict[str, Any] | None = None) -> Engine:
    """An engine for a flow that runs inside the current session's step: batch semantics (no pauses, exceptions
    propagate), checkpoints into that session (``<n>-<flow>.<step>``), first a ``<n>-<flow>.start`` snapshot."""
    act = active()
    eng = Engine(flow, state, rt=rt, opts=opts)
    if act is None or not capture.wanted():
        return eng
    eng.store = act.store
    eng.nested = True
    eng.scope = scope
    eng.runtime_opts = runtime_opts or {}
    eng.next_n = act.next_n
    extra = {"flow": flow.id, "scope": scope, "nested": True, "runtime_opts": runtime_opts or {}}
    eng.last_checkpoint = act.store.snapshot(act.next_n(), f"{flow.id}.start", state, eng.position, extra=extra)
    return eng


def cli_main(argv: list[str], app_call: Callable[[list[str]], Any]) -> Any:
    """The ``repoforge`` console entry: every pipeline command is a captured session."""
    words: list[str] = []
    skip = False
    for a in argv:  # the command words, past the global options (--data-dir X, --log-level X)
        if skip:
            skip = False
        elif a in ("--data-dir", "--log-level"):
            skip = True
        elif not a.startswith("-"):
            words.append(a)
    words = words[:2]
    if not words or words[0] in NOT_CAPTURED or any(a in ("--help", "-h", "--version") for a in argv):
        return app_call(argv)
    entry = {"kind": "cli", "command": " ".join(words), "slug": "cli-" + "-".join(words)[:40]}
    return run_entry(entry, argv, app_call)


def run_script(file: str, main: Callable[..., Any], argv: list[str] | None = None, *,
               tags: list[str] | None = None) -> Any:
    """``if __name__ == "__main__": raise SystemExit(run_script(__file__, main))``: the script as a session."""
    path = Path(file).resolve()
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        rel = path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        rel = path.as_posix()
    entry = {"kind": "script", "path": rel, "slug": "script-" + path.stem[:40]}
    return run_entry(entry, argv, script_call(path, main), tags=tags)
