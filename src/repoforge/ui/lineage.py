"""v2.0 (V20-D38): the lineage of a spec made on the page, gap -> operations -> spec -> Lean certificates -> Harbor
runs, read from the page-made run's own records and the active world version's mapping. Nothing here is recomputed
except on request: "Re-check in Lean" kernel-checks the stored certificate module again and writes the result next
to the build record (``code/<pid>/lean-recheck.json``); the stored manifest is never rewritten."""

from __future__ import annotations

import copy
import hashlib
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from repoforge.ui import runner as R

#: operations every spec carries (reading the sources, precedence, error text): not what answers a gap
PLUMBING = frozenset({"read_source", "resolve_precedence", "format_error", "activate"})


def _json(p: Path) -> Any:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _run(ident: str) -> tuple[dict[str, Any], Path, dict[str, Any]]:
    row = R.made_row(ident)  # checks the id's shape and that the run exists
    base = R.MADE_RUNS / row["made"]
    rec = _json(base / "candidates" / f"{row['pid']}.json") or {}
    return row, base, rec


def lean_dir(base: Path, pid: str) -> tuple[Path, str]:
    """The certificates the run kept last: the build's (checked against this run's Docker results) when it got that
    far, else the create step's (checked against the local test answers)."""
    final = base / "work" / pid / "build" / "lean-final"
    if (final / "manifest.json").is_file():
        return final, "build: certificates checked against this run's Docker results"
    return base / "work" / pid / "lean", "create: certificates checked before any Docker run"


def _gap_mapping(gap: dict[str, Any], repo: str) -> dict[str, Any] | None:
    from repoforge.ui import world_api as W  # noqa: PLC0415

    maps = W._json(W.WORLD / "mappings" / f"{repo}.json") or {}  # noqa: SLF001
    slug = str(gap.get("gap_id", "")).split(":")[1] if ":" in str(gap.get("gap_id", "")) else ""
    for m in maps.get("mappings", []):
        if m.get("name") == gap.get("name") or (slug and str(m.get("capability", "")).split(":")[-1] == slug):
            active = (W.WORLD / "ACTIVE").read_text(encoding="utf-8").strip() if (W.WORLD / "ACTIVE").is_file() else None
            return {"capability": m.get("capability"), "accepted": m.get("accepted"), "by": m.get("by"),
                    "operations": m.get("operations") or [], "rules": m.get("rules") or [], "missing": m.get("missing"),
                    "world_version": active}
    return None


def spec_operations(spec: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for o in spec.get("ops") or []:
        detail = {k: v for k, v in o.items() if k not in ("id", "op", "param", "after", "on_error")}
        out.append({"id": o.get("id"), "op": o.get("op"), "param": o.get("param"), "plumbing": o.get("op") in PLUMBING,
                    "detail": json.dumps(detail, sort_keys=True, default=str)[:160]})
    return out


def certificates(d: Path) -> dict[str, Any]:
    man = _json(d / "manifest.json")
    if man is None:
        return {"present": False}
    certs = man.get("certificates") or []
    kinds: dict[str, int] = {}
    for c in certs:
        kinds[c.get("kind", "?")] = kinds.get(c.get("kind", "?"), 0) + 1
    module = next(iter(sorted(d.glob("*.lean"))), None)
    return {"present": True, "module": module.name if module else None, "uncertified": man.get("uncertified"),
            "count": len(certs), "checked": sum(1 for c in certs if c.get("checked")), "by_kind": kinds,
            "rows": [{k: c.get(k) for k in ("id", "kind", "source", "test", "tactic", "checked", "axioms")} for c in certs],
            "module_sha256": hashlib.sha256(module.read_bytes()).hexdigest() if module else None}


def lineage(q: dict[str, str]) -> dict[str, Any]:
    row, base, rec = _run(str(q.get("id", "")))
    pid = row["pid"]
    spec_path = base / "specs" / f"{pid}.ir.yaml"
    spec_text = spec_path.read_text(encoding="utf-8") if spec_path.is_file() else ""
    spec = (yaml.safe_load(spec_text) or {}) if spec_text else {}
    ops = spec_operations(spec)
    gap = rec.get("gap") or {}
    mapping = _gap_mapping(gap, row["repo"])
    d, stage = lean_dir(base, pid)
    build = _json(base / "code" / pid / "build.json")
    harbor = (build or {}).get("harbor")
    answering = sorted({o["op"] for o in ops if not o["plumbing"]})
    return {
        "id": row["id"], "run_id": row["made"], "task": row["task"], "repo": row["repo"], "counted": False,
        "gap": {**gap, "mapping": mapping},
        "operations": {"answering": answering, "in_spec": ops,
                       "mapping_ops_in_spec": [k for k in (mapping or {}).get("operations", [])
                                               if k.split("(")[0] in answering]},
        "choice": {"chooser": rec.get("chooser"), "model": rec.get("model"), "attach_point": rec.get("target"),
                   "rules": rec.get("rules"), "type_name": rec.get("type_name")},
        "spec": {"path": f"docs/research/factory-set/runs/{row['made']}/specs/{pid}.ir.yaml",
                 "sha256": hashlib.sha256(spec_text.encode("utf-8")).hexdigest() if spec_text else None,
                 "text": spec_text},
        "lean": {"stage": stage, "at_create": rec.get("lean"), "at_build": (build or {}).get("lean"),
                 **certificates(d), "recheck": _json(base / "code" / pid / "lean-recheck.json")},
        "harbor": None if build is None else {
            "built": True, "validation": build.get("validation"), "accepted": build.get("accepted"),
            "stop": build.get("stop"), "error": build.get("error"),
            "verdict": (harbor or {}).get("verdict"), "runs": (harbor or {}).get("runs") or [],
            "reasons": (harbor or {}).get("reasons") or [], "sanity": build.get("sanity"),
            "wrong_in_package": build.get("wrong_in_package"), "package": build.get("package")},
    }


def recheck(body: dict[str, Any]) -> dict[str, Any]:
    """Kernel-check the stored certificate module again with this server's Lean. Per session it is rate-limited like
    the world engine's jobs; on the server it is one job: it is refused while a run (Build and validate) or a create
    job is active, and it holds the runner's job lock while it runs, so neither can start until it ends."""
    import os  # noqa: PLC0415

    from repoforge.lean import certify as LEAN  # noqa: PLC0415
    from repoforge.ui import create, world_api  # noqa: PLC0415

    sid = world_api._session(body)  # noqa: SLF001 - the server adds it; without one the call is refused
    world_api.rate_check(sid, "made/lean-recheck")
    row, base, _ = _run(str(body.get("id", "")))
    pid = row["pid"]
    d, stage = lean_dir(base, pid)
    stored = _json(d / "manifest.json")
    if stored is None:
        raise ValueError("this spec has no Lean certificates")
    if stored.get("module") is None:
        raise ValueError("uncertified: " + str(stored.get("uncertified") or "no module"))
    module_file = d / (str(stored["module"]).rsplit(".", 1)[-1] + ".lean")
    if not module_file.is_file():
        raise ValueError("the certificate module is missing")
    if LEAN.lake() is None:
        raise ValueError("Lean (lake) is not installed on this server")
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    with R.RunStore._lock:  # noqa: SLF001 - the same guard runner/start takes
        lk, cs = R.lock_state(), R.docker_containers()  # the re-check needs no Docker: a stopped daemon is not busy
        why = (f"a run is already in progress ({lk.get('run')}, started {lk.get('started')})" if lk
               else f"Docker is busy: {len(cs)} container(s) running" if cs else create.busy_reason())
        if why:
            return {"busy": True, "why": why}
        R.RUNS.mkdir(parents=True, exist_ok=True)
        try:
            fd = os.open(R.LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            return {"busy": True, "why": "another run holds the lock"}
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"run": f"lean-recheck {row['made']}", "pid": os.getpid(), "started": stamp}, f)
    try:
        t0 = time.monotonic()
        man = copy.deepcopy(stored)
        res = LEAN.kernel_check(module_file.read_text(encoding="utf-8"), module_file.stem, man)
        ver = LEAN._run([LEAN.lake(), "env", "lean", "--version"], timeout=120)  # noqa: SLF001
    finally:
        R.LOCK.unlink(missing_ok=True)
    was = {c["id"]: bool(c.get("checked")) for c in stored.get("certificates") or []}
    now = {c["id"]: bool(c.get("checked")) for c in man.get("certificates") or []}
    ok = "error" not in res and res.get("compiled") and not res.get("failed") and res.get("checked") == len(now) > 0
    out = {"status": "pass" if ok else "fail", "time": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "stage": stage, "module": module_file.name,
           "module_sha256": hashlib.sha256(module_file.read_bytes()).hexdigest(),
           "lean": (ver.stdout or "").strip().splitlines()[0][:120] if ver.returncode == 0 and ver.stdout else None,
           "certificates": res.get("certificates", len(now)), "checked": res.get("checked"),
           "failed": res.get("failed"), "errors": res.get("errors"), "banned": res.get("banned"),
           "error": res.get("error"), "seconds": round(time.monotonic() - t0),
           "agrees_with_record": was == now}
    (base / "code" / pid).mkdir(parents=True, exist_ok=True)
    (base / "code" / pid / "lean-recheck.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8",
                                                          newline="\n")
    return out


GET_ROUTES = {"made/lineage": lambda q, ctx: lineage(q)}
POST_ROUTES = {"made/lean-recheck": lambda body, ctx: recheck(body)}
