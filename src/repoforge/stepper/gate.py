"""The model gate: every model call made inside a debug session goes through here.

``Drafter.call`` asks :func:`complete` for each backend call. Outside a session (a normal CLI run) no gate is
installed and the call goes straight to the backend, so batch runs are unchanged. Inside a session the gate:

* by default **pauses** with a pending call (model, system prompt, user prompt, parameters) and waits for the
  owner's decision: send live, edit then send, use the recorded response (offered only when a past trace has a
  response for the same prompt), or paste a response;
* with **auto-send live** on, sends at once;
* in **test mode** (``recorded``), answers from a recorded run and never sends: each call takes the next recorded
  call of the same role, whose prompt hash must match (else the replay stops and says where it diverged). A
  recorded failure (infrastructure error, context overflow) is raised again, so the flow takes the same path.

Live calls go to the session's backend (the local flow refuses any backend but Ollama). Every decision is written
to the session (``calls/<id>.json``) with the prompt, the parameters actually sent and the response, redacted.
"""

from __future__ import annotations

import contextvars
import dataclasses
import json
import threading
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from repoforge.core.hashing import sha256_bytes

MODES = ("pause", "auto", "recorded")
ACTIONS = ("live", "edit", "recorded", "paste", "cancel")
EDITABLE_PARAMS = ("temperature", "seed", "num_predict", "num_ctx")

_gate: contextvars.ContextVar["Gate | None"] = contextvars.ContextVar("repoforge_model_gate", default=None)
# a debug session's sub-step sink: loops report each round / try / local run here; outside a session it is unset
_sink: contextvars.ContextVar[Callable[[str, dict[str, Any]], None] | None] = contextvars.ContextVar(
    "repoforge_substep_sink", default=None)


def substep(kind: str, data: dict[str, Any]) -> None:
    """Report one round of a loop (a model try, a local test run, a settle round). No-op outside a session.
    With capture on, the round is also recorded on the current step (checks attach to their model call)."""
    from repoforge.stepper import capture

    capture.check(kind, data)
    fn = _sink.get()
    if fn is not None:
        fn(kind, data)


def install_sink(fn: Callable[[str, dict[str, Any]], None] | None) -> contextvars.Token:
    return _sink.set(fn)


class GateCancelled(Exception):
    """The owner cancelled the step while it was paused at a model call."""


class NoRecordedResponse(Exception):
    """Test mode: no recorded call is left for this role, or the recorded prompt differs (the replay diverged)."""


def current() -> "Gate | None":
    return _gate.get()


def install(gate: "Gate | None") -> contextvars.Token:
    return _gate.set(gate)


def uninstall(token: contextvars.Token) -> None:
    _gate.reset(token)


def prompt_sha(system: str, prompt: str) -> str:
    """The same hash the drafter records (``prompt_sha256``)."""
    return sha256_bytes(f"[system]\n{system}\n\n[user]\n{prompt}\n".encode())


def complete(backend: Any, req: Any, *, seed: int, attempt_id: str = "", n: int = 0) -> Any:
    """Called by the drafter for every backend call. No gate installed: the backend answers directly."""
    g = _gate.get()
    if g is None:
        return backend.complete(req, seed=seed)
    return g.complete(backend, req, seed=seed, attempt_id=attempt_id, n=n)


@dataclasses.dataclass
class PendingCall:
    id: str
    step: str
    attempt_id: str
    role: str
    n: int
    model: str | None
    system: str
    prompt: str
    params: dict[str, Any]
    prompt_sha256: str
    recorded: dict[str, Any] | None  # {"source", "response", "record"} when a past run answered this exact prompt
    created: str
    state: str = "pending"  # pending | sending | done | cancelled | error
    action: str | None = None
    sent: dict[str, Any] | None = None  # what was actually sent (after an edit)
    response: str | None = None
    error: str | None = None
    seconds: float | None = None
    tokens_in: int | None = None
    tokens_out: int | None = None
    # filled after the drafter and the step's checks have seen the answer
    parsed: bool | None = None
    check: dict[str, Any] | None = None

    def public(self) -> dict[str, Any]:
        return dataclasses.asdict(self)


class Gate:
    """One per session. Thread-safe: the step runs in the session's worker thread, decisions come from the UI."""

    def __init__(self, session_dir: Path, *, mode: str = "pause", step_name: Callable[[], str] = lambda: "",
                 recorded: Callable[[str, str, str], dict[str, Any] | None] | None = None,
                 replay: Callable[[str, str, int, str], dict[str, Any] | None] | None = None,
                 on_change: Callable[[], None] | None = None) -> None:
        if mode not in MODES:
            raise ValueError(f"gate mode must be one of {MODES}")
        self.dir = Path(session_dir) / "calls"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.mode = mode
        self.step_name = step_name
        self.recorded = recorded or (lambda _sha, _system, _prompt: None)
        self.replay = replay  # test mode: (attempt, role, n, prompt sha) -> the recorded record of that call
        self.on_change = on_change or (lambda: None)
        self._cv = threading.Condition()
        self._pending: PendingCall | None = None
        self._decision: dict[str, Any] | None = None
        self._cancel = False
        self.model_seconds = 0.0
        self.history: list[str] = sorted(p.stem for p in self.dir.glob("*.json"))

    # -- what the UI sees ---------------------------------------------------------------------

    @property
    def pending(self) -> PendingCall | None:
        return self._pending

    def load(self, call_id: str) -> dict[str, Any] | None:
        if not call_id.replace("-", "").isalnum():
            return None
        p = self.dir / f"{call_id}.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None

    def decide(self, call_id: str, action: str, **data: Any) -> None:
        """The owner's choice for the pending call (``live``, ``edit``, ``recorded``, ``paste``, ``cancel``)."""
        if action not in ACTIONS:
            raise ValueError(f"action must be one of {ACTIONS}")
        with self._cv:
            p = self._pending
            if p is None or p.id != call_id or p.state != "pending":
                raise ValueError("no such pending call")
            if action == "recorded" and not p.recorded:
                raise ValueError("no recorded response exists for this prompt")
            if action == "paste" and not isinstance(data.get("text"), str):
                raise ValueError("paste needs the response text")
            self._decision = {"action": action, **data}
            self._cv.notify_all()

    def set_mode(self, mode: str) -> None:
        if mode not in MODES:
            raise ValueError(f"gate mode must be one of {MODES}")
        with self._cv:
            self.mode = mode
            self._cv.notify_all()

    def cancel(self) -> None:
        with self._cv:
            self._cancel = True
            self._cv.notify_all()

    def reset_cancel(self) -> None:
        with self._cv:
            self._cancel = False

    def note_outcome(self, attempt_id: str, role: str, n: int, *, parsed: bool | None,
                     check: dict[str, Any] | None = None) -> None:
        """Attach what code made of the answer (parsed? which checks failed?) to the matching call."""
        for cid in reversed(self.history[-50:]):
            rec = self.load(cid)
            if rec and rec["attempt_id"] == attempt_id and rec["role"] == role and rec["n"] == n:
                if parsed is not None:
                    rec["parsed"] = parsed
                if check is not None:
                    rec["check"] = check
                self._save_dict(rec)
                self.on_change()
                return

    # -- the call itself (worker thread) ------------------------------------------------------

    def complete(self, backend: Any, req: Any, *, seed: int, attempt_id: str, n: int) -> Any:
        params = {"temperature": req.temperature, "seed": seed + req.candidate,
                  "num_predict": req.max_output_tokens, "num_ctx": req.num_ctx or getattr(backend, "num_ctx", None),
                  "think": req.think, "candidate": req.candidate}
        sha = prompt_sha(req.system, req.prompt)
        p = PendingCall(id=f"{len(self.history) + 1:04d}-{uuid.uuid4().hex[:6]}", step=self.step_name(),
                        attempt_id=attempt_id, role=req.role, n=n,
                        model=req.model or getattr(backend, "model", None), system=req.system, prompt=req.prompt,
                        params=params, prompt_sha256=sha, recorded=None,
                        created=datetime.now(UTC).isoformat(timespec="seconds"))
        if self.mode != "recorded":
            try:
                p.recorded = self.recorded(sha, req.system, req.prompt)
            except Exception:  # noqa: BLE001 - a lookup problem only hides the offer
                p.recorded = None
        self.history.append(p.id)
        with self._cv:
            self._pending = p
            self._decision = None
        self._save(p)
        self.on_change()
        try:
            if self.mode == "recorded":
                return self._replay(p)
            decision = self._wait(p)
            p.action = decision["action"]
            if p.action == "cancel":
                p.state = "cancelled"
                raise GateCancelled("cancelled at a model call")
            if p.action in ("recorded", "paste"):
                text = p.recorded["response"] if p.action == "recorded" else decision["text"]  # type: ignore[index]
                p.response, p.state, p.seconds = text, "done", 0.0
                p.sent = {"source": p.recorded.get("source") if p.action == "recorded" else "pasted"}  # type: ignore[union-attr]
                return self._completion(text, p, backend="gate:" + p.action)
            send_req, send_seed = req, seed
            if p.action == "edit":
                send_req, send_seed = self._edited(req, seed, decision)
            p.sent = {"system": send_req.system if send_req.system != req.system else None,
                      "prompt": send_req.prompt if send_req.prompt != req.prompt else None,
                      "temperature": send_req.temperature, "seed": send_seed + send_req.candidate,
                      "num_predict": send_req.max_output_tokens, "num_ctx": send_req.num_ctx,
                      "edited": p.action == "edit"}
            p.state = "sending"
            self._save(p)
            self.on_change()
            t0 = time.monotonic()
            try:
                comp = backend.complete(send_req, seed=send_seed)
            except Exception as exc:
                p.state, p.error = "error", f"{type(exc).__name__}: {exc}"[:2000]
                raise
            finally:
                p.seconds = round(time.monotonic() - t0, 2)
                self.model_seconds += p.seconds
            p.response, p.tokens_in, p.tokens_out, p.state = comp.text, comp.tokens_in, comp.tokens_out, "done"
            comp.meta = {**(comp.meta or {}), "gate": p.action, "gate_call": p.id}
            return comp
        finally:
            with self._cv:
                self._pending = None
            self._save(p)
            self.on_change()

    def _completion(self, text: str, p: PendingCall, *, backend: str, rec: dict[str, Any] | None = None) -> Any:
        from repoforge.drafting.base import Completion

        r = rec or {}
        return Completion(text=text, backend=r.get("backend") or backend,
                          model_requested=r.get("model_requested") or p.model or "",
                          model_reported=r.get("model_reported"), tokens_in=r.get("tokens_in"),
                          tokens_out=r.get("tokens_out"), seconds=0.0, model_digest=r.get("model_digest"),
                          cost_basis=f"not sent ({p.action})", options=dict(r.get("options") or {}),
                          meta=dict(r.get("meta") or {"gate": p.action, "gate_call": p.id}))

    def _replay(self, p: PendingCall) -> Any:
        """Test mode: answer with the next recorded call of this role, or raise its recorded failure."""
        from repoforge.drafting import http
        from repoforge.drafting.base import ContextOverflowError

        p.action = "recorded"
        rec = self.replay(p.attempt_id, p.role, p.n, p.prompt_sha256) if self.replay else None
        if rec is None:
            p.state, p.error = "error", "test mode: no recorded call left for this role"
            raise NoRecordedResponse(f"test mode: no recorded {p.role} call left (attempt {p.attempt_id}, n {p.n})")
        p.sent = {"source": f"recorded {rec.get('attempt_id')}/{rec.get('role')}-{rec.get('n')}",
                  "recorded_status": rec.get("status")}
        if rec.get("prompt_sha256") != p.prompt_sha256:
            p.state = "error"
            p.error = (f"replay diverged: the prompt differs from recorded {rec.get('role')}-{rec.get('n')} "
                       f"(recorded {str(rec.get('prompt_sha256'))[:12]}, now {p.prompt_sha256[:12]})")
            raise NoRecordedResponse(p.error)
        status = rec.get("status")
        p.seconds, p.state = 0.0, "done"
        if status == "infra_error":
            p.error = f"recorded infra_error: {rec.get('error')}"[:500]
            raise http.InfraError(str(rec.get("error") or "recorded infrastructure error"), rec.get("http_status"),
                                  str(rec.get("error_body") or ""))
        if status == "client_error":
            p.error = f"recorded client_error: {rec.get('error')}"[:500]
            raise http.ClientError(str(rec.get("error") or "recorded client error"), rec.get("http_status"),
                                   str(rec.get("error_body") or ""))
        if status == "context_overflow":
            p.error = f"recorded context_overflow: {rec.get('error')}"[:500]
            raise ContextOverflowError(str(rec.get("error") or "recorded context overflow"),
                                       **(rec.get("context") or {}))
        text = rec.get("raw_response")
        if text is None:
            p.state, p.error = "error", f"recorded call has status {status} and no response"
            raise NoRecordedResponse(p.error)
        p.response, p.tokens_in, p.tokens_out = text, rec.get("tokens_in"), rec.get("tokens_out")
        return self._completion(text, p, backend="gate:recorded", rec=rec)

    def _wait(self, p: PendingCall) -> dict[str, Any]:
        with self._cv:
            while self._decision is None and not self._cancel:
                if self.mode == "auto":  # auto-send is on (or was switched on while this call waited)
                    return {"action": "live"}
                self._cv.wait(timeout=0.5)
            if self._cancel:
                return {"action": "cancel"}
            d, self._decision = self._decision, None
            return d

    @staticmethod
    def _edited(req: Any, seed: int, d: dict[str, Any]) -> tuple[Any, int]:
        upd: dict[str, Any] = {}
        if isinstance(d.get("system"), str):
            upd["system"] = d["system"]
        if isinstance(d.get("prompt"), str):
            upd["prompt"] = d["prompt"]
        params = d.get("params") or {}
        if params.get("temperature") not in (None, ""):
            upd["temperature"] = float(params["temperature"])
        if params.get("num_predict") not in (None, ""):
            upd["max_output_tokens"] = int(params["num_predict"])
        if params.get("num_ctx") not in (None, ""):
            upd["num_ctx"] = int(params["num_ctx"])
        new_seed = seed
        if params.get("seed") not in (None, ""):
            new_seed = int(params["seed"])
            upd["candidate"] = 0  # the backend sends seed + candidate; an explicit seed is sent as given
        return dataclasses.replace(req, **upd), new_seed

    def _save(self, p: PendingCall) -> None:
        self._save_dict(p.public())

    def _save_dict(self, d: dict[str, Any]) -> None:
        from repoforge.trace.redact import redact_obj

        clean, _ = redact_obj(d)
        tmp = self.dir / f"{d['id']}.json.tmp"
        tmp.write_text(json.dumps(clean, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8",
                       newline="\n")
        tmp.replace(self.dir / f"{d['id']}.json")
