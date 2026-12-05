"""``repoforge sessions verify <sid>``: is every step of a run debuggable?

For each executed step (top-level or nested) of a captured session:

* **captured**: every field of the capture standard (docs/debugger/CAPTURE.md) is present: the state before and
  after by hash (every key stored), the capture tree (status, timings, inputs, outputs, files read and written by
  hash), every command with its exit code, duration and output, every model call with prompt, parameters and
  response or error, the session's environment, and the re-run recipe.
* **re-runnable**: "Debug from here" on the step's checkpoint, run that one step in test mode (model calls answered
  from this run's own captured calls; nothing is sent); it completes without an error.
* **reproducible**: the re-run's outputs (the state keys the step writes; the files it writes) hash the same as the
  original's. Model and Docker steps are judged by verdict (same status and reason) instead, and their byte
  comparison is reported beside it. Volatile fields (timings, ids, timestamps) are reported separately.

Docker steps are re-run only when Docker is free (``docker="auto"``: no running container) or when asked.
"""

from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path
from typing import Any

from repoforge.stepper.store import SessionStore

REPO_ROOT = Path(__file__).resolve().parents[3]

VOLATILE = {"seconds", "started", "started_at", "finished_at", "ended", "built_at", "created", "written", "at",
            "wall_s", "elapsed", "duration", "duration_s", "pid", "build_id", "run_id", "t0", "load_s",
            "image_build_seconds", "image_id", "env_image_id", "verifier_image_id", "logs", "trial_dir", "job_dir",
            "model_seconds", "tokens_in", "tokens_out"}


def walk(node: dict[str, Any]) -> Any:
    yield node
    for e in node.get("events") or []:
        if isinstance(e, dict) and "events" in e and "kind" in e:
            yield from walk(e)


def events(tree: dict[str, Any], kind: str) -> list[dict[str, Any]]:
    out = []
    for n in walk(tree):
        out += [e for e in n.get("events") or [] if isinstance(e, dict) and e.get("type") == kind]
    return out


def classify(tree: dict[str, Any] | None, step_model: bool) -> str:
    if tree is None:
        return "code"
    cmds = events(tree, "command")
    if any(Path(c["argv"][0]).name.lower().removesuffix(".exe") in ("docker", "harbor") or
           any("harbor" == Path(a).name.lower().removesuffix(".exe") for a in c["argv"][:3])
           for c in cmds if c.get("argv")):
        return "docker"
    if events(tree, "model_call") or step_model:
        return "model"
    return "code"


def captured(store: SessionStore, c: dict[str, Any], tree: dict[str, Any] | None,
             env: dict[str, Any] | None) -> list[str]:
    missing = []
    if tree is None:
        missing.append("capture tree")
    else:
        for k in ("status", "seconds", "started", "inputs", "outputs", "reads", "writes"):
            if tree.get(k) is None:
                missing.append(f"tree.{k}")
        for cmd in events(tree, "command"):
            if cmd.get("error"):
                continue
            for k in ("argv", "cwd", "exit_code", "seconds"):
                if cmd.get(k) is None:
                    missing.append(f"command {' '.join(cmd.get('argv', [])[:3])}: {k}")
            for stream in ("stdout", "stderr"):
                if cmd.get(f"{stream}_mode") == "pipe" and not cmd.get(stream) and cmd.get("exit_code") is not None:
                    missing.append(f"command {' '.join(cmd.get('argv', [])[:3])}: {stream}")
        for mc in events(tree, "model_call"):
            if not mc.get("prompt") or mc.get("params") is None:
                missing.append(f"model call {mc.get('role')}-{mc.get('n')}: prompt/params")
            if not mc.get("response") and not mc.get("error"):
                missing.append(f"model call {mc.get('role')}-{mc.get('n')}: response")
        for r in tree.get("reads") or []:
            if not r.get("sha") and not r.get("secret"):
                missing.append(f"read {r.get('path')}: hash")
    if not env or not env.get("environment"):
        missing.append("environment")
    if c.get("not_stored"):
        missing.append("state not stored: " + ", ".join(sorted(c["not_stored"])))
    frm = c.get("from")
    if not frm:
        missing.append("re-run recipe (no 'from' checkpoint)")
    else:
        try:
            b = store.manifest(frm)
            if b.get("not_stored"):
                missing.append("input state not stored: " + ", ".join(sorted(b["not_stored"])))
        except (OSError, ValueError):
            missing.append(f"from checkpoint {frm} missing")
    if not c.get("rerun"):
        missing.append("re-run recipe")
    return missing


def _norm(v: Any) -> Any:
    if isinstance(v, dict):
        return {k: _norm(x) for k, x in v.items() if k not in VOLATILE}
    if isinstance(v, list):
        return [_norm(x) for x in v]
    if isinstance(v, str):
        for pat, rep_ in _VOLATILE_TEXT[1:]:  # timings ("in 2.33s"), timestamps, session ids, temp-dir names
            v = pat.sub(rep_, v)
        return v
    return v


_VOLATILE_TEXT = [
    (re.compile(r'"(seconds|[a-z_]*_seconds|wall_s|started|started_at|finished_at|built_at|created|written|at)":'
                r'\s*("[^"]*"|[0-9.eE+-]+)'), r'"\1": <v>'),
    (re.compile(r"\b\d+(\.\d+)?\s?s\b"), "<t>s"),  # "in 2.33s", "786s"
    (re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(\.\d+)?(\+00:00|Z)?"), "<time>"),
    (re.compile(r"\d{8}T\d{6}Z-[A-Za-z0-9_.-]+?-[0-9a-f]{6}"), "<sid>"),
    (re.compile(r"(tmp|research-run-|research-replay-)[A-Za-z0-9_]{6,}"), r"\1<tmp>"),
]


def same_normalised(a: bytes | None, b: bytes | None, mapping: list[list[str]] | None = None) -> bool:
    """Equal once timings, timestamps, session ids and temp-dir names are masked (JSON: those keys dropped), and the
    re-run session's paths are written back as the original's (``mapping``, the "from here" path rewrite)."""
    if a is None or b is None:
        return False
    try:
        return _norm(json.loads(_repo_rel(_slashes(json.loads(a))))) == _norm(_unmap(json.loads(b), mapping or []))
    except (ValueError, UnicodeDecodeError):
        pass
    try:
        ta, tb = a.decode("utf-8"), b.decode("utf-8")
    except UnicodeDecodeError:
        return False
    ta, tb = ta.replace("\\", "/"), tb.replace("\\", "/")
    for x, y in sorted({(m[0].replace("\\", "/").replace("//", "/"), m[1].replace("\\", "/").replace("//", "/"))
                        for m in mapping or []}, key=lambda m: -len(m[1])):
        tb = tb.replace(y, x)
        if _rel(y):
            tb = re.sub(r'(?<![A-Za-z0-9_./:-])' + re.escape(_rel(y)), lambda _m, x=x: x, tb)
    ta, tb = _repo_rel(ta), _repo_rel(tb)
    for pat, rep_ in _VOLATILE_TEXT:
        ta, tb = pat.sub(rep_, ta), pat.sub(rep_, tb)
    return ta == tb


def _slashes(raw: Any) -> str:
    """The JSON text with Windows path separators written as forward slashes (a path is the same either way)."""
    return json.dumps(raw, ensure_ascii=False, sort_keys=True).replace("\\\\", "/")


def _abs(x: str) -> bool:
    return x.startswith("/") or (len(x) > 2 and x[1] == ":")


def _unmap(raw: Any, mapping: list[list[str]]) -> Any:
    """The new session's paths written back as the original's (the reverse of the "from here" path mapping), in
    the original's absolute spelling (see ``_absolute``)."""
    text = _slashes(raw)
    back: dict[str, str] = {}
    for a, b in mapping:
        a2, b2 = a.replace("\\", "/").replace("//", "/"), b.replace("\\", "/").replace("//", "/")
        for b3 in {b2, _rel(b2)} - {""}:  # the re-run may spell its own paths relative to the repository
            if b3 not in back or (_abs(a2) and not _abs(back[b3])) or (_abs(a2) and len(a2) > len(back[b3])):
                back[b3] = a2
    for b2, a2 in sorted(back.items(), key=lambda kv: -len(kv[0])):
        if _abs(b2):
            text = text.replace(b2, a2)
        else:  # a relative spelling: only where a path starts
            text = re.sub(r'(?<![A-Za-z0-9_./:-])' + re.escape(b2), lambda _m, a2=a2: a2, text)
    return json.loads(_repo_rel(text))


def _rel(p: str) -> str:
    """``p`` relative to the repository, if it is an absolute path inside it ("" otherwise)."""
    root = REPO_ROOT.as_posix() + "/"
    return p[len(root):] if p.startswith(root) else ""


def _repo_rel(text: str) -> str:
    """Paths inside the repository in one spelling, relative to it: a run may write either."""
    return text.replace(REPO_ROOT.as_posix() + "/", "")


def _absolute(raw: Any, store: SessionStore) -> Any:
    """The original's session paths in their absolute spelling (a session created with a relative sessions root
    stores paths relative to the working folder)."""
    import os

    text = _slashes(raw)
    absd = store.dir.resolve().as_posix()
    try:
        rel = Path(os.path.relpath(store.dir.resolve(), Path.cwd())).as_posix()
    except ValueError:
        return json.loads(_repo_rel(text))
    if not rel.startswith(".."):
        text = re.sub(r'(?<![A-Za-z0-9_./:-])' + re.escape(rel), lambda _m: absd, text)
    return json.loads(_repo_rel(text))


def compare(orig: SessionStore, oc: dict[str, Any], otree: dict[str, Any] | None, new: SessionStore,
            nc: dict[str, Any], ntree: dict[str, Any] | None, writes: list[str], mapping: list[list[str]]) -> dict[str, Any]:
    out: dict[str, Any] = {"state": {}, "files": {}}
    for k in writes:
        a, b = oc["keys"].get(k), nc["keys"].get(k)
        if a is None and b is None:
            continue
        same = a == b
        norm = same
        if not same and a and b:
            norm = _norm(_absolute(orig.get_raw(a), orig)) == _norm(_unmap(new.get_raw(b), mapping))
        out["state"][k] = "same" if same else ("same after volatile fields and paths" if norm else "differs")
    from repoforge.stepper.capture import Blobs

    blobs = Blobs(orig.root)
    VS = "same after volatile fields and paths"

    def h(x: Any) -> Any:
        return x["$blob"]["sha"] if isinstance(x, dict) and "$blob" in x else x

    def content(x: Any) -> bytes | None:
        if isinstance(x, dict) and "$blob" in x:
            return blobs.get(x["$blob"]["sha"])
        return None if x is None else json.dumps(x, sort_keys=True).encode()

    for k, v in ((otree or {}).get("outputs") or {}).items():  # captured outputs (e.g. stdout), by hash
        if isinstance(v, dict) and "$state" in v:
            continue
        nv = ((ntree or {}).get("outputs") or {}).get(k)
        out["state"][f"output:{k}"] = "same" if h(v) == h(nv) else (
            VS if same_normalised(content(v), content(nv)) else "differs")
    out["intermediate"] = sorted(w["path"] for w in (otree or {}).get("writes") or [] if w.get("deleted"))
    ow = {w["path"]: w for w in (otree or {}).get("writes") or [] if not w.get("deleted")}
    nw = {w["path"]: w for w in (ntree or {}).get("writes") or []}
    for p, w in ow.items():
        target = nw.get(p)
        if target is None:  # a flow re-run writes inside its session: follow the path mapping
            ap = str(Path(p) if Path(p).is_absolute() else orig.root.parent.parent / p)
            for a, b in mapping:
                if ap.replace("\\", "/").startswith(a.replace("\\", "/")):
                    q = Path(b + ap.replace("\\", "/")[len(a.replace("\\", "/")):])
                    if q.is_file():
                        import hashlib

                        target = {"sha": hashlib.sha256(q.read_bytes()).hexdigest()}
                    break
        if target is None:
            out["files"][p] = "not written by the re-run"
        elif w.get("sha") == target.get("sha"):
            out["files"][p] = "same"
        else:
            nb = blobs.get(target["sha"]) if target.get("sha") else None
            out["files"][p] = VS if same_normalised(blobs.get(w["sha"]) if w.get("sha") else None, nb,
                                                    mapping) else "differs"
    for p, v in list(out["files"].items()):  # a checksum sidecar of a file that differs only in volatile fields
        if v == "differs" and p.endswith(".sha256") and out["files"].get(p[:-len(".sha256")]) == VS:
            out["files"][p] = VS
    vals = list(out["state"].values()) + list(out["files"].values())
    out["same_bytes"] = all(v == "same" for v in vals)
    out["same_normalised"] = all(v in ("same", "same after volatile fields and paths") for v in vals)
    out["differs"] = sorted([f"state:{k}" for k, v in out["state"].items() if v not in ("same", VS)]
                            + [f"file:{k}" for k, v in out["files"].items() if v not in ("same", VS)])
    return out


def docker_free() -> bool:
    try:
        out = subprocess.run(["docker", "ps", "-q"], capture_output=True, text=True, timeout=30, check=False)
    except (OSError, subprocess.SubprocessError):
        return False
    return out.returncode == 0 and not out.stdout.strip()


def verify(app: dict[str, Any], sid: str, *, rerun: bool = True, docker: str = "auto", only: list[str] | None = None,
           timeout: float = 7200.0, log: Any = None) -> dict[str, Any]:
    from repoforge.stepper import fromhere, starts

    store = SessionStore(sid, app.get("root"))
    meta = store.meta()
    if not meta:
        raise ValueError("no such session")
    env = store.capture("session")
    rows = []
    cps = [c for c in store.checkpoints() if c.get("step") and not str(c["step"]).startswith("edit-")]
    stale = set(meta.get("stale") or [])
    dock_ok = docker == "yes" or (docker == "auto" and docker_free())
    for c in cps:
        if c["n"] in stale:
            continue
        if only and c["name"] not in only and c["step"] not in only:
            continue
        tree = store.capture(c["name"])
        flow_id = c.get("flow") or meta.get("flow")
        flow = starts.FLOWS.get(flow_id)
        step = next((s for s in flow.steps if s.id == c["step"]), None) if flow else None
        kind = classify(tree, bool(step and step.model))
        r: dict[str, Any] = {"checkpoint": c["name"], "flow": flow_id, "scope": c.get("scope"), "step": c["step"],
                             "kind": kind, "status": (c.get("result") or {}).get("status"),
                             "reason_code": (c.get("result") or {}).get("reason_code")}
        miss = captured(store, c, tree, env)
        r["captured"], r["missing"] = not miss, miss
        r["counts"] = {"reads": len((tree or {}).get("reads") or []), "writes": len((tree or {}).get("writes") or []),
                       "commands": len(events(tree, "command")) if tree else 0,
                       "model_calls": len(events(tree, "model_call")) if tree else 0,
                       "decisions": len(events(tree, "decision")) if tree else 0,
                       "substeps": sum(1 for _ in walk(tree)) - 1 if tree else 0}
        if not rerun:
            r["rerunnable"] = r["reproducible"] = "not checked"
        elif flow is None or step is None:
            r["rerunnable"], r["reproducible"] = "no", "n/a"
            r["why"] = f"no debugger flow for {flow_id!r}"
        elif kind == "docker" and not dock_ok:
            r["rerunnable"] = r["reproducible"] = "not checked (Docker busy or unavailable)"
        else:
            t0 = time.monotonic()
            try:
                sess = fromhere.create(app, sid, c["name"], gate_mode="recorded")
                r["rerun_session"] = sess.sid
                sess.start("step")
                sess.wait(timeout)
                new_cps = [x for x in sess._live_entries() if x.get("step") == c["step"]]
                if not new_cps:
                    raise RuntimeError(sess.message or "the step did not run")
                nc = new_cps[-1]
                res = nc.get("result") or {}
                err = res.get("error_trace")
                r["rerun_status"], r["rerun_reason"] = res.get("status"), res.get("reason_code")
                if err or res.get("status") in ("error", "cancelled"):
                    r["rerunnable"] = "no"
                    r["why"] = (res.get("reason_text") or "")[:600]
                else:
                    r["rerunnable"] = "yes"
                cmp = compare(store, c, tree, sess.store, nc, sess.store.capture(nc["name"]),
                              list(step.writes), (sess.meta.get("options") or {}).get("rewrite") or [])
                r["comparison"] = cmp
                same_verdict = (res.get("status"), res.get("reason_code")) == (r["status"], r["reason_code"])
                r["same_verdict"] = same_verdict
                if r["rerunnable"] != "yes":
                    r["reproducible"] = "n/a"
                elif kind == "code":
                    r["reproducible"] = "yes" if cmp["same_bytes"] else (
                        "yes (after volatile fields)" if cmp["same_normalised"] else "no")
                else:
                    r["reproducible"] = ("same verdict" if same_verdict else "different verdict") + (
                        ", same bytes" if cmp["same_bytes"] else "")
            except Exception as exc:  # noqa: BLE001 - reported per step
                r["rerunnable"], r["reproducible"] = "no", "n/a"
                r["why"] = f"{type(exc).__name__}: {exc}"[:600]
            r["rerun_seconds"] = round(time.monotonic() - t0, 1)
        rows.append(r)
        if log:
            log(r)
    report = _report(sid, meta, rows)
    saved = report
    prev = store.dir / "verify.json"
    if only and prev.is_file():  # some steps only: merged into the session's last full report
        try:
            old = json.loads(prev.read_text(encoding="utf-8")).get("steps") or []
        except ValueError:
            old = []
        mine = {r["checkpoint"] for r in rows}
        order = {c["name"]: i for i, c in enumerate(store.checkpoints())}
        merged = sorted([r for r in old if r.get("checkpoint") not in mine] + rows,
                        key=lambda r: order.get(r.get("checkpoint"), 1 << 30))
        saved = _report(sid, meta, merged)
    prev.write_text(json.dumps(saved, indent=1, default=str) + "\n", encoding="utf-8")
    return report


def _report(sid: str, meta: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    summary = {"steps": len(rows), "captured": sum(1 for r in rows if r["captured"]),
               "rerunnable": sum(1 for r in rows if r.get("rerunnable") == "yes"),
               "reproducible": sum(1 for r in rows if str(r.get("reproducible", "")).startswith(("yes", "same verdict"))),
               "not_checked": sum(1 for r in rows if str(r.get("rerunnable", "")).startswith("not checked"))}
    return {"sid": sid, "entry": meta.get("entry"), "flow": meta.get("flow"), "summary": summary, "steps": rows,
            "verified_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
