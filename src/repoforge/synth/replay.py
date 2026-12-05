"""Commit replay: a mechanical encodability check for an IR spec written for a real commit of the target repository (Phase 1).

For a commit ``C`` with parent ``P`` and a spec ``S`` written for ``C``'s behaviour change:

1. **Faithful.** Tests generated from ``S`` (the Stage 5 generator) run against the target library at ``C`` and at ``P``.
   All must pass at ``C``; at least one *behaviour* test (not a guard) must fail at ``P``.
2. **Complete.** ``S`` is compiled through the repository's bindings onto ``P`` (the same search as Phase 0, with
   ``P``'s sources as the pristine tree). Then, on ``P`` + the compiled patch:
   * ``C``'s own fail-to-pass tests must pass. They are computed mechanically: the files ``C`` added or
     changed under ``tests/`` are copied from ``C``; a test is fail-to-pass if it passes at ``C`` and does
     not pass at ``P`` with those files overlaid.
   * ``P``'s suite must not regress. A regression is a test of ``P``'s suite that passes at ``P``, fails on
     ``P`` + patch, **and still passes at ``C``** when ``P``'s test files are run against ``C``'s code
     (tests that ``C`` itself breaks are the intended behaviour change, not regressions).
   * ``S``'s own generated tests must pass.
   If ``C`` changed no tests, completeness rests on ``S``'s own tests (``no-upstream-tests``).
3. **Verdict:** ``encodable`` (faithful and complete), ``faithful-only`` (with the reason completeness
   failed or could not be checked), ``not-yet`` (not faithful).

Every test run happens in Docker (the adapter's image, ``replay_env.IMAGE``: Linux, Python 3.12, pytest), on a
copy of a cached git worktree of the commit, with ``PYTHONPATH=<copy>/src`` and a neutral pytest config
(DECISIONS P1-D5). Runs are cached by the hash of everything that determines them.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess

from repoforge.stepper import capture  # complete capture (no-op outside a captured run)
import tempfile
import time
import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
from repoforge.adapters.click_bindings.replay_env import CLONE_DIR, IMAGE, NEUTRAL_INI  # noqa: E402

CLONE = ROOT / "workspace" / CLONE_DIR
WORK = ROOT / "workspace" / "replay"


def git(*args: str, cwd: Path = CLONE) -> str:
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True,
                          encoding="utf-8").stdout


def git_bytes(*args: str, cwd: Path = CLONE) -> bytes:
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, check=True).stdout


def full_sha(rev: str) -> str:
    return git("rev-parse", rev).strip()


def parent(sha: str) -> str:
    return git("rev-parse", f"{sha}^").strip()


def checkout(sha: str) -> Path:
    """A cached detached worktree of ``sha`` (LF line endings: the clone has core.autocrlf=false)."""
    sha = full_sha(sha)
    path = WORK / "co" / sha[:12]
    if (path / ".git").exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    # Concurrent replays (several rankers in parallel) may want the same checkout: one process creates it, the
    # others wait on the lock and then reuse it. A lock older than 10 minutes belongs to a dead process.
    lock = path.parent / f"{sha[:12]}.lock"
    t0 = time.monotonic()
    while True:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > 600:
                    lock.unlink(missing_ok=True)
                    continue
            except FileNotFoundError:
                continue
            if time.monotonic() - t0 > 900:
                raise TimeoutError(f"checkout lock {lock} held for 15 minutes")
            time.sleep(1)
    try:
        os.close(fd)
        if not (path / ".git").exists():  # P2-D12: pre-7.1 commits have no src/
            if path.exists():
                shutil.rmtree(path, ignore_errors=True)
                git("worktree", "prune")
            git("-c", "core.autocrlf=false", "worktree", "add", "-f", "--detach", str(path.resolve()), sha)
    finally:
        lock.unlink(missing_ok=True)
    return path


def changed_test_files(p: str, c: str) -> list[str]:
    """Files ``C`` added or modified under tests/ (repository-relative)."""
    out = git("diff", "--name-only", "--diff-filter=AM", p, c, "--", "tests/")
    return [x for x in out.splitlines() if x.strip()]


def test_modules(sha: str) -> list[str]:
    out = git("ls-tree", "-r", "--name-only", sha, "--", "tests/")
    return [x for x in out.splitlines() if x.rsplit("/", 1)[-1].startswith("test_") and x.endswith(".py")]


def file_at(sha: str, path: str) -> bytes:
    return git_bytes("show", f"{sha}:{path}")


# --- one test run in Docker ------------------------------------------------------------------------


@dataclass
class Run:
    outcomes: dict[str, str]  # node key -> passed | failed | error | skipped
    applied: bool
    returncode: int
    seconds: float
    tail: str = ""

    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for v in self.outcomes.values():
            out[v] = out.get(v, 0) + 1
        return dict(sorted(out.items()))

    def passed(self) -> set[str]:
        return {k for k, v in self.outcomes.items() if v == "passed"}

    def to_json(self) -> dict[str, Any]:
        return {"outcomes": self.outcomes, "applied": self.applied, "returncode": self.returncode,
                "seconds": self.seconds, "tail": self.tail}


def _parse_junit(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.is_file():
        return out
    for tc in ET.parse(path).getroot().iter("testcase"):
        status = "passed"
        for child in tc:
            if child.tag in ("failure", "error", "skipped"):
                status = {"failure": "failed"}.get(child.tag, child.tag)
        cls = tc.get("classname", "")
        name = tc.get("name", "")
        key = f"gen::{name}" if cls.startswith("work.gen") or cls in ("", "test_spec") or ".gen." in cls \
            else f"{cls}::{name}"
        if key in out and out[key] == "passed" and status != "passed":
            pass
        out[key] = status
    return out


def run(sha: str, *, patch: str | None = None, overlay: dict[str, bytes] | None = None,
        gen: dict[str, str] | None = None, targets: list[str] | None = None, timeout: int = 1500,
        use_cache: bool = True) -> Run:
    """Run pytest in Docker on a copy of ``sha``'s worktree.

    ``patch`` is applied with ``git apply``; ``overlay`` files (repo-relative path -> bytes) are written over
    the copy; ``gen`` test modules go to /work/gen; ``targets`` are repo-relative paths, plus ``gen`` for
    the generated modules.
    """
    sha = full_sha(sha)
    targets = targets or ["tests"]
    overlay = overlay or {}
    gen = gen or {}
    key_src = json.dumps({"sha": sha, "patch": patch, "targets": targets, "image": IMAGE, "ini": NEUTRAL_INI,
                          "overlay": {k: hashlib.sha256(v).hexdigest() for k, v in sorted(overlay.items())},
                          "gen": {k: hashlib.sha256(v.encode()).hexdigest() for k, v in sorted(gen.items())}},
                         sort_keys=True)
    key = hashlib.sha256(key_src.encode()).hexdigest()[:24]
    cache = WORK / "runs" / f"{key}.json"
    if use_cache and cache.is_file():
        d = json.loads(cache.read_text(encoding="utf-8"))
        capture.tests(d.get("outcomes") or {}, source="cached run (workspace replay cache)", commit=sha,
                      targets=targets, cache=cache.name)
        return Run(**d)
    co = checkout(sha)
    work = Path(tempfile.mkdtemp(prefix="research-replay-"))
    t0 = time.monotonic()
    try:
        (work / "out").mkdir()
        (work / "pytest.ini").write_text(NEUTRAL_INI, encoding="utf-8", newline="\n")
        if overlay:
            for rel, data in overlay.items():
                dst = work / "overlay" / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(data)
        if gen:
            (work / "gen").mkdir()
            for name, src in gen.items():
                (work / "gen" / name).write_text(src, encoding="utf-8", newline="\n")
        apply = "true"
        if patch is not None:
            (work / "patch.diff").write_text(patch, encoding="utf-8", newline="\n")
            apply = "git apply --whitespace=nowarn /work/patch.diff || { echo PATCH-DID-NOT-APPLY; exit 90; }"
        tgt = " ".join("/work/gen" if t == "gen" else f"/tmp/r/{t}" for t in targets)
        script = (
            "set -e; mkdir -p /tmp/r; tar -C /ro --exclude=.git -cf - . | tar -C /tmp/r -xf -; cd /tmp/r; "
            f"{apply}; if [ -d /work/overlay ]; then cp -a /work/overlay/. /tmp/r/; fi; set +e; "
            "PP=/tmp/r/src; [ -d /tmp/r/src ] || PP=/tmp/r; "
            "PYTHONPATH=$PP PYTHONDONTWRITEBYTECODE=1 python -m pytest -c /work/pytest.ini --rootdir /tmp/r "
            f"-q -rfE -p no:randomly --junitxml=/work/out/junit.xml {tgt}; echo PYTEST-EXIT $?"
        )
        name = f"research-replay-{uuid.uuid4().hex[:10]}"
        proc = subprocess.run(
            ["docker", "run", "--rm", "--name", name, "--network", "none",
             "-v", f"{co.resolve()}:/ro:ro", "-v", f"{work.resolve()}:/work", IMAGE, "sh", "-c", script],
            capture_output=True, timeout=timeout,
        )
        output = (proc.stdout + proc.stderr).decode("utf-8", "replace")
        res = Run(outcomes=_parse_junit(work / "out" / "junit.xml"), applied=proc.returncode != 90,
                  returncode=proc.returncode, seconds=round(time.monotonic() - t0, 1), tail=output[-2500:])
        capture.tests(res.outcomes, source="junit", commit=sha, targets=targets, patch_applied=res.applied)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(res.to_json()), encoding="utf-8", newline="\n")
    return res


# --- the replay ----------------------------------------------------------------------------------------


@dataclass
class Replay:
    commit: str
    parent: str
    spec: str
    record: dict[str, Any] = field(default_factory=dict)


def _norm_lines(diff: str, sign: str) -> list[str]:
    out = []
    for ln in diff.splitlines():
        if ln.startswith(sign) and not ln.startswith(sign * 3):
            t = " ".join(ln[1:].split())
            if t and not t.startswith("#"):
                out.append(t)
    return out


def line_overlap(patch: str, upstream: str) -> dict[str, Any]:
    """Phase 3 contamination measure: the share of the patch's added lines (whitespace-normalised, blank and
    comment-only lines dropped) that are also added lines of the upstream diff; ``possibly_recalled`` over 0.8."""
    mine, theirs = _norm_lines(patch, "+"), set(_norm_lines(upstream, "+"))
    shared = sum(1 for x in mine if x in theirs)
    share = round(shared / len(mine), 3) if mine else 0.0
    return {"patch_added_lines": len(mine), "shared_with_upstream": shared, "share": share,
            "upstream_added_lines": len(theirs), "possibly_recalled": share > 0.8}


def leak_lines(p: str, c: str) -> list[str]:
    """Lines the model must never see in a replay: the commit message, the lines the commit adds to non-test files
    that do not occur anywhere in those files at the parent, and every line it adds to test files."""
    msg = [ln for ln in git("log", "-1", "--format=%B", c).splitlines() if ln.strip()]
    code, tests = [], []
    for path in git("diff", "--name-only", p, c).splitlines():
        added = _norm_lines(git("diff", p, c, "--", path), "+")
        if path.startswith("tests/") or "/tests/" in path:
            tests += added
            continue
        try:
            before = " ".join(git_bytes("show", f"{p}:{path}").decode("utf-8", "replace").split())
        except subprocess.CalledProcessError:
            before = ""
        code += [x for x in added if x not in before]
    # P3-D10: a line that already occurs anywhere in the parent's tracked source or tests carries no information
    # from C (e.g. a command decorator line added to a test): it is not forbidden.
    corpus = _parent_corpus(p)
    return sorted({x for x in set(msg + code + tests) if " ".join(x.split()) not in corpus})


def _parent_corpus(p: str) -> str:
    co = checkout(p)
    texts = []
    for rel in git("ls-tree", "-r", "--name-only", p).splitlines():
        if rel.endswith((".py", ".rst", ".md", ".txt", ".cfg", ".toml")):
            try:
                texts.append((co / rel).read_text(encoding="utf-8", errors="replace"))
            except OSError:
                pass
    return " ".join(" ".join(t.split()) for t in texts)


def _summ(r: Run, keys: set[str] | None = None) -> dict[str, Any]:
    out = r.outcomes if keys is None else {k: v for k, v in r.outcomes.items() if k in keys}
    c: dict[str, int] = {}
    for v in out.values():
        c[v] = c.get(v, 0) + 1
    return dict(sorted(c.items()))


def replay(spec_path: Path, *, diff_rows: int = 20, compile_tries: int = 400, verbose: bool = True,
           ladder: tuple[str, ...] = ("binding", "search"), model: Any = None, stage: str = "?",
           advisor_opts: dict[str, Any] | None = None) -> dict[str, Any]:
    from repoforge.adapters.click_bindings.tests_render import render_module
    from repoforge.ir import load_feature
    from repoforge.synth.cases import derive_cases, differential_rows
    from repoforge.synth.compile import compile_feature

    t0 = time.monotonic()
    f = load_feature(spec_path)
    c = full_sha(f.repo.commit)
    p = parent(c)
    rec: dict[str, Any] = {"spec": Path(spec_path).as_posix(), "feature": f.id, "commit": c, "parent": p,
                           "spec_provenance": f.provenance}
    say = (lambda *a: print(f"[{c[:8]}]", *a, flush=True)) if verbose else (lambda *a: None)
    capture.record("replay.target", commit=c, parent=p, spec=Path(spec_path).as_posix(),
                   era={"tag": f.repo.tag, "target": getattr(f, "target", None) and f.target.model_dump(mode="json")},
                   provenance=f.provenance)
    from repoforge.adapters.click_bindings.lint import lint
    problems = lint(f)
    if problems:
        rec.update(verdict="not-yet", lint=problems, faithful={"ok": False, "note": "rejected by the platform lint"},
                   complete={"checked": False, "reason": "spec rejected by the platform lint"})
        say("REJECTED by platform lint:", problems)
        return rec

    cases = derive_cases(f)
    rows = differential_rows(f, count=diff_rows) if diff_rows else []
    tests = render_module(f, cases, rows, header=f"Replay tests for {f.id}, generated from its IR (Phase 1).")
    gen = {"test_spec.py": tests}
    tag = f"-advisor-{getattr((advisor_opts or {}).get('ranker'), 'name', 'x')}" if "advisor" in ladder else ""
    out_dir = WORK / "artifacts" / (c[:12] + tag)  # Phase 4: one folder per advisor ranker (they may run at once)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "test_spec.py").write_text(tests, encoding="utf-8", newline="\n")

    # 1. faithful
    sec = capture.Section("replay", "faithful: spec tests at the commit and at the parent")
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(2) as pool:
        fc_, fp_ = (pool.submit(capture.carry(run), c, gen=gen, targets=["gen"]),
                    pool.submit(capture.carry(run), p, gen=gen, targets=["gen"]))
        at_c, at_p = fc_.result(), fp_.result()
    names = sorted(at_c.outcomes)
    behaviour = [n for n in names if not n.split("::", 1)[1].startswith("test_guard_")]
    c_fail = sorted(n for n in names if at_c.outcomes[n] != "passed")
    p_fail_behaviour = sorted(n for n in behaviour if at_p.outcomes.get(n) != "passed")
    faithful = bool(names) and not c_fail and bool(p_fail_behaviour)
    rec["faithful"] = {"ok": faithful, "tests": len(names), "derived_cases": len(cases), "differential_rows": len(rows),
                       "at_commit": at_c.counts(), "at_parent": at_p.counts(), "failing_at_commit": c_fail,
                       "behaviour_failing_at_parent": p_fail_behaviour[:40],
                       "behaviour_failing_at_parent_count": len(p_fail_behaviour)}
    if not names:
        rec["faithful"]["note"] = "no generated test ran at C: " + at_c.tail[-800:]
    elif c_fail:
        rec["faithful"]["commit_tail"] = at_c.tail[-1500:]
    say("faithful", faithful, "C", at_c.counts(), "P", at_p.counts())
    sec.node.output("faithful", rec["faithful"])
    sec.close("pass" if faithful else "fail", None if faithful else "replay_not_faithful")
    sec = capture.Section("replay", "fail-to-pass set of the commit (its own tests)")

    # 2. fail-to-pass set of C
    changed = changed_test_files(p, c)
    rec["changed_test_files"] = changed
    f2p: list[str] = []
    overlay: dict[str, bytes] = {}
    py_targets = [x for x in changed if x.endswith(".py") and x.rsplit("/", 1)[-1].startswith("test_")]
    if py_targets:
        overlay = {x: file_at(c, x) for x in changed}
        c_own = run(c, targets=py_targets)
        p_own = run(p, overlay=overlay, targets=py_targets)
        f2p = sorted(k for k in c_own.passed() if p_own.outcomes.get(k) != "passed")
        rec["upstream"] = {"targets": py_targets, "at_commit": c_own.counts(), "at_parent_with_C_tests": p_own.counts(),
                           "fail_to_pass": f2p}
    else:
        rec["upstream"] = {"targets": [], "fail_to_pass": [], "note": "no-upstream-tests"}
    say("f2p", len(f2p), changed)
    sec.node.output("upstream", rec["upstream"])
    sec.close()
    sec = capture.Section("replay", "complete: the compiled spec on the parent (F2P, P2P, spec tests)")

    # 3. complete
    comp: dict[str, Any] = {"checked": False}
    co_p = checkout(p)
    llm_opts = None
    if "llm" in ladder:  # Phase 3: what the model must never see, checked mechanically before every prompt
        forbidden = leak_lines(p, c)
        llm_opts = {"stage": stage, "attempt": f"{c[:8]}", "forbidden": forbidden}
        rec["leak_guard"] = {"forbidden_lines": len(forbidden),
                             "sources": "commit message, lines the commit adds to the code, lines it adds to tests"}
    if "advisor" in ladder:  # Phase 4: the same leak guard for the advisor's questions
        forbidden = leak_lines(p, c)
        llm_opts = {**(advisor_opts or {}), "context": {"spec": Path(spec_path).as_posix(), "commit": c, "parent": p}}
        if getattr(llm_opts.get("ranker"), "asks", False):
            llm_opts["ranker"].forbidden = [x for x in forbidden if len(x.strip()) >= 12]
        rec["leak_guard"] = {"forbidden_lines": len(forbidden),
                             "sources": "commit message, lines the commit adds to the code, lines it adds to tests"}
    gate = None
    if "advisor" in ladder and (advisor_opts or {}).get("strict"):  # Phase 5 Stage 3: F2P and guard tests in the loop
        from repoforge.adapters.click_bindings import advisor as _adv_adapter
        from repoforge.advisor.gate import StrictGate

        gate = StrictGate(co_p, _adv_adapter.guard_modules, f2p=f2p, overlay=overlay)
        llm_opts = {**llm_opts, "gate": gate}
    try:
        res = compile_feature(f, co_p, WORK / "scratch" / (p[:12] + tag), cases=cases, max_tries=compile_tries,
                              ladder=ladder, model=model, llm_opts=llm_opts)
    finally:
        if gate is not None:
            rec["strict_gate"] = {"f2p": f2p, "runs": gate.runs, "log": gate.log}
            gate.close()
    comp["compile"] = {"produced": res.patch is not None, "tries": res.tried, "seconds": res.seconds,
                       "determinism": res.determinism, "holes": res.holes, "unresolved": res.unresolved,
                       "bindings": res.bindings, "rung": res.rung, "llm": res.llm, "advisor": res.advisor}
    if res.patch:
        comp["overlap_with_upstream"] = line_overlap(res.patch, git("diff", p, c, "--", ".", ":(exclude)tests", ":(exclude)docs"))
    (out_dir / "compile-log.txt").write_text("\n".join(res.log) + "\n", encoding="utf-8", newline="\n")
    if res.patch is not None and not res.patch.strip():
        res.patch = None  # every op was native at P, so the search accepted an empty patch it could not test
        comp["empty_patch"] = True
    if res.patch is None:
        anchor_fail = res.tried > 0 and all("render failed" in ln for ln in res.log if ln.startswith("try "))
        if comp.get("empty_patch"):
            comp["reason"] = "no-binding-for-difference"
        elif res.unresolved:
            comp["reason"] = "no-binding"
        elif not [h for h in res.holes if h["hole"] != "(template, no holes)"] and not any(
                h["unit"] for h in res.holes):
            comp["reason"] = "no-binding-for-difference"  # every op is native at P, yet P behaves differently
        elif anchor_fail:
            comp["reason"] = "binding-unresolved-at-parent"
        else:
            comp["reason"] = "search-exhausted"
        say("compile failed:", comp["reason"], res.unresolved[:3])
    else:
        (out_dir / "compiled.diff").write_text(res.patch, encoding="utf-8", newline="\n")
        comp["checked"] = True
        spec_on_p = run(p, patch=res.patch, gen=gen, targets=["gen"])
        comp["spec_tests_on_patched_parent"] = spec_on_p.counts()
        spec_fail = sorted(k for k, v in spec_on_p.outcomes.items() if v != "passed")
        comp["spec_tests_failing"] = spec_fail[:30]
        f2p_fail: list[str] = []
        if py_targets:
            up = run(p, patch=res.patch, overlay=overlay, targets=py_targets)
            f2p_fail = sorted(k for k in f2p if up.outcomes.get(k) != "passed")
            comp["fail_to_pass_on_patched_parent"] = {"passing": len(f2p) - len(f2p_fail), "of": len(f2p),
                                                      "failing": f2p_fail}
        p_tests = test_modules(p)
        p_overlay = {x: file_at(p, x) for x in git("ls-tree", "-r", "--name-only", p, "--", "tests/").splitlines()}
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(3) as pool:  # three independent containers
            fb = pool.submit(capture.carry(run), p, targets=["tests"])
            fp = pool.submit(capture.carry(run), p, patch=res.patch, targets=["tests"])
            fc = pool.submit(capture.carry(run), c, overlay=p_overlay, targets=p_tests)
            base, patched, at_c_with_p_tests = fb.result(), fp.result(), fc.result()
        broke = sorted(k for k in base.passed() if patched.outcomes.get(k) != "passed")
        regressions = [k for k in broke if at_c_with_p_tests.outcomes.get(k) == "passed"]
        intended = [k for k in broke if k not in regressions]
        # Phase 2 (P2-D4): a candidate regression must reproduce. Its test modules are re-run twice on P + patch,
        # uncached; it stays a regression if it fails in either re-run, and is recorded as not reproduced (flaky)
        # only if it passes in both.
        not_reproduced: list[str] = []
        if regressions:
            mods = sorted({k.split("::", 1)[0].replace(".", "/") + ".py" for k in regressions})
            reruns = [run(p, patch=res.patch, targets=mods, use_cache=False) for _ in range(2)]
            not_reproduced = [k for k in regressions if all(r.outcomes.get(k) == "passed" for r in reruns)]
            regressions = [k for k in regressions if k not in not_reproduced]
            comp["regression_reruns"] = {"modules": mods, "runs": [r.counts() for r in reruns],
                                         "not_reproduced": not_reproduced}
        comp["parent_suite"] = {"baseline": base.counts(), "patched": patched.counts(),
                                "commit_with_parent_tests": at_c_with_p_tests.counts(),
                                "regressions": regressions, "broken_but_also_broken_by_commit": intended,
                                "patch_applied": patched.applied}
        ok = patched.applied and not spec_fail and not f2p_fail and not regressions
        comp["ok"] = ok
        if not ok:
            comp["reason"] = ("patch-did-not-apply" if not patched.applied else
                              "fail-to-pass-tests-fail" if f2p_fail else
                              "regressions" if regressions else "spec-tests-fail-on-patched-parent")
        say("complete", ok, comp.get("reason", ""), "f2p", comp.get("fail_to_pass_on_patched_parent"),
            "regr", len(regressions))
    rec["complete"] = comp
    complete = comp.get("ok", False)
    sec.node.output("complete", comp)
    sec.close("pass" if complete else "fail", None if complete else str(comp.get("reason") or "not_complete"))
    if not faithful:
        verdict = "not-yet"
    elif complete:
        verdict = "encodable"
    else:
        verdict = "faithful-only"
    rec["verdict"] = verdict
    rec["completeness_basis"] = "upstream fail-to-pass + parent suite + spec tests" if py_targets \
        else "no-upstream-tests (spec tests + parent suite only)"
    rec["seconds"] = round(time.monotonic() - t0, 1)
    capture.record("replay.verdict", verdict=verdict, faithful=faithful, complete=complete,
                   basis=rec["completeness_basis"])
    say("VERDICT", verdict, f"{rec['seconds']}s")
    return rec
