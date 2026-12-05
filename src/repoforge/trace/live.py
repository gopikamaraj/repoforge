"""Live tracing hooks used by the instrumented code. Every function returns at once when tracing is off.

* :func:`drafter_record`: called by ``repoforge.drafting.chain.Drafter`` right after it writes a call record, so
  every model call of every flow is traced with its full prompt and response (the record file is linked by hash).
* :func:`rounds`: called after the code rung's counterexample loop, to attach each round's verdict (accepted, tests
  failed, malformed, ...) to the call that produced it (matched by prompt hash).
* :func:`research`: an importer bound to the live run, so a pipeline or replay that has just written its record
  emits exactly the same step events a backfill would.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from repoforge import trace


def split_prompt(text: str) -> tuple[str | None, str]:
    m = re.match(r"\[system\]\n(.*?)\n\n\[user\]\n(.*)\Z", text, re.S)
    if m:
        return m.group(1), m.group(2).rstrip("\n")
    return None, text


def call_fields(rec: dict[str, Any], prompt_text: str | None) -> dict[str, Any]:
    """model_call fields from a ``repoforge-draft-call/1`` record and its prompt text."""
    system, user = split_prompt(prompt_text) if prompt_text is not None else (None, None)
    opts = rec.get("options") or {}
    meta = rec.get("meta") or {}
    status = rec.get("status")
    cap = None
    if meta.get("done_reason") is not None or rec.get("tokens_out") is not None:
        cap = meta.get("done_reason") == "length" or bool(
            opts.get("num_predict") and rec.get("tokens_out") and rec["tokens_out"] >= opts["num_predict"])
    reason = None
    if status in ("infra_error", "client_error", "context_overflow", "budget_refused"):
        reason = f"{status}: {rec.get('error') or ''}"[:500]
    elif status == "invalid_output":
        reason = f"output failed schema validation: {(rec.get('error') or '')[:400]}"
    params = {k: opts.get(k) for k in ("temperature", "seed", "num_ctx", "num_predict", "think", "format",
                                       "keep_alive") if k in opts}
    params.setdefault("temperature", rec.get("temperature"))
    params.setdefault("seed", rec.get("seed"))
    params["backend"] = rec.get("backend")
    if meta.get("server"):
        params["server"] = meta.get("server")
    secs = rec.get("seconds")
    return {"role": rec.get("role") or "?", "model": rec.get("model_reported") or rec.get("model_requested"),
            "system": system, "prompt": user, "response": rec.get("raw_response"), "params": params,
            "tokens_in": rec.get("tokens_in"), "tokens_out": rec.get("tokens_out"), "hit_output_cap": cap,
            "duration_ms": int(secs * 1000) if isinstance(secs, (int, float)) else None,
            "parse_ok": None if status in ("infra_error", "client_error") else status != "invalid_output",
            "status": status, "reason_text": reason, "t_start": rec.get("started_at"),
            "accepted": False if status not in (None, "ok") else None}


def drafter_record(record: dict[str, Any], prompt_text: str, path: Path) -> str | None:
    """Trace one drafter call (the record the drafter just wrote)."""
    if not trace.enabled():
        return None
    f = call_fields(record, prompt_text)
    f.pop("t_start")
    cid = trace.model_call(**f, record_path=Path(path).as_posix(),
                           prompt_template_sha=trace.template_sha(f["role"], f["system"], f["prompt"]))
    w = trace._current()
    if cid and w is not None:
        trace.artifact(Path(path), "json", original_path=Path(path).as_posix())
        w.__dict__.setdefault("prompt_calls", {}).setdefault(record.get("prompt_sha256"), []).append(cid)
    return cid


def update_call(call_id: str, **fields: Any) -> None:
    """Later knowledge about a call (the code's verdict on its answer); the index applies it over the call."""
    w = trace._current()
    if w is None or not call_id:
        return
    if fields.get("reason_text") and not fields.get("reason_code") and fields.get("accepted") is not True:
        from repoforge.trace.reasons import classify

        fields["reason_code"] = classify(fields["reason_text"])
    w.emit("model_call_update", call_id=call_id, **fields)


def calls_for_prompt(sha: str) -> list[str]:
    w = trace._current()
    return list((w.__dict__.get("prompt_calls") or {}).get(sha, [])) if w is not None else []


def rounds(prompt_sha256: list[str], log: list[dict[str, Any]], *, step: str = "code",
           substep: str = "model round", unit_id: str | None = None) -> None:
    """Attach each sent round's outcome to its call(s); one step event per round."""
    if not trace.enabled():
        return
    sent = [e for e in log if not str(e.get("outcome", "")).startswith("not sent")]
    cur = trace.current_step()
    step = cur.fields["step"] if cur is not None else step
    for sha, entry in zip(prompt_sha256, sent):
        ok = entry.get("outcome") == "accepted"
        why = None if ok else f"{entry.get('outcome')}: {entry.get('why') or entry.get('first_failure') or ''}"
        if entry.get("cut_at_output_cap"):
            why = "answer cut at the output cap; " + (why or "")
        for cid in calls_for_prompt(sha):
            update_call(cid, accepted=ok, reason_text=why, round=entry.get("round"), step=step,
                        substep=f"{substep} {entry.get('round')}", validator="oracle tests (code)")
        with trace.step(step, unit_id=unit_id, substep=f"{substep} {entry.get('round')}", rung="model",
                        round=entry.get("round")) as s:
            if not ok:
                s.fail(reason_text=why)
    for entry in log:
        if str(entry.get("outcome", "")).startswith("not sent"):
            with trace.step(step, unit_id=unit_id, substep=f"{substep} {entry.get('round')}", rung="code",
                            round=entry.get("round")) as s:
                s.skip(reason_text=entry["outcome"])


def research(root: Path, flow: str) -> Any:
    """A research importer writing into the current live run (None when tracing is off)."""
    if not trace.enabled():
        return None
    from repoforge.trace.importers.research import CallRegistry, ResearchRun

    w = trace._current()
    assert w is not None
    return ResearchRun(root, flow, root, None, CallRegistry(), w.run_id, [root], None, writer=w)


def link_rounds(imp: Any) -> None:
    """After a live research conversion: attach every registered round's verdict to the live call."""
    if imp is None:
        return
    for sha, targets in imp.reg.by_sha.items():
        ids = calls_for_prompt(sha)
        for cid, tgt in zip(ids, targets):
            entry = tgt.get("entry") or {}
            ok = entry.get("outcome") == "accepted"
            update_call(cid, unit_id=tgt["unit"], step=tgt["step"], substep=tgt["substep"], round=tgt["round"],
                        accepted=ok, reason_text=None if ok else f"{entry.get('outcome')}: "
                        f"{entry.get('why') or entry.get('first_failure') or ''}")
