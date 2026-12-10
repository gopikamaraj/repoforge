"""Funnel steps after the static ones: ``code`` (the ladder, then the gate on the real reference) and ``build``
(Docker: tests at the pin and with the reference, wrong solutions, contract, two byte-identical builds, Harbor).

The human rung does not exist here: a candidate the ladder cannot code stops. ``code`` with ``model=False`` is the
no-model ladder (binding, search, advisor with the heuristic ranker). ``build`` never uses a model and never has the
endpoint configuration in its process.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from repoforge.irloop import common as K
from repoforge.irloop import funnel as F

CALL_BUDGET = 400
MIN_FREE_GB = 2.0  # the default; REPOFORGE_MIN_FREE_GB overrides it (see min_free_gb)


def _env_for_pipeline() -> None:
    os.environ.update({"ADVISOR_COMPILES": "40", "ADVISOR_MUTANT_RANKER": "heuristic", "ADVISOR_MUTANT_WRITER": "0",
                       "ADVISOR_STRICT": "1", "P4_CALLS": str(CALL_BUDGET), "RESEARCH_PIPELINE_SUBDIR": "run",
                       "REPOFORGE_CAPTURE": "0"})


def _state(rec: dict[str, Any], argv_tail: list[str]) -> tuple[Any, dict[str, Any], Path]:
    from repoforge.stepper.flows.spec_compiled import load_pipeline

    pipe = load_pipeline()
    work = F.base(rec["repo"], rec["source"]) / "work" / rec["pid"]
    st = {"argv": [str(K.ROOT / rec["spec"]), *argv_tail], "evidence_root": str(work / "pipeline"),
          "contracts_root": str(work / "contracts")}
    return pipe, st, work


# --- distinct on the real reference ------------------------------------------------------------------------------


def diff_elements(diff: str, conf: dict[str, Any]) -> tuple[set[str], set[str]]:
    """(functions touched, changed-line elements) of a patch against the pin."""
    from repoforge.packaging import variation as V
    from repoforge.specgen.run import _p2_d7

    d7 = _p2_d7()
    d7.CLONE = K.ROOT / conf["checkout"]
    lines = d7.line_elements(diff, conf["pin"])
    changed = d7._changed_lines(diff)
    functions: set[str] = set()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        old = {}
        for rel in changed:
            p = subprocess.run(["git", "-C", str(d7.CLONE), "show", f"{conf['pin']}:{rel}"], capture_output=True)
            old[rel] = p.stdout.decode("utf-8") if p.returncode == 0 else ""
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            if p.returncode == 0:
                (root / rel).write_bytes(p.stdout)
        (root / "patch.diff").write_text(diff, encoding="utf-8", newline="\n")
        subprocess.run(["git", "apply", "patch.diff"], cwd=root, check=True, capture_output=True)
        for rel, (removed, added) in changed.items():
            if not rel.endswith(".py"):
                functions.add(f"{rel}::<file>")
                continue
            for source, ls in ((old[rel], removed), ((root / rel).read_text(encoding="utf-8"), added)):
                spans = V._function_spans(source) if source else []
                functions |= {f"{rel}::{V._enclosing(spans, n)}" for n in ls}
    return functions, lines


def counted_elements(env: F.Env) -> dict[str, tuple[set[str], set[str]]]:
    cache = K.ROOT / ".repoforge" / f"irloop-counted-elements-{env.repo}.json"
    if cache.is_file():
        return {k: (set(a), set(b)) for k, (a, b) in json.loads(cache.read_text(encoding="utf-8")).items()}
    out = {}
    for r in K.read_json("tasks/set.json"):
        if r.get("counted"):
            patch = K.ROOT / r["contract"] / "reference.diff"
            out[r["task"]] = diff_elements(patch.read_bytes().decode("utf-8").replace("\r\n", "\n"), env.conf)
    K.write(cache, K.dumps({k: [sorted(a), sorted(b)] for k, (a, b) in out.items()}))
    return out


def check_distinct_code(env: F.Env, rec: dict[str, Any], diff: str) -> bool:
    from repoforge.packaging.variation import jaccard

    fns, lines = diff_elements(diff, env.conf)
    others = dict(counted_elements(env))
    for p in sorted((F.base(rec["repo"], rec["source"]) / "records").glob("*.json")):
        o = json.loads(p.read_text(encoding="utf-8"))
        if o["pid"] < rec["pid"] and o["steps"].get("distinct_code", {}).get("ok"):
            others["candidate:" + o["pid"]] = (set(o["steps"]["distinct_code"]["functions"]),
                                               set(o["steps"]["distinct_code"]["line_elements"]))
    f_worst = max(((jaccard(fns, a), n) for n, (a, _) in others.items()), default=(0.0, ""))
    l_worst = max(((jaccard(lines, b), n) for n, (_, b) in others.items()), default=(0.0, ""))
    ok = max(f_worst[0], l_worst[0]) < F.SITE_T
    return F.step(rec, "distinct_code", ok, None if ok else "code_sites_duplicate",
                  function_level=[round(f_worst[0], 3), f_worst[1]], changed_line=[round(l_worst[0], 3), l_worst[1]],
                  functions=sorted(fns), line_elements=sorted(lines))


# --- the code ladder ----------------------------------------------------------------------------------------------


def code(repo: str, source: str, use_model: bool, minutes: float = 600.0, limit: int | None = None) -> None:
    from repoforge.irloop import llm

    env = F.Env(repo)
    _env_for_pipeline()
    logs = F.base(repo, source) / "model-log"
    if use_model:
        llm.install(logs, "live")
        os.environ["ADVISOR_CALLS_LOG"] = str(logs / "advisor-calls.jsonl")
        os.environ["P4_ENV_FILE"] = os.environ.get("REPOFORGE_ENV_FILE", "")
    t0, done = time.monotonic(), 0
    for rec in F.survivors(repo, source, "certified"):
        if "code" in rec["steps"]:
            continue
        if time.monotonic() - t0 > minutes * 60 or (limit is not None and done >= limit):
            break
        done += 1
        pipe, st, work = _state(rec, ["--advisor", "model" if use_model else "heuristic"])
        model = None
        if use_model:
            from repoforge.synth.model import LocalModel

            model = LocalModel.from_env_file(llm.env_file(), K.ROOT / "workspace" / "irloop-drafts",
                                             logs / "writer-calls.jsonl", budget=CALL_BUDGET,
                                             lock=K.ROOT / "workspace" / "irloop-model.lock")
        started = time.monotonic()
        try:
            pipe.s_spec(st, model)
            pipe.s_reference(st, model)
            ref = st["ref"]
        except Exception as exc:  # noqa: BLE001
            from repoforge.irloop.llm import EndpointDown

            if isinstance(exc, EndpointDown):
                raise
            F.step(rec, "code", False, "ladder_error", error=f"{type(exc).__name__}: {exc}"[:600],
                   seconds=round(time.monotonic() - started))
            F.save(repo, source, rec)
            print(rec["pid"], "code: ladder_error", type(exc).__name__, flush=True)
            continue
        info = {"rung": ref.rung, "tried": ref.tried, "seconds": round(time.monotonic() - started),
                "determinism": ref.determinism, "holes": ref.holes, "unresolved": ref.unresolved,
                "writer": None if ref.llm is None else {k: ref.llm.get(k) for k in (
                    "rounds", "calls", "accepted", "stopped", "tokens_in", "tokens_out", "prompt_sha256")},
                "advisor": None if ref.advisor is None else {k: ref.advisor.get(k) for k in (
                    "ranker", "accepted", "stopped", "compiles", "questions", "invalid", "cap_hits", "calls")}}
        ok = F.step(rec, "code", ref.patch is not None, None if ref.patch is not None else "ladder_exhausted", **info)
        if ok:
            K.write(work / "reference.diff", ref.patch)
            check_distinct_code(env, rec, ref.patch)
        F.save(repo, source, rec)
        print(rec["pid"], "code:", ref.rung if ok else "unresolved", info["seconds"], "s", rec["stop_reason"] or "",
              flush=True)


# --- build and validate -------------------------------------------------------------------------------------------


def free_gb() -> float:
    """Free RAM in GB. Windows: the OS's free physical memory; Linux: ``MemAvailable`` (the demo VM; PowerShell is
    not there, which broke every page-made build on the VM until 10 Dec 2026)."""
    if sys.platform != "win32":
        return _meminfo_available_gb(Path("/proc/meminfo"))
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          "(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory"], capture_output=True, text=True)
    return int(out.stdout.strip()) / 1024 / 1024


def _meminfo_available_gb(meminfo: Path) -> float:
    for line in meminfo.read_text(encoding="ascii").splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / 1024 / 1024  # kB
    return float(os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")) / 2**30


def containers() -> list[str]:
    return subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True,
                          check=True).stdout.split()


def min_free_gb() -> float:
    """Free RAM a Docker job waits for: 2 GB, or ``REPOFORGE_MIN_FREE_GB``."""
    try:
        return float(os.environ.get("REPOFORGE_MIN_FREE_GB", "2"))
    except ValueError:
        return 2.0


def docker_jobs() -> int:
    """How many Docker jobs may run at once on this machine: 1, or ``REPOFORGE_DOCKER_JOBS`` (v1.9, V19-D22: the
    owner allowed 2 while free RAM stays above 3 GB). Each process still runs one job at a time."""
    try:
        return max(1, int(os.environ.get("REPOFORGE_DOCKER_JOBS", "1")))
    except ValueError:
        return 1


def wait_for_docker(log: Path, max_wait_s: int = 6 * 3600) -> None:
    """Before a Docker job: no container running that is not ours (this process runs one job at a time, so any
    container is foreign; with ``REPOFORGE_DOCKER_JOBS`` = n, fewer than n), and at least 2 GB free
    (``REPOFORGE_MIN_FREE_GB`` changes it)."""
    waited = 0
    while True:
        running, free = containers(), free_gb()
        if len(running) < docker_jobs() and free >= min_free_gb():
            return
        line = f"{time.strftime('%d %H:%M')} waiting: {len(running)} container(s) {running[:4]}, {free:.1f} GB free"
        print(line, flush=True)
        with log.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
        if waited >= max_wait_s:
            raise RuntimeError("Docker was not free in time")
        pause = 300 if running else 60  # others' containers: 5 minutes; only memory: look again sooner
        time.sleep(pause)
        waited += pause


def tree_digest(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): K.sha(p.read_bytes()) for p in sorted(root.rglob("*"))
            if p.is_file() and p.name != "repoforge-build.json"}


class _Named:
    model = "gemma4:31b"  # only the name, for the contract's provenance lines


def build(repo: str, source: str, pid: str) -> dict[str, Any]:
    from repoforge.packaging.builder import build_package
    from repoforge.packaging.validate import validate_package
    from repoforge.synth.compile import CompileResult

    if os.environ.get("REPOFORGE_ENV_FILE"):
        raise SystemExit("build runs without the model: unset REPOFORGE_ENV_FILE")
    _env_for_pipeline()
    rec = F.load_record(repo, source, pid)
    if rec is None or not rec["steps"].get("distinct_code", {}).get("ok") or rec.get("stopped_at"):
        raise SystemExit(f"{pid} is not waiting to be built")
    conf = K.repo_conf(repo)
    pipe, st, work = _state(rec, ["--advisor", "heuristic"])
    log = K.RESEARCH / "evidence" / "docker-waits.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    c = rec["steps"]["code"]
    used_model = c["rung"] == "llm"
    detail: dict[str, Any] = {}
    t0 = time.monotonic()

    def stop(reason: str) -> dict[str, Any]:
        F.step(rec, "built", False, reason, seconds=round(time.monotonic() - t0), **detail)
        F.save(repo, source, rec)
        print(pid, "built: no,", reason, flush=True)
        return rec

    wait_for_docker(log)
    pipe.s_spec(st, None)
    ref = CompileResult(feature_id=st["feature"].id, rung=c["rung"], holes=c["holes"], unresolved=c["unresolved"],
                        patch=(work / "reference.diff").read_bytes().decode("utf-8"))
    if used_model:
        ref.llm = c["writer"]
    st["ref"] = ref
    st["record"]["reference"] = {"produced": True, "rung": c["rung"], "determinism": ref.determinism}
    pipe.s_cases(st)
    pipe.s_tests(st)
    pipe.s_sanity(st)
    d = st["record"]["docker"]
    detail["sanity"] = {"pin": d["pin"], "reference": d["reference"], "reference_failing": d["reference_failing"][:8]}
    if d["reference_failing"]:
        return stop("reference_fails_tests_in_docker")
    wait_for_docker(log)
    pipe.s_mutants(st, None)
    detail["mutants"] = st["record"]["mutant_kill_rate"]
    pipe.s_instruction(st)
    if st["leaks"]:
        detail["leaks"] = st["leaks"][:3]
        return stop("instruction_leak")
    from repoforge.lean import certify as C

    kept = st.get("kept") or []
    lr = C.certify_into(st["feature"].id, Path(st["spec"]), st["tests"], [m["id"] for m in kept],
                        {m["id"]: sorted(m.get("failing") or []) for m in kept}, work / "lean-final",
                        killing_source="this run's Docker runs")
    detail["lean_final"] = {k: lr.get(k) for k in ("status", "certificates", "checked", "failed",
                                                    "crosscheck_mismatches")}
    st["make_contract"] = True
    if pipe.s_contract(st, _Named() if used_model else None) != 0:
        return stop("fewer_than_2_killed_wrong_solutions")
    cdir = Path(st["contract_dir"])
    data = K.ROOT / ".repoforge"
    out = K.ROOT / ".repoforge" / "irloop-tasks" / repo / source
    clone = K.ROOT / conf["full_clone"]
    digests = []
    for i in (1, 2):
        wait_for_docker(log)
        built = build_package(cdir, out / f"{pid}-build{i}", data, clone=clone)
        digests.append(tree_digest(built.package_dir))
        package = built.package_dir
    detail["build_twice_identical"] = digests[0] == digests[1]
    detail["package_files"] = len(digests[0])
    if digests[0] != digests[1]:
        detail["differs"] = sorted(k for k in set(digests[0]) | set(digests[1]) if digests[0].get(k) != digests[1].get(k))
        return stop("two_builds_differ")
    wait_for_docker(log)
    ev = K.ROOT / ".repoforge" / "irloop-validation" / repo / source / pid
    report = validate_package(package, ev, data)
    detail["validation"] = {"verdict": report["verdict"], "reasons": report["reasons"][:6],
                            "validation_id": report["validation_id"], "seconds": report["total_wall_seconds"],
                            "runs": [{"label": x["label"], "reward": x["reward"].get("reward")} for x in report["runs"]]}
    keep = K.RESEARCH / "evidence" / "validation" / source / pid
    keep.mkdir(parents=True, exist_ok=True)
    for p in Path(report["evidence_dir"]).iterdir():
        if p.is_file() and p.suffix in (".md", ".json"):
            shutil.copyfile(p, keep / p.name)
    if report["verdict"] != "ACCEPTED":
        return stop("harbor_not_accepted")
    F.step(rec, "built", True, seconds=round(time.monotonic() - t0), **detail)
    F.save(repo, source, rec)
    dest = K.ACCEPTED / repo / st["feature"].id
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(package, dest / "package")
    shutil.copytree(cdir, dest / "contract")
    K.write(dest / "ir-loop.json", K.dumps({
        "counted": False, "source": source, "candidate": pid, "rung": c["rung"], "cell": rec["cell"],
        "gap_ids": rec["real_gap_ids"], "peer_evidence": rec["peer_evidence"], "scenario": rec["note"].get("scenario"),
        "lean": detail["lean_final"], "harbor": detail["validation"]}))
    print(pid, "built: ACCEPTED", flush=True)
    return rec
