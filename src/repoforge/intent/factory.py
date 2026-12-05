"""Stage 8: one command from a repository pin to validated packages, and its replay without a model.

``run`` does the stages in order and keeps what is finished, so it can be stopped (``--minutes``) and started again.
A replay writes the whole run elsewhere from the logged model answers; :func:`compare` checks it is byte-identical.
"""

from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path
from typing import Any

from repoforge.intent import model as M
from repoforge.irloop import common as K
from repoforge.irloop import funnel as F

STEPS = ("valid", "grounded", "novel", "distinct", "certified")
REPLAY_ROOT = ".repoforge/factory-replay"
LIVE_ROOT = "runs/factory"  # git-ignored: new runs never write into committed folders


def committed(run_id: str) -> bool:
    return (M.OUT / "runs" / run_id / "run.json").exists()


def run_dir(run_id: str, replay: bool = False) -> Path:
    if replay:
        return K.ROOT / REPLAY_ROOT / run_id
    return M.OUT / "runs" / run_id if committed(run_id) else K.ROOT / LIVE_ROOT / run_id


def packages_dir(repo: str, run_id: str, replay: bool = False) -> Path:
    if replay:
        return run_dir(run_id, True) / "packages"
    if committed(run_id):
        return K.ROOT / "examples" / "factory-run" / repo / run_id
    return run_dir(run_id) / "packages"


def _timed(run: Path, name: str, started: float) -> None:
    path = run / "stage-timings.json"
    have = K.read_json(path) if path.exists() else {}
    have[name] = round(have.get(name, 0) + time.monotonic() - started, 1)
    K.write(path, K.dumps(have))


def funnel(records: list[dict[str, Any]], portfolio: dict[str, Any] | None, code: dict[str, Any],
           build: dict[str, Any], model: dict[str, Any]) -> dict[str, Any]:
    counts = {"candidates": len(records), "spec": sum(bool(r.get("spec")) for r in records)}
    alive = [r for r in records if r.get("spec")]
    for step in STEPS:
        alive = [r for r in alive if r["steps"].get(step, {}).get("ok")
                 or r["steps"].get(step, {}).get("gating") is False]
        counts[step] = len(alive)
    chosen = (portfolio or {}).get("chosen") or []
    counts["chosen"] = len(chosen)
    counts["coded"] = sum(bool(c.get("produced")) for c in code.values())
    counts["distinct_code"] = sum(bool(c.get("distinct_code", {}).get("ok")) for c in code.values())
    counts["validated"] = sum(bool(b.get("accepted")) for b in build.values())
    certified = [r for r in records if r["steps"].get("certified", {}).get("ok")]
    cells = {f"{r['cell']['family']} x {r['cell']['interacting']}" for r in certified}
    counted = set(model["coverage"]["counted_cells"])
    families = {c.rsplit(" x ", 1)[0] for c in counted}
    distances = [r["steps"]["distinct"]["ir_distance_to_counted"] for r in certified]
    grounded = [r for r in records if r["steps"].get("grounded", {}).get("ok")]
    valid = [b for b in build.values() if b.get("accepted")]
    by_pid = {r["pid"]: r for r in records}
    return {"counts": counts,
            "certified_new_cells": sorted(cells - counted),
            "certified_new_families": sorted({c.rsplit(" x ", 1)[0] for c in cells} - families),
            "certified_mean_distance_to_counted": round(sum(distances) / len(distances), 3) if distances else None,
            "grounded_in_peer_evidence": [len(grounded), len(records)],
            "validated": [{"task": b["task"], "pid": b["pid"], "rung": code[b["pid"]]["rung"],
                           "cell": by_pid[b["pid"]].get("cell"),
                           "anchor": (by_pid[b["pid"]].get("idea") or {}).get("anchor")} for b in valid],
            "stops": {k: sum(1 for r in records if f"{r['stopped_at']}:{r['stop_reason']}" == k) for k in sorted(
                {f"{r['stopped_at']}:{r['stop_reason']}" for r in records if r["stopped_at"]})}}


def run(repo: str, ideas: int, run_id: str, *, replay: bool = False, source: str = "intent", build_k: int = 8,
        through: str = "build", minutes: float | None = None, log=print) -> dict[str, Any]:  # noqa: ANN001
    from repoforge.intent import build as B
    from repoforge.intent import code as C
    from repoforge.intent import portfolio as PF
    from repoforge.intent import precheck as PC
    from repoforge.intent import propose, sources
    from repoforge.ir.models import Feature
    from repoforge.stepper import capture

    if not replay and committed(run_id):
        raise SystemExit(f"{run_id} is a committed run (read only): rebuild it with --replay {run_id}, "
                         "or choose another --run-id")
    original, out = run_dir(run_id), run_dir(run_id, replay)
    packages = packages_dir(repo, run_id, replay)
    t_start = time.monotonic()
    deadline = None if minutes is None else t_start + minutes * 60
    settings = {"repo": repo, "ideas": ideas, "source": source, "build": build_k, "through": through}
    if not replay:  # keys that are absent in older runs keep their old behaviour when replayed
        settings["strength_gate"] = True
    if replay:
        if not (original / "run.json").exists():
            raise SystemExit(f"no run {run_id} to replay")
        settings = K.read_json(original / "run.json")
        repo, ideas, source = settings["repo"], settings["ideas"], settings["source"]
        build_k, through = settings["build"], settings["through"]
        if settings.get("no_model"):
            raise SystemExit("this run was made by v1.8.1's --no-model chooser, which v1.8.2 replaced: replay it there")
        last = out / "summary.json"
        if last.exists() and K.read_json(last)["complete"]:  # a finished replay is done again from nothing
            shutil.rmtree(out)
    elif (out / "run.json").exists() and K.read_json(out / "run.json") != settings:
        raise SystemExit(f"run {run_id} exists with other settings")
    K.write(out / "run.json", K.dumps(settings))
    out_of_time = lambda: deadline is not None and time.monotonic() > deadline  # noqa: E731

    # 1. repo model (deterministic; cached by hash)
    t = time.monotonic()
    with capture.substep("factory-stage", "1-repo-model", repo=repo):
        model = M.load(repo)
        K.write(out / "repo-model.sha256", K.sha(K.dumps(model)) + "\n")
    _timed(out, "repo_model", t)
    # 2-4. candidates and verification
    t = time.monotonic()
    if not (out / "intents.json").exists():
        shutil.rmtree(out / "intents", ignore_errors=True)
        with capture.substep("factory-stage", "2-4-propose-verify", source=source):
            if source == "intent":
                done = propose.run(repo, ideas, out, mode="replay" if replay else "live", log=log,
                                   log_dir=original / "log", stop=out_of_time)
            else:
                sources.run(repo, source, out, log=log)
                done = {}
        _timed(out, "propose_verify", t)
        if done.get("stopped"):  # started again, the logged answers are reused
            return {**settings, "complete": False, "note": f"stopped after {done['ideas']} ideas; run again"}
    records = K.read_json(out / "intents.json")
    env = F.Env(repo)
    # 5. portfolio
    with capture.substep("factory-stage", "5-portfolio"):
        portfolio = PF.select(model, records, build_k)
        K.write(out / "portfolio.json", K.dumps(portfolio))
    code: dict[str, Any] = {}
    build: dict[str, Any] = {}
    by_pid = {r["pid"]: r for r in records}
    complete = True
    if through == "build" and env.conf.get("renders_tests"):
        # 6. code, in portfolio order; the strict gate against the counted patches and earlier accepted ones
        seen: dict[str, Any] = {}
        for c in portfolio["chosen"]:
            pid = c["pid"]
            path = out / "code" / pid / "code.json"
            spec_path = out / by_pid[pid]["spec"]
            if path.exists():
                row = K.read_json(path)
                if row.get("distinct_code", {}).get("ok"):
                    C.distinct_code(env, (out / "code" / pid / "reference.diff").read_bytes().decode("utf-8"), seen)
            elif out_of_time():
                complete = False
                break
            else:
                from repoforge.ir import load_feature

                t = time.monotonic()
                from repoforge.irloop import llm

                # also on a resumed run, where the proposal stage that installs the log did not run
                llm.install(original / "log" if replay else out / "log", "replay" if replay else "live")
                with capture.substep("factory-stage", "6-code", candidate=pid):
                    f = load_feature(spec_path)
                    row = C.code_intent(env, f, spec_path, pid, out, "replay" if replay else "live")
                    if row["produced"]:
                        diff = (out / "code" / pid / "reference.diff").read_bytes().decode("utf-8")
                        row["distinct_code"] = C.distinct_code(env, diff, seen)
                    K.write(path, K.dumps(row))
                _timed(out, "code", t)
                log(f"code {pid}: {row['rung']} distinct={row.get('distinct_code', {}).get('ok')}", flush=True)
            code[pid] = row
        # 7. build and validate; the endpoint configuration leaves the process first
        for key in ("REPOFORGE_ENV_FILE", "P4_ENV_FILE"):
            os.environ.pop(key, None)
        for pid, row in code.items():
            if not (row.get("produced") and row.get("distinct_code", {}).get("ok")):
                continue
            path = out / "code" / pid / "build.json"
            if path.exists():
                build[pid] = K.read_json(path)
                continue
            if out_of_time():
                complete = False
                break
            t = time.monotonic()
            with capture.substep("factory-stage", "7-build-validate", candidate=pid):
                try:
                    build[pid] = B.build_intent(env, repo, by_pid[pid], row, out, packages, run_id,
                                                strength_gate=bool(settings.get("strength_gate")))
                except Exception as exc:  # noqa: BLE001  (recorded, never hidden: the intent is not validated)
                    build[pid] = {"pid": pid, "accepted": False, "stop": "build_error",
                                  "error": f"{type(exc).__name__}: {exc}"
                                  .replace(str(out), "<run>").replace(str(K.ROOT), "<root>")[:600]}
                    K.write(path, K.dumps(build[pid]))
            _timed(out, "build", t)
            log(f"build {pid}: {'ACCEPTED' if build[pid]['accepted'] else build[pid]['stop']}", flush=True)
    summary = {**settings, "complete": complete, **funnel(records, portfolio, code, build, model)}
    if not env.conf.get("renders_tests"):
        summary["note"] = "this adapter has no spec-to-test rendering or code placement: the run ends after Stage 5"
    K.write(out / "summary.json", K.dumps(summary))
    return summary


# --- replay check ------------------------------------------------------------------------------------------------

COMPARE = ("intents.json", "portfolio.json", "summary.json", "repo-model.sha256")


def _compared(root: Path) -> dict[str, str]:
    """The files a replay must reproduce: records, specs, patches, the code and build records. Logs, working folders,
    timings and Harbor's own evidence (it carries durations) are not part of the comparison."""
    out = {}
    for name in COMPARE:
        if (root / name).is_file():
            out[name] = K.sha((root / name).read_bytes())
    for sub in ("intents", "specs", "code"):
        for p in sorted((root / sub).rglob("*")):
            if p.is_file() and p.name != "timings.json":
                out[p.relative_to(root).as_posix()] = K.sha(p.read_bytes())
    return out


def compare(repo: str, run_id: str) -> dict[str, Any]:
    from repoforge.irloop import stages as ST

    a, b = _compared(run_dir(run_id)), _compared(run_dir(run_id, True))
    pa, pb = packages_dir(repo, run_id), packages_dir(repo, run_id, True)
    ta = ST.tree_digest(pa) if pa.is_dir() else {}
    tb = ST.tree_digest(pb) if pb.is_dir() else {}
    differs = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    packages = sorted(k for k in set(ta) | set(tb) if ta.get(k) != tb.get(k))
    return {"records_compared": len(a), "records_differ": differs, "package_files_compared": len(ta),
            "package_files_differ": packages, "identical": not differs and not packages and bool(a)}
