"""Read-only JSON API of the product pages (Code Factory, Research): routes under ``/api/p/``.

Every route reads committed files through ``sources.py``. Nothing here writes or runs a pipeline: the live run on
the "Run it" tab uses the existing ``debug/*`` session endpoints.
"""

from __future__ import annotations

import json
import re
import subprocess
from functools import lru_cache
from typing import Any

from repoforge.trace.redact import redact_text
from repoforge.ui import content, factory_data, mdparse, metrics
from repoforge.ui import sources as S

MAX_FILE = 400_000

# The research journey: each phase's report and the table that holds its targets.
PHASES = [
    {"id": "phase-0", "name": "Phase 0", "src": "docs/research/phase0/PHASE0_RESULTS.md", "table": r"^Gate table",
     "cols": ("Gate", "Result", "Verdict"), "target_col": "Target"},
    {"id": "phase-1", "name": "Phase 1", "src": "docs/research/phase1/PHASE1_RESULTS.md",
     "table": r"Verdict against the targets", "cols": ("Target", "Result", "Met?")},
    {"id": "phase-2", "name": "Phase 2", "src": "docs/research/phase2/PHASE2_RESULTS.md", "table": r"^Targets$",
     "cols": ("target", "result", "met?")},
    {"id": "phase-3", "name": "Phase 3", "src": "docs/research/phase3/PHASE3_RESULTS.md", "table": r"^Targets$",
     "cols": ("target", "result", None)},
    {"id": "phase-4", "name": "Phase 4", "src": "docs/research/phase4/PHASE4_RESULTS.md", "table": r"^Targets$",
     "cols": ("Target", "Result", "Met?")},
    {"id": "phase-5", "name": "Phase 5", "src": "research/phase5:docs/research/phase5/PHASE5_RESULTS.md",
     "table": r"^Targets$", "cols": ("Target", "Result", "Met")},
    {"id": "wave-1", "name": "Wave 1", "src": "research/wave1:docs/research/wave1/PROGRESS.md", "table": r"Stage status",
     "cols": ("stage", "notes", "status"), "stages": True},
]


def _met(text: str) -> str:
    t = (text or "").lower()
    if re.search(r"\b(no|missed|failed)\b", t):
        return "missed"
    if re.search(r"\b(yes|met|passed)\b", t):
        return "met"
    if re.search(r"\b(done)\b", t):
        return "done"
    if re.search(r"not started|running|ready|partial|skipped|blocked", t):
        return "open"
    return "reported"


def _threshold(target: str) -> float | None:
    """A share threshold in the target text: '≥ 60%', 'at least 70%', '≥80%'."""
    m = re.search(r"(?:≥|>=|at least)\s*(\d+(?:\.\d+)?)\s*%", target or "")
    return float(m.group(1)) / 100 if m else None


def journey(q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    out = []
    for ph in PHASES:
        text = S.read_text(ph["src"])
        item: dict[str, Any] = {"id": ph["id"], "name": ph["name"], "source": ph["src"], "targets": [],
                                "available": text is not None}
        if text is None:
            out.append(item)
            continue
        t = mdparse.table_under(text, ph["table"])
        for d in mdparse.as_dicts(t):
            a, b, c = ph["cols"]
            name = mdparse.plain(d.get(a, ""))
            result = mdparse.plain(d.get(b, ""))
            met_text = mdparse.plain(d.get(c, "")) if c else result
            target_text = mdparse.plain(d.get(ph.get("target_col") or a, ""))
            frac = mdparse.fraction(result[:32])  # only a fraction that leads the result is its value
            pct = mdparse.percent(result)
            item["targets"].append({
                "name": name, "target": target_text if ph.get("target_col") else None, "result": result,
                "met": _met(met_text) if not ph.get("stages") else _met(met_text),
                "value": None if ph.get("stages") else (frac[0] / frac[1]) if frac else
                (pct / 100 if pct is not None and pct <= 100 and len(re.findall(r"%", result)) == 1 else None),
                "fraction": list(frac) if frac else None, "threshold": _threshold(target_text or name)})
        h = re.search(r"^# (.+)$", text, re.M)
        item["title"] = mdparse.plain(h.group(1)) if h else ph["name"]
        out.append(item)
    return {"phases": out}


def judging(q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    src = "docs/hackathon/requirements.md"
    text = S.read_text(src) or ""
    sec = mdparse.section(text, r"^Judging")
    crit = []
    for m in re.finditer(r"^- \*\*(\d+)% ([^:*]+):\*\*\s*(.+)$", sec, re.M):
        cid = re.sub(r"[^a-z]+", "-", m.group(2).lower()).strip("-")
        crit.append({"id": cid, "weight": int(m.group(1)), "name": m.group(2).strip(), "quote": m.group(3).strip()})
    return {"criteria": crit, "source": src}


def doc(q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    """A Markdown file (or one section of it) as text, for the pages that render a report section."""
    src = str(q.get("src") or "")
    text = S.read_text(src)
    if text is None:
        raise FileNotFoundError("not in this repository")
    if q.get("section"):
        text = mdparse.section(text, str(q["section"]))
    return {"src": src, "text": redact_text(text[:MAX_FILE])[0]}


def file(q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    src = str(q.get("src") or "")
    b = S.read_bytes(src)
    if b is None:
        raise FileNotFoundError("not in this repository")
    if b"\x00" in b[:4096]:
        return {"src": src, "binary": True, "bytes": len(b)}
    text = b.decode("utf-8", errors="replace").replace("\r\n", "\n")
    return {"src": src, "text": redact_text(text[:MAX_FILE])[0], "cut": len(text) > MAX_FILE, "bytes": len(b)}


def content_all(q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    return content.load_all()


def metrics_all(q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    return {"metrics": metrics.compute()}


def tasks(q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    return factory_data.tasks()


def task(q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    return factory_data.task(str(q.get("id") or ""))


def flow(q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    return factory_data.flow()


def validation(q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    return factory_data.validation()


def variation(q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    return factory_data.variation()


# ---------------------------------------------------------------- the decision log (LLM-Modulo panel)

DEMO_LOG = "docs/research/phase4/evidence/05/model/E1-1b0e19f5.json"
DEMO_REPLAY = "docs/research/phase4/evidence/05/replay-e1e2.txt"
DEMO_DIFF = "docs/research/phase4/evidence/05/model/E1-1b0e19f5.diff"


def decision_log(q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    d = S.read_json(DEMO_LOG) or {}
    adv = ((((d.get("replay") or {}).get("complete") or {}).get("compile") or {}).get("advisor")) or {}
    row = d.get("row") or {}
    replay_line = None
    for ln in (S.read_text(DEMO_REPLAY) or "").split("\n"):
        if row.get("id") and row["id"] in ln:
            replay_line = ln.strip()
            break
    return {"source": DEMO_LOG, "item": row.get("id"), "ranker": adv.get("ranker"), "log": adv.get("log") or [],
            "winner": adv.get("winner"), "sites": adv.get("sites"), "candidates": adv.get("candidates"),
            "compiles": adv.get("compiles"), "questions": adv.get("questions"), "patch_sha256": adv.get("patch_sha256"),
            "replay": {"source": DEMO_REPLAY, "line": replay_line,
                       "identical": bool(replay_line and "byte-identical" in replay_line)},
            "diff": S.read_text(DEMO_DIFF), "diff_source": DEMO_DIFF,
            "upstream": (d.get("replay") or {}).get("commit"), "phase3": (row.get("baseline") or {}).get("rung")}


# ---------------------------------------------------------------- one pipeline example (How it works)

EXAMPLE = "max-uses"


def example(q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    """One real run of the spec-compiled pipeline, from committed evidence: spec, interpreter cases, tests, reference,
    mutants, instruction, Harbor."""
    feature = str(q.get("feature") or EXAMPLE)
    if not re.fullmatch(r"[a-z0-9\-]+", feature):
        raise ValueError("bad feature")
    pipe = factory_data.pipeline_for(feature, [None])
    cdir = f"contracts/research-ir/{feature}"
    from repoforge.stepper.starts import default_adapter

    t = factory_data.task(f"{default_adapter()}-{feature}")
    data = (pipe or {}).get("data") or {}
    return {"feature": feature, "pipeline": (pipe or {}).get("src"), "spec": t.get("spec"),
            "spec_excerpt": "\n".join((t.get("spec_text") or "").split("\n")[:60]),
            "cases": (t.get("cases") or {}).get("rows", [])[:12], "cases_how": (t.get("cases") or {}).get("how"),
            "tests": data.get("tests"), "docker": data.get("docker"), "holes": (data.get("reference") or {}).get("holes"),
            "determinism": (data.get("reference") or {}).get("determinism"),
            "mutants": [{k: m.get(k) for k in ("id", "kind", "node", "breaks", "compiled")} for m in data.get("mutants") or []],
            "kill_rate": data.get("mutant_kill_rate"), "instruction": t.get("instruction"),
            "instruction_source": f"{cdir}/instruction.md", "reference_diff": t.get("reference_diff"),
            "harbor": t.get("harbor"), "contract": f"{cdir}/contract.toml", "seconds": data.get("seconds")}


# ---------------------------------------------------------------- submission: fields, checklist, secrets

def _resolve(text: str, ms: dict[str, dict[str, Any]]) -> str:
    return content.METRIC.sub(lambda m: str((ms.get(m.group(1)) or {}).get("display") or "not measured yet"), text)


@lru_cache(maxsize=1)
def secrets_check() -> dict[str, Any]:
    from repoforge.ui.export import high_confidence

    """Tracked files scanned with the trace redaction patterns, and whether .env is ignored."""
    out = subprocess.run(["git", "-C", str(S.REPO), "ls-files", "-z"], capture_output=True, check=False).stdout
    files = [f for f in out.decode("utf-8", errors="replace").split("\0") if f]
    hits = []
    scanned = 0
    for f in files:
        p = S.REPO / f
        try:
            if not p.is_file() or p.stat().st_size > 2_000_000:
                continue
            b = p.read_bytes()
        except OSError:
            continue
        if b"\x00" in b[:4096]:
            continue
        scanned += 1
        found = high_confidence(b.decode("utf-8", errors="replace"))
        if found:
            fixture = f.startswith(("tests/", "docs/evidence/step1/")) or f.endswith(".env.example")
            hits.append({"path": f, "count": len(found), "fixture": fixture})
    env_tracked = [f for f in files if f.split("/")[-1] == ".env" or f.split("/")[-1].startswith(".env.")
                   and not f.endswith(".env.example")]
    ign = subprocess.run(["git", "-C", str(S.REPO), "check-ignore", "-q", ".env"], check=False).returncode == 0
    real = [h for h in hits if not h["fixture"]]
    return {"scanned": scanned, "hits": real, "fixtures": [h for h in hits if h["fixture"]], "env_tracked": env_tracked,
            "env_ignored": ign, "ok": not real and not env_tracked and ign,
            "how": "git ls-files; each text file under 2 MB checked for tunnel URLs, bearer tokens, key headers with a "
                   "literal value, known key prefixes (sk-, AIza, ghp_, xox) and .env-style assignments of "
                   "secret-named variables; hits in test fixtures are listed separately (fake values by design); "
                   ".env checked with git check-ignore"}


def submission(q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    cfg = content.load("submission.yaml") or {}
    ms = metrics.compute()
    links = cfg.get("links") or {}
    fields = []
    for f in cfg.get("fields") or []:
        raw = f.get("text") if f.get("text") is not None else (links.get(f.get("link")) or "")
        text = _resolve(str(raw).strip(), ms)
        fields.append({**f, "raw": raw, "resolved": text, "chars": len(text), "over": len(text) > int(f.get("limit") or 0)})
    checks = []
    for d in cfg.get("deliverables") or []:
        c = d.get("check") or {}
        ok, detail = False, []
        if c.get("kind") == "files":
            for p in c.get("paths") or []:
                there = (S.REPO / S.check_path(p)).exists()
                detail.append({"path": p, "ok": there})
            ok = all(x["ok"] for x in detail)
        elif c.get("kind") == "links":
            for k in c.get("fields") or []:
                detail.append({"link": k, "ok": bool(links.get(k))})
            ok = all(x["ok"] for x in detail)
        checks.append({**d, "ok": ok, "detail": detail})
    secrets = secrets_check() if q.get("secrets") == "1" else None
    return {"team": cfg.get("team"), "links": links, "fields": fields, "deliverables": checks,
            "technologies": cfg.get("technologies"), "reused": cfg.get("reused"), "secrets": secrets,
            "status": cfg.get("status")}


# ---------------------------------------------------------------- Run it: options, live matrix, recorded runs

_DOCKER: dict[str, Any] = {}


def docker_status() -> dict[str, Any]:
    """Whether Docker answers, and how many containers are running (busy: someone else's runs are on it).
    Cached for 15 seconds: the Run it page asks on every visit."""
    import time

    if _DOCKER and time.monotonic() - _DOCKER["at"] < 15:
        return _DOCKER["value"]
    v = _docker_status()
    _DOCKER.update(at=time.monotonic(), value=v)
    return v


def _docker_status() -> dict[str, Any]:
    try:
        info = subprocess.run(["docker", "info", "--format", "{{.ServerVersion}}"], capture_output=True, text=True,
                              timeout=8, check=False)
        if info.returncode != 0:
            return {"available": False, "running": 0, "busy": False, "why": "docker info failed"}
        ps = subprocess.run(["docker", "ps", "-q"], capture_output=True, text=True, timeout=8, check=False)
        n = len([x for x in ps.stdout.split() if x])
        return {"available": True, "running": n, "busy": n > 0, "version": info.stdout.strip()}
    except (OSError, subprocess.TimeoutExpired):
        return {"available": False, "running": 0, "busy": False, "why": "docker not found or not answering"}


def _flow_steps() -> list[dict[str, Any]]:
    from repoforge.stepper.flows.spec_compiled import STEPS

    return [{"id": st.id, "name": st.name, "canonical": st.canonical, "long": st.long, "harbor": st.harbor,
             "explain": st.explain} for st in STEPS]


# Who made each task's idea and spec, in the order the page lists them: the factory's own work first.
RUN_GROUPS = [  # v1.9 Stage 8: the page's own tasks first (never counted), then the prompt's four groups
    {"id": "made", "label": "Made live on this page (not counted)"},
    {"id": "factory", "label": "Factory (code)"},
    {"id": "local", "label": "Local model"},
    {"id": "cloud", "label": "Cloud model"},
    {"id": "claude", "label": "Claude Code session"},
]
SPEC_SETS = ("research-ir", "phase5", "specgen")   # the spec-compiled flow (the live run)
CLOUD_MODELS = ("Gemini", "claude-cli")


def _group_of(idea: str) -> str:
    if idea.startswith("code"):
        return "factory"
    if idea.startswith("model"):
        return "cloud" if any(m in idea for m in CLOUD_MODELS) else "local"
    return "claude"


def _generation(t: dict[str, Any]) -> dict[str, Any]:
    """A model-led task's drafting record (contract folder's generation.json): run id, attempt id, brief."""
    cdir = (t.get("contract") or "").rsplit("/", 1)[0]
    return S.read_json(f"{cdir}/generation.json") or {}


def _spec_entry(t: dict[str, Any], made: dict[str, Any]) -> dict[str, Any]:
    flow = "spec_compiled" if t["set"] in SPEC_SETS else (
        "localflow" if _generation(t).get("flow") == "local" else "drafting")
    detail = factory_data.task(t["id"])
    return {"id": t["id"], "feature": t["feature"], "set": t["set"], "ref": t.get("ref"), "flow": flow,
            "group": _group_of(made.get("idea") or ""), "counted": made.get("counted", True),
            "made_by": {k: made.get(k) for k in ("plan", "idea", "spec")},
            "spec": detail.get("spec") if flow == "spec_compiled" else None,
            "runnable": flow == "spec_compiled" and t.get("ref") is None and bool(detail.get("spec")),
            "cli": _flow_cli(flow, t, detail)}


def _primary_repo() -> str:
    """The first repository of docs/research/ir-loop/repos.json (the one the counted tasks and set B use)."""
    from repoforge.irloop import common as K

    return next(iter(K.read_json(K.RESEARCH / "repos.json")))


def _flow_cli(flow: str, t: dict[str, Any], detail: dict[str, Any]) -> list[str]:
    if flow == "spec_compiled":
        return detail.get("cli") or []
    g = _generation(t)
    replay = f"repoforge factory generate {'--flow local ' if flow == 'localflow' else ''}" \
             f"--replay-from drafts/{g.get('run_id')} --adapter {_primary_repo()} --clone workspace/{_primary_repo()}"
    return [f"# drafting run {g.get('run_id')}, attempt {g.get('attempt_id')}; replay it without a model:", replay,
            *[c for c in detail.get("cli") or [] if c.startswith("repoforge task ")]]


def _setb_entries(made: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for row in S.read_json(f"{factory_data.SET_B_DIR}/set.json") or []:
        m = made.get(row["id"]) or {}
        chooser = "--no-model" if row.get("chooser") == "heuristic" else "--chooser model"
        out.append({"id": row["id"], "feature": row["id"], "set": "set-b", "ref": None, "flow": "setb",
                    "group": _group_of(m.get("idea") or ""), "counted": False,
                    "made_by": {k: m.get(k) for k in ("plan", "idea", "spec")}, "spec": None, "runnable": False,
                    "cli": [f"# this task came from factory run {row.get('run')} (chooser: {row.get('chooser')}); "
                            "a new run of the same kind:",
                            f"repoforge factory run --repo {_primary_repo()} {chooser} --ideas 1 --run-id <id>"]})
    return out


def run_specs() -> list[dict[str, Any]]:
    """Every task the Run it page can show, grouped by who made its idea and spec (RUN_GROUPS order)."""
    made = {r["id"]: r for r in factory_data.flow()["tasks"]}
    specs = [_spec_entry(c, made.get(c["id"]) or {}) for c in factory_data.tasks()["tasks"]
             if c["set"] in (*SPEC_SETS, "generated")]
    specs += _setb_entries(made)
    order = [g["id"] for g in RUN_GROUPS]
    return sorted(specs, key=lambda s: order.index(s["group"]))   # stable: each group keeps the task order


def run_flows() -> dict[str, list[dict[str, Any]]]:
    from repoforge.stepper.flows.localflow import STEPS as LOCAL

    return {"spec_compiled": _flow_steps(), "drafting": [dict(s) for s in DRAFTING_STEPS],
            "localflow": [{"id": st.id, "name": st.name} for st in LOCAL], "setb": [dict(s) for s in SETB_STEPS]}


def made_entries() -> list[dict[str, Any]]:
    """v1.9 Stage 8: specs made on this page (block 1), each built and validated from block 2; never counted."""
    from repoforge.ui import create

    return [{"id": m["id"], "group": "made", "feature": m["task"], "set": "made on this page", "counted": False,
             "runnable": False, "made": m, "flow": "made", "made_by": {"idea": m["chooser"], "spec": "code"},
             "cli": [f"repoforge factory run --repo {m['repo']} --run-id {m['run_id']}  # validation: quick (default) or full"]}
            for m in create.made_runs()]


def run_options(q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    specs = ([] if q.get("static") else made_entries()) + run_specs()
    sessions: list[dict[str, Any]] = []
    root = ((ctx or {}).get("debug") or {}).get("root")
    if root and not q.get("static"):
        try:
            from repoforge.stepper.store import list_sessions

            for m in list_sessions(root)[:400]:
                if m.get("flow") == "spec_compiled":
                    st = m.get("start") or {}
                    sessions.append({"sid": m.get("sid"), "status": m.get("status"), "spec": st.get("spec"),
                                     "created": m.get("created"), "skip_validation": m.get("skip_validation")})
        except Exception:  # noqa: BLE001 - no sessions folder yet
            sessions = []
    return {"specs": specs, "groups": RUN_GROUPS, "flows": run_flows(), "steps": _flow_steps(), "sessions": sessions,
            "docker": {"available": False, "busy": False, "static": True} if q.get("static") else docker_status()}


def _junit_names(path: Any) -> dict[str, bool] | None:
    import xml.etree.ElementTree as ET

    try:
        root = ET.fromstring(path.read_bytes())
    except (OSError, ET.ParseError):
        return None
    return {tc.get("name") or "": not any(ch.tag in ("failure", "error", "skipped") for ch in tc) for tc in root.iter("testcase")}


def live(q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    """The kill matrix of a running session's Harbor validation, from the job folders written as each run ends."""
    import json as _json
    from pathlib import Path

    from repoforge.ui import debug_api

    s = debug_api._open(q, ctx)  # noqa: SLF001 - the same session opener the debug routes use
    view = s.view()
    pkg_dir = None
    wrong: list[dict[str, Any]] = []
    contract_dir = None
    for tl in view["timeline"]:
        mt = tl.get("metrics") or {}
        if mt.get("package_dir"):
            pkg_dir = Path(mt["package_dir"])
        if mt.get("contract_dir"):
            contract_dir = Path(mt["contract_dir"])
        if mt.get("wrong_patches"):
            wrong = [{"id": w} if isinstance(w, str) else w for w in mt["wrong_patches"]]
    if contract_dir and (contract_dir / "contract.toml").is_file():  # what each wrong patch breaks, from the contract
        import tomllib

        try:
            declared = tomllib.loads((contract_dir / "contract.toml").read_text(encoding="utf-8")).get("wrong_patches") or []
        except (OSError, tomllib.TOMLDecodeError):
            declared = []
        by_id = {w.get("id"): w for w in declared if isinstance(w, dict)}
        wrong = [{**w, "breaks": w.get("breaks") or (by_id.get(w.get("id")) or {}).get("breaks")} for w in wrong]
    out: dict[str, Any] = {"sid": view["sid"], "status": view["status"], "running_step": view.get("running_step"),
                           "package": pkg_dir.name if pkg_dir else None, "columns": [], "rows": [],
                           "source": {"kind": "live", "src": None}}
    if not pkg_dir or not pkg_dir.is_dir():
        return out
    ft = pkg_dir / "tests" / "feature_tests.txt"
    names = [x.strip().split("::")[-1] for x in ft.read_text(encoding="utf-8").split("\n") if x.strip()] if ft.is_file() else []
    guards: set[str] = set()
    bj = pkg_dir / "repoforge-build.json"
    if bj.is_file():
        cal = _json.loads(bj.read_text(encoding="utf-8")).get("calibration") or {}
        guards = {g.split("::")[-1] for g in cal.get("baseline_feature_passing") or []}
        br = cal.get("baseline_regression") or {}
        out["baseline"] = {"passed": br.get("passed"), "skipped_or_xfail": br.get("skipped_or_xfail"), "src": None}
    data_dir = Path(((ctx or {}).get("debug") or {}).get("data_dir") or ".repoforge")
    jobs = data_dir / "jobs" / pkg_dir.name
    vids = sorted(d for d in jobs.iterdir() if d.is_dir()) if jobs.is_dir() else []
    done: dict[str, dict[str, bool]] = {}
    if vids:
        for job in sorted(vids[-1].iterdir()):
            m = re.match(r"^(.+)-a(\d+)-[0-9a-f]{6}$", job.name)
            if not m or not job.is_dir():
                continue
            for trial in job.iterdir():
                f = trial / "verifier" / "feature-junit.xml"
                res = _junit_names(f) if f.is_file() else None
                if res is not None:
                    done[m.group(1)] = res
    for lab in ["oracle", "nop"] + [f"wrong-{w.get('id')}" for w in wrong] + ["oracle-repeat"]:
        wid = lab[len("wrong-"):] if lab.startswith("wrong-") else None
        cells = done.get(lab)
        col = {"id": lab, "label": {"oracle": "Reference", "nop": "No patch", "oracle-repeat": "Repeat"}.get(lab, wid),
               "kind": "wrong" if wid else lab, "pending": cells is None, "shipped": bool(wid),
               "breaks": next((w.get("breaks") for w in wrong if w.get("id") == wid), None), "cells": cells or {}}
        if wid and cells is not None:
            col["caught_by"] = [n for n in names if cells.get(n) is False]
            col["killed"] = bool(col["caught_by"])
        out["columns"].append(col)
    tf = pkg_dir / "tests" / "test_feature.py"
    tags = factory_data.rule_tags(tf.read_text(encoding="utf-8") if tf.is_file() else None)
    out["rows"] = [{"test": n, "group": "guard" if n in guards else "behaviour",
                    "rules": factory_data.tags_for(tags, n)} for n in names]
    out["source"]["src"] = vids[-1].as_posix() if vids else None
    return out


LEAN_SUMMARY = "lean/certificates/summary.json"


def _recorded_lean(t: dict[str, Any], d: dict[str, Any]) -> tuple[str, dict[str, Any], dict[str, Any] | None]:
    """The Lean step of a recorded run: (status, input, output). The pipeline run's own ``lean`` record when it has
    one; otherwise the task's entry in the committed certificate summary (the recorded pipeline run can predate the
    Lean step). Statuses follow the live step: failed certificates -> fail, outside the Lean model -> skip."""
    inp = {"spec": t.get("spec"), "tests": t.get("test_count")}
    lean = d.get("lean")
    if lean:
        status = lean.get("status")
        st = "fail" if lean.get("failed") or status == "error" else "skip" if status in ("uncertified", "skipped") else "pass"
        return st, inp, {**lean, "source": "pipeline.json (this run)"}
    entry = next((x for x in (S.read_json(LEAN_SUMMARY) or {}).get("tasks", []) if x.get("task") == t["feature"]), None)
    if not entry:
        return "skip", inp, {"status": "no certificate record for this task", "source": LEAN_SUMMARY}
    status = entry.get("status")
    failed = not (entry.get("axioms") or {}).get("all_checked", True)
    st = "fail" if failed else "skip" if status == "uncertified" else "pass"
    keep = ("status", "cases", "mutants", "crosscheck", "axioms", "laws", "reasons", "check_seconds", "module")
    return st, inp, {**{k: entry[k] for k in keep if k in entry},
                     "certificates": f"lean/certificates/{t['feature']}.json", "source": LEAN_SUMMARY}


# The direct drafting flow (Step 3, `factory generate`): one model call per role, code checks between them.
# Stage names are generation/pipeline.py's AttemptResult.stage values.
DRAFTING_STEPS = (
    {"id": "brief", "name": "Brief: code picks the grid cell and the constraints"},
    {"id": "spec", "name": "Spec: the model drafts the behaviour and rules"},
    {"id": "tests", "name": "Tests: the model drafts the feature tests"},
    {"id": "implement", "name": "Reference: the model drafts the implementation"},
    {"id": "local", "name": "Local runs: nop, reference and regression (code)"},
    {"id": "adversary", "name": "Wrong patches: the model drafts them, code checks each is caught"},
    {"id": "weak-tests", "name": "Weak tests: strengthen the tests if a wrong patch survives"},
    {"id": "contract", "name": "Contract (code)"},
    {"id": "build", "name": "task build (Harbor package)"},
    {"id": "validate", "name": "task validate (Harbor)"},
)
# Set B (`factory run --repo <repo>`): a chooser picks from code-made lists; code writes everything else.
SETB_STEPS = (
    {"id": "gap", "name": "Gap: a missing behaviour from the code-made list"},
    {"id": "rules", "name": "Attach point and rules"},
    {"id": "spec", "name": "Spec (IR), written by code"},
    {"id": "artefacts", "name": "Reference, tests, wrong patches, instruction (code)"},
    {"id": "lean", "name": "Lean certificates (test answers, wrong solutions)"},
    {"id": "build", "name": "task build (Harbor package)"},
    {"id": "validate", "name": "task validate (Harbor)"},
)


def _calls(calls: list[dict[str, Any]]) -> dict[str, Any] | None:
    """A step's model calls, summed: how many, which backends and models, time, tokens, cost."""
    if not calls:
        return None
    return {"calls": len(calls), "ok": sum(c.get("status") == "ok" for c in calls),
            "backends": sorted({str(c.get("backend")) for c in calls}),
            "models": sorted({str(c["model"]) for c in calls if c.get("model")}),
            "seconds": round(sum(c.get("seconds") or 0 for c in calls), 1),
            "tokens_in": sum(c.get("tokens_in") or 0 for c in calls),
            "tokens_out": sum(c.get("tokens_out") or 0 for c in calls),
            "cost_usd": round(sum(c.get("cost_usd") or 0 for c in calls), 4)}


def _attempt(t: dict[str, Any]) -> tuple[str, dict[str, Any], dict[str, Any]]:
    g = _generation(t)
    adir = f"drafts/{g.get('run_id')}/{g.get('attempt_id')}"
    return adir, g, S.read_json(f"{adir}/attempt.json") or {}


def _status_by_stage(order: list[str], final: str, verdict: str) -> dict[str, str]:
    """Steps up to the attempt's final stage passed; an accepted attempt passed them all."""
    if verdict == "ACCEPTED" or final not in order:
        return {s: "pass" if verdict == "ACCEPTED" else "pending" for s in order}
    i = order.index(final)
    return {s: "pass" if k < i else "fail" if k == i else "pending" for k, s in enumerate(order)}


def _recorded_drafting(t: dict[str, Any]) -> dict[str, Any]:
    adir, g, a = _attempt(t)
    secs = a.get("stage_seconds") or {}
    by_role: dict[str, list[dict[str, Any]]] = {}
    for c in a.get("calls") or []:
        by_role.setdefault(str(c.get("role")), []).append(c)
    st = _status_by_stage([s["id"] for s in DRAFTING_STEPS], str(a.get("stage")), str(a.get("verdict")))
    weak = a.get("weak_test_feedback") or []
    st["weak-tests"] = "pass" if weak else "skip"
    brief = a.get("brief") or g.get("brief") or {}
    hb = t.get("harbor") or {}
    rows = {
        "brief": ({"seed": brief.get("seed"), "existing_tasks": brief.get("existing_tasks")},
                  {"cell": brief.get("cell"), "constraints": brief.get("constraints"),
                   "tied_cells": brief.get("tied_cells"), "who": "code"}),
        "spec": ({"cell": brief.get("cell")}, {**(_calls(by_role.get("spec", [])) or {}),
                                               "repairs": (a.get("repairs") or {}).get("spec"),
                                               "new_public_names": g.get("new_public_names"),
                                               "touch_points": g.get("touch_points")}),
        "tests": ({"spec": "the drafted spec"}, {**(_calls(by_role.get("tests", [])) or {}),
                                                 "disputed_tests_removed": a.get("disputed_tests_removed")}),
        "implement": ({"spec": "the drafted spec", "tests": "the drafted tests"},
                      {**(_calls(by_role.get("implement", [])) or {}),
                       "repairs": (a.get("repairs") or {}).get("implement")}),
        "local": ({"package": "the drafted contract"},
                  {"runs": [{"label": r.get("label"), "passed": r.get("passed"),
                             "not_passed": len(r.get("not_passed") or []), "exit_code": r.get("exit_code")}
                            for r in a.get("local_runs") or []]}),
        "adversary": ({"tests": "the drafted tests"}, {**(_calls(by_role.get("adversary", [])) or {}),
                                                       "wrong_caught": a.get("wrong_caught"),
                                                       "wrong_drafted": a.get("wrong_drafted"),
                                                       "wrong_dropped": a.get("wrong_dropped")}),
        "weak-tests": ({}, {"feedback": weak} if weak else {"skipped": "every drafted wrong patch was caught"}),
        "contract": ({}, {"contract_dir": a.get("contract_dir"), "record": f"{adir}/attempt.json"}),
        "build": ({"contract_dir": a.get("contract_dir")}, {"package_dir": a.get("package_dir")}),
        "validate": ({"package": a.get("package_dir")},
                     {"drafting_run": {k: (a.get("validation") or {}).get(k) for k in ("verdict", "validation_id")},
                      "shipped_package": {k: hb.get(k) for k in ("verdict", "oracle", "nop", "wrong", "repeat",
                                                                 "source")} if hb else None}),
    }
    stage_secs = {"local": secs.get("local_runs")}
    steps = [{"id": s["id"], "status": st[s["id"]], "input": rows[s["id"]][0], "output": rows[s["id"]][1],
              "seconds": stage_secs.get(s["id"], secs.get(s["id"]))} for s in DRAFTING_STEPS]
    return {"id": t["id"], "recorded": True, "flow": "drafting", "pipeline": f"{adir}/attempt.json",
            "seconds": secs.get("total"), "steps": steps, "kill_matrix": t.get("kill_matrix"),
            "harbor_source": hb.get("source"), "cli": t.get("cli")}


def _recorded_localflow(t: dict[str, Any]) -> dict[str, Any]:
    from repoforge.stepper.flows.localflow import STEPS as LOCAL

    adir, g, a = _attempt(t)
    secs = a.get("stage_seconds") or {}
    ids = [st.id for st in LOCAL]
    by_step: dict[str, list[dict[str, Any]]] = {}
    for line in (S.read_text(f"{adir}/steps.jsonl") or "").splitlines():
        if line.strip():
            c = json.loads(line)
            k = str(c.get("step") or c.get("role") or "").split("-")[0]
            by_step.setdefault(k if k in ids else k[:1], []).append(c)
    tried = a.get("tried") or []
    ok = a.get("verdict") == "ACCEPTED"
    out: dict[str, Any] = {
        "brief": {"cell": (a.get("brief") or {}).get("cell"), "who": "code"},
        "B": {**(_calls(by_step.get("B", [])) or {}), "ideas_drafted": len(a.get("ideas") or [])},
        "idea": {"ideas_tried": [{"name": (x.get("idea") or {}).get("name"), "stopped_at": x.get("step") or None,
                                  "reason": (x.get("reason") or "")[:300] or None} for x in tried]},
        "next-idea": {"backup_ideas_used": max(len(tried) - 1, 0)},
        "G-validate": {k: (a.get("validation") or {}).get(k) for k in ("verdict", "validation_id",
                                                                        "total_wall_seconds")},
        "verdict": {"verdict": a.get("verdict"), "task": a.get("task_id"), "contract_dir": a.get("contract_dir"),
                    "package_dir": a.get("package_dir")},
    }
    steps = []
    for sid in ids:
        status = "pass" if ok else ("fail" if sid == a.get("stage") else "pending")
        if sid == "next-idea":
            status = "pass" if len(tried) > 1 else "skip"
        o = out.get(sid) or _calls(by_step.get(sid, []))
        steps.append({"id": sid, "status": status, "input": None, "output": o, "seconds": secs.get(sid)})
    hb = t.get("harbor") or {}
    return {"id": t["id"], "recorded": True, "flow": "localflow", "pipeline": f"{adir}/attempt.json",
            "seconds": secs.get("total"), "steps": steps, "kill_matrix": t.get("kill_matrix"),
            "harbor_source": hb.get("source"), "cli": t.get("cli")}


def _recorded_setb(task_id: str) -> dict[str, Any]:
    root = f"{factory_data.SET_B_DIR}/{task_id}"
    p = S.read_json(f"{root}/provenance.json") or {}
    d = p.get("decisions") or {}
    model = p.get("model")
    val_src = f"{root}/evidence/validation.json"
    val = S.read_json(val_src)
    harbor = factory_data._harbor_from_validation(val_src, val) if val else None  # noqa: SLF001
    lean = p.get("lean") or {}
    hv = (p.get("harbor") or {}).get("verdict")
    who = lambda k: factory_data._chose(d.get(k, "code"), model)  # noqa: E731, SLF001
    rows = [
        ("gap", "pass", {"source": p.get("source")}, {**(p.get("gap") or {}), "who": who("gap")}),
        ("rules", "pass", {"gap": (p.get("gap") or {}).get("name")},
         {"attach_point": p.get("attach_point"), "rules": p.get("rules"), "cell": p.get("cell"),
          "type_name": p.get("type_name"), "who": who("rules")}),
        ("spec", "pass", {"rules": p.get("rules")}, {"spec": f"{root}/contract/spec.ir.yaml", "who": who("specification")}),
        ("artefacts", "pass", {"spec": f"{root}/contract/spec.ir.yaml"},
         {"reference": f"{root}/contract/reference.diff", "tests": f"{root}/contract/test_feature.py",
          "instruction": f"{root}/contract/instruction.md", "wrong_solutions": p.get("wrong_solutions"),
          "who": {k: who(k) for k in ("names", "reference_code", "tests", "wrong_solutions")}}),
        ("lean", "fail" if lean.get("failed") else "pass" if lean.get("status") == "certified" else "skip",
         {"spec": f"{root}/contract/spec.ir.yaml"}, lean or None),
        ("build", "pass", {"contract": f"{root}/contract"},
         {"package": f"{root}/package", "package_sha256": p.get("package_sha256")}),
        ("validate", "pass" if hv == "ACCEPTED" else "fail" if hv else "skip", {"package": f"{root}/package"},
         {"verdict": hv, "runs": (p.get("harbor") or {}).get("runs"), "source": val_src}),
    ]
    return {"id": task_id, "recorded": True, "flow": "setb", "pipeline": f"{root}/provenance.json",
            "steps": [{"id": a, "status": b, "input": c, "output": e} for a, b, c, e in rows],
            "kill_matrix": None, "harbor": harbor, "harbor_source": val_src if val else None}


def recorded(q: dict[str, str], ctx: dict[str, Any]) -> dict[str, Any]:
    """A recorded run of one task, rebuilt from its committed evidence, in the flow that made it: the spec-compiled
    flow (pipeline.json, contract, Harbor report), the drafting flows (the drafts/ attempt record) or set B's factory
    run (provenance.json). Labelled "recorded" on the page."""
    tid = str(q.get("id") or "")
    if any(r.get("id") == tid for r in S.read_json(f"{factory_data.SET_B_DIR}/set.json") or []):
        return _recorded_setb(tid)
    t = factory_data.task(tid)
    if t["set"] == "generated":
        return _recorded_localflow(t) if _generation(t).get("flow") == "local" else _recorded_drafting(t)
    return _recorded_spec_compiled(t)


REBUILD_TRIES = ("docs/release/evidence/rebuild/try2", "docs/release/evidence/rebuild/try1")


def _release_rebuild_pipeline(feature: str) -> dict[str, Any] | None:
    """The release rebuild's pipeline.json (the latest try that has the task): used when no research run of the
    task is committed under docs/research, as for the specgen tasks."""
    for root in REBUILD_TRIES:
        src = f"{root}/{feature}/pipeline.json"
        data = S.read_json(src)
        if data:
            return {"src": src, "data": data}
    return None


def _recorded_spec_compiled(t: dict[str, Any]) -> dict[str, Any]:
    pipe = factory_data.pipeline_for(t["feature"], [t.get("ref")] if t.get("ref") else [None])
    if pipe is None and not t.get("ref"):
        pipe = _release_rebuild_pipeline(t["feature"])
    d = (pipe or {}).get("data") or {}
    ref = d.get("reference") or {}
    tests = d.get("tests") or {}
    hb = t.get("harbor") or {}
    steps = [
        ("spec", "pass", {"spec": t.get("spec")}, {"operations": len((t.get("spec_graph") or {}).get("nodes") or [])}),
        ("reference", "pass" if ref.get("produced") else "fail", {"feature": t["feature"]},
         {"holes": [{k: x.get(k) for k in ("hole", "rung", "value")} for x in ref.get("holes") or []],
          "determinism": ref.get("determinism"), "tries": ref.get("tries")}),
        ("cases", "pass", {"spec": t.get("spec")}, {"derived_cases": tests.get("derived_cases"), "public": tests.get("public")}),
        ("tests", "pass", {"cases": tests.get("derived_cases")}, tests or None),
        ("sanity", "pass", {"tests": t.get("test_count")},
         {k: v for k, v in (d.get("docker") or {}).items() if k in ("pin", "reference")}),
        ("mutants", "pass", {"spec": t.get("spec")},
         {"mutants": [{k: m.get(k) for k in ("id", "kind", "compiled")} for m in d.get("mutants") or []],
          "kill_rate": d.get("mutant_kill_rate")}),
        ("instruction", "pass", {"cases": tests.get("derived_cases")}, d.get("instruction")),
        ("certify", *_recorded_lean(t, d)),
        ("contract", "pass", {"feature": t["feature"]}, d.get("contract") or {"contract": t.get("contract")}),
        ("task-build", "pass" if hb else "skip", {"contract_dir": (t.get("contract") or "").rsplit("/", 1)[0]},
         {"package": t["id"]}),
        ("task-validate", ("pass" if (hb.get("verdict") or "").upper() == "ACCEPTED" else "fail") if hb else "skip",
         {"package": t["id"]}, {k: hb.get(k) for k in ("verdict", "oracle", "nop", "wrong", "repeat", "source")} if hb else None),
    ]
    return {"id": t["id"], "recorded": True, "flow": "spec_compiled", "pipeline": (pipe or {}).get("src"),
            "seconds": d.get("seconds"),
            "steps": [{"id": a, "status": b, "input": c, "output": e} for a, b, c, e in steps],
            "kill_matrix": t.get("kill_matrix"), "cli": t.get("cli"), "harbor_source": hb.get("source")}


GET_ROUTES = {
    "p/run-options": run_options, "p/live": live, "p/recorded": recorded,
    "p/content": content_all, "p/metrics": metrics_all, "p/tasks": tasks, "p/task": task, "p/flow": flow,
    "p/validation": validation, "p/variation": variation, "p/journey": journey, "p/judging": judging,
    "p/doc": doc, "p/file": file, "p/decision-log": decision_log, "p/example": example, "p/submission": submission,
}
