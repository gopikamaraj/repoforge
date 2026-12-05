"""Debug from here: a new debug session that starts just before any step of any captured run.

The step's checkpoint names the checkpoint it started from (``from``); that state becomes the new session's
initial state, positioned at the step. What else the step needs comes from the checkpoint too:

* **an entry point's step** (``entry`` flow, step ``run``): the same command line, re-run **protected**: every
  workspace file it writes is put back afterwards, and its outputs are kept in the session's store, so the
  original run's files stay as they were.
* **a flow's step** (the spec-compiled pipeline, a local-flow attempt; top-level or nested in an entry): the flow's
  runtime is rebuilt from the checkpoint's ``runtime_opts``; output folders the state points at (evidence, drafts,
  work, contracts, tasks) are copied into the new session and the state's paths rewritten, so a re-run writes only
  inside the session. The spec is copied in (so it can be edited).

Model calls: ``gate_mode="recorded"`` answers each call from the original run's own captured calls (test mode;
what ``repoforge sessions verify`` uses); the default ``pause`` stops at each call as any debug session does.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from repoforge.stepper import codec
from repoforge.stepper.store import SessionStore, new_sid, sessions_root

REPO_ROOT = Path(__file__).resolve().parents[3]


def source_checkpoint(store: SessionStore, checkpoint: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """(the step's own manifest, the manifest of the state it started from)."""
    m = store.manifest(checkpoint)
    if m.get("step") is None:
        raise ValueError("pick a step's checkpoint, not a start snapshot")
    frm = m.get("from")
    if not frm:  # an older session (no ``from`` recorded): the previous checkpoint of the same flow and scope
        prev = [c for c in store.checkpoints() if c["n"] < m["n"] and c.get("flow") == m.get("flow")
                and c.get("scope") == m.get("scope")]
        if not prev:
            prev = [c for c in store.checkpoints() if c["name"] == "000-start"]
        frm = prev[-1]["name"]
    return {**m, "name": checkpoint}, {**store.manifest(frm), "name": frm}


def _rewrite(raw: Any, mapping: list[tuple[str, str]]) -> Any:
    text = json.dumps(raw, ensure_ascii=False)
    for a, b in mapping:
        text = text.replace(a, b)
    return json.loads(text)


def _forms(p: Path) -> list[str]:
    """The spellings of a folder a JSON state may contain (absolute, as given, forward and back slashes)."""
    import os

    out = []
    forms = {str(p), p.as_posix(), str(p.resolve()), p.resolve().as_posix()}
    try:  # a session created with a relative sessions root holds paths relative to the working folder
        rel = Path(os.path.relpath(p.resolve(), Path.cwd()))
        if not str(rel).startswith(".."):
            forms |= {str(rel), rel.as_posix()}
    except ValueError:  # another drive
        pass
    for x in forms:
        out += [x, x.replace("\\", "\\\\")]
    return sorted(set(out), key=len, reverse=True)


def _copy_referenced(raw: Any, src: Path, dst: Path) -> None:
    """Copy the paths under ``src`` that the state mentions (files or folders) to the same place under ``dst``."""
    text = json.dumps(raw, ensure_ascii=False).replace(chr(92) * 2, "/")
    seen: set[str] = set()
    for base in {src.as_posix(), src.resolve().as_posix()}:
        i = text.find(base)
        while i >= 0:
            k = i + len(base)
            while k < len(text) and text[k] != '"':
                k += 1
            rel = text[i + len(base):k].lstrip("/")
            top = rel.split("/")[0] if rel else ""
            if top and top not in seen:
                seen.add(top)
                s, d = src / top, dst / top
                if s.is_dir():
                    shutil.copytree(s, d, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".git"))
                elif s.is_file():
                    d.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(s, d)
            i = text.find(base, k)


def _start_opts(store: SessionStore, m: dict[str, Any]) -> dict[str, Any] | None:
    """A nested step's runtime options from its flow's ``<n>-<flow>.start`` snapshot (the latest one of the same
    flow and scope before the step): sessions recorded before step checkpoints carried them."""
    if not m.get("nested"):
        return None
    starts = [c for c in store.checkpoints() if c["n"] < m["n"] and c["name"].endswith(f"-{m.get('flow')}.start")
              and c.get("scope") == m.get("scope")]
    return starts[-1].get("runtime_opts") if starts else None


def created_files(tree: dict[str, Any] | None) -> list[str]:
    """The files the step created (they did not exist before it), still present after it: hidden during a re-run."""
    out: list[str] = []

    def walk(n: dict[str, Any]) -> None:
        for w in n.get("writes") or []:
            if w.get("created") and not w.get("deleted"):
                p = Path(w["path"])
                out.append(str(p if p.is_absolute() else REPO_ROOT / p))
        for e in n.get("events") or []:
            if isinstance(e, dict) and "events" in e and "kind" in e:
                walk(e)

    if tree:
        walk(tree)
    return sorted(set(out))


def _move_dir(src: Path, dst: Path) -> None:
    """Rename a folder just copied into the new session. On Windows a scanner or indexer may still hold a handle on
    the fresh copies (PermissionError): retry briefly, then copy and remove instead."""
    import time

    for i in range(6):
        try:
            src.rename(dst)
            return
        except PermissionError:
            time.sleep(0.25 * (i + 1))
    shutil.copytree(src, dst, dirs_exist_ok=True)
    shutil.rmtree(src, ignore_errors=True)


def recorded_reads(tree: dict[str, Any] | None) -> list[dict[str, str]]:
    """Every file the step read (path, sha), first read first: a protected re-run puts back the ones that have
    changed since, from the blob store (``Capture.put_inputs``)."""
    out: dict[str, str] = {}

    def walk(n: dict[str, Any]) -> None:
        for r in n.get("reads") or []:
            if r.get("sha") and not r.get("secret"):
                p = Path(r["path"])
                out.setdefault(str(p if p.is_absolute() else REPO_ROOT / p), r["sha"])
        for e in n.get("events") or []:
            if isinstance(e, dict) and "events" in e and "kind" in e:
                walk(e)

    if tree:
        walk(tree)
    return [{"path": k, "sha": v} for k, v in out.items()]


def _drop_created(tree: dict[str, Any] | None, mapping: list[tuple[str, str]], cdir: Path) -> None:
    """The copied folders hold what the original step created (it ran after the checkpoint): remove those copies from
    the new session, so the re-run starts from the files as they were before the step. Only inside the new session."""
    root = cdir.resolve()
    pairs = sorted({(a.replace("\\\\", "/").replace("\\", "/"), b) for a, b in mapping}, key=lambda m: -len(m[0]))
    for f in created_files(tree):
        f2 = Path(f).resolve().as_posix() if Path(f).exists() or Path(f).is_absolute() else Path(f).as_posix()
        for cand in {f2, Path(f).as_posix()}:
            hit = next(((a, b) for a, b in pairs if cand.startswith(a + "/")), None)
            if hit is None:
                continue
            q = Path(hit[1] + cand[len(hit[0]):]).resolve()
            if root in q.parents and q.is_file():
                q.unlink()
                d = q.parent
                while d != root and root in d.parents and d.is_dir() and not any(d.iterdir()):
                    d.rmdir()
                    d = d.parent
            break


def create(app: dict[str, Any], sid: str, checkpoint: str, *, gate_mode: str = "pause",
           skip_validation: bool = False) -> Any:
    """The new session (``repoforge.stepper.session.Session``), positioned at the checkpoint's step."""
    from repoforge.stepper import starts
    from repoforge.stepper.session import Session

    store = SessionStore(sid, app.get("root"))
    meta = store.meta()
    if not meta:
        raise ValueError("no such session")
    m, before = source_checkpoint(store, checkpoint)
    flow = m.get("flow") or meta["flow"]
    if flow not in starts.FLOWS:
        raise ValueError(f"no debugger flow for {flow!r}")
    child_sid = new_sid(flow)
    cdir = sessions_root(app.get("root")) / child_sid
    cdir.mkdir(parents=True, exist_ok=True)
    raw = {k: store.get_raw(h) for k, h in before["keys"].items()}
    ropts = dict(m.get("runtime_opts") or before.get("runtime_opts") or _start_opts(store, m) or {})
    options: dict[str, Any] = {"gate_mode": gate_mode, "skip_validation": skip_validation,
                               "recorded_session": sid, "from_here": {"sid": sid, "checkpoint": checkpoint,
                                                                      "from": before["name"]}}
    mapping: list[tuple[str, str]] = []
    if flow == "entry":
        tree = store.capture(checkpoint)
        options.update(entry=meta.get("entry"), protect=True, hide_created=created_files(tree),
                       restore_inputs=recorded_reads(tree))
    elif flow == "spec_compiled":
        ev = raw.get("ev")
        if isinstance(ev, dict) and ev.get("$path"):
            evp = Path(ev["$path"])
            new_ev = cdir / "evidence" / evp.name
            if evp.is_dir():
                shutil.copytree(evp, new_ev, dirs_exist_ok=True)
            mapping += [(f, new_ev.resolve().as_posix()) for f in _forms(evp)]
        raw["evidence_root"] = (cdir / "evidence").resolve().as_posix()
        old_contracts = raw.get("contracts_root")  # None: the pipeline's default, contracts/research-ir
        old_contracts = Path(old_contracts) if old_contracts else REPO_ROOT / "contracts" / "research-ir"
        raw["contracts_root"] = (cdir / "contracts").resolve().as_posix()
        mapping += [(f, (cdir / "contracts").resolve().as_posix()) for f in _forms(old_contracts)]
        argv = list(raw.get("argv") or [])
        if argv:  # the spec, copied in so the session can edit it
            spec = Path(argv[0]) if Path(argv[0]).is_absolute() else REPO_ROOT / argv[0]
            if spec.is_file():
                copy = cdir / "inputs" / spec.name
                copy.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(spec, copy)
                mapping += [(f, copy.resolve().as_posix()) for f in _forms(spec)]
                mapping += [(argv[0], copy.resolve().as_posix())]
    elif flow == "localflow":
        moves = []
        if ropts.get("drafts_run_dir"):
            moves.append((Path(ropts["drafts_run_dir"]), cdir / "drafts" / child_sid))
            ropts.setdefault("examples_root", str(Path(ropts["drafts_run_dir"]).parent))
        for key, sub in (("work", "work"), ("contracts_out", "contracts/generated"), ("tasks_out", "tasks"),
                         ("evidence", "validations")):
            if ropts.get(key):
                moves.append((Path(ropts[key]), cdir / sub))
        for src, dst in moves:
            if src.exists():
                _copy_referenced(raw, src, dst)
            mapping += [(f, dst.resolve().as_posix()) for f in _forms(src)]
        drafts = cdir / "drafts" / child_sid
        if ropts.get("drafts_run_dir") and Path(ropts["drafts_run_dir"]).is_dir():
            src = Path(ropts["drafts_run_dir"])
            for name in ("study.json",):
                if (src / name).is_file():
                    drafts.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(src / name, drafts / name)
        options.update({k: v for k, v in {
            "tuning": ropts.get("tuning"), "reference_best_of": ropts.get("reference_best_of"),
            "seed": ropts.get("seed"), "code_model": ropts.get("code_model"),
            "idea_candidates": ropts.get("idea_candidates"), "contract_roots": ropts.get("contract_roots"),
            "clone": ropts.get("clone"), "examples_root": ropts.get("examples_root"),
            "extra_existing_ids": ropts.get("existing_ids"), "validate": ropts.get("validate"),
            "model": ropts.get("model")}.items() if v is not None})
    if not m.get("nested") and meta.get("kind") != "run":
        # a debug session's own step: its output folders live in the session; copy them like fork does
        for sub in ("inputs", "drafts", "contracts", "evidence", "tasks", "work", "validations"):
            src = store.dir / sub
            if src.is_dir():
                shutil.copytree(src, cdir / sub, dirs_exist_ok=True)
        if (cdir / "drafts" / sid).is_dir():
            _move_dir(cdir / "drafts" / sid, cdir / "drafts" / child_sid)
        for a, b in ((store.dir / "drafts" / sid, cdir / "drafts" / child_sid), (store.dir, cdir)):
            mapping += [(f, b.resolve().as_posix()) for f in _forms(a)]
        keep = ("tuning", "reference_best_of", "seed", "code_model", "idea_candidates", "contract_roots", "clone",
                "examples_root", "extra_existing_ids", "validate", "model")
        options.update({k: v for k, v in (meta.get("options") or {}).items() if k in keep and k not in options})
    if flow != "entry":
        _drop_created(store.capture(checkpoint), mapping, cdir)
    raw = _rewrite(raw, mapping)
    state = {k: codec.decode(v) for k, v in raw.items()}
    options["rewrite"] = [[a, b] for a, b in mapping]
    sess = Session.create(app, flow, {"kind": "checkpoint", "sid": sid, "checkpoint": checkpoint,
                                      "entry": meta.get("entry"), "step": m["step"]},
                          options=options, parent={"sid": sid, "checkpoint": checkpoint, "relation": "debug from here"},
                          initial=state, position=m["step"], sid=child_sid)
    return sess
