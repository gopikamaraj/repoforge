"""Compile an IR feature into a reference patch through the repository's bindings, filling holes by search.

1. The bindings turn the feature into units, each with holes (candidates from insertion points,
   variables in scope and existing helpers of the target repository). An op with no binding is ``unresolved``.
2. Enumerative search: candidate fillings are tried in a fixed order (``itertools.product`` over each
   hole's candidates, in the order the binding lists them). For each, the edits are applied with libcst
   to a copy of the pristine sources, the changed files must compile, and the IR-derived **public** cases
   must pass (pytest + CliRunner, run locally against the patched sources). The first filling that passes
   wins. A hole with one candidate is ``deterministic``; one chosen among several is ``search``.
3. The winning edits are written to a pristine git checkout and the patch is ``git diff``.

No model is involved (Phase 0: the model rung is disabled). If no filling passes, every multi-candidate
hole is reported ``unresolved`` and no patch is produced.
"""

from __future__ import annotations

import itertools
import os
import py_compile
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from repoforge.repository.line_endings import require_lf_checkout
from repoforge.adapters.click_bindings.bindings import (
    CORE, DECORATORS, INIT, MAX_ANCHORS, MAX_COMBOS, TERMUI, TYPES, Unit, units_for,
)
from repoforge.adapters.click_bindings.edits import AnchorError, EditSet
from repoforge.adapters.click_bindings.tests_render import render_module
from repoforge.ir.models import Feature
from repoforge.stepper import capture
from repoforge.synth.cases import Case, derive_cases

from repoforge.adapters.click_bindings.llm_hooks import PARSER  # noqa: E402 - Phase 3: the parser is model context

FILES = (CORE, TYPES, INIT, DECORATORS, TERMUI, PARSER)


@dataclass
class CompileResult:
    feature_id: str
    patch: str | None
    holes: list[dict[str, Any]] = field(default_factory=list)
    unresolved: list[dict[str, str]] = field(default_factory=list)
    tried: int = 0
    seconds: float = 0.0
    log: list[str] = field(default_factory=list)
    bindings: list[dict[str, Any]] = field(default_factory=list)  # Phase 2: per-binding bound and choice
    llm: dict[str, Any] | None = None  # Phase 3: the model rung's record when it ran (model, prompts, rounds)
    advisor: dict[str, Any] | None = None  # Phase 4: the advisor rung's record (ranker, questions, decision log)
    rung: str = "unresolved"  # Phase 3: the rung that produced the patch: deterministic | search | llm | unresolved

    @property
    def determinism(self) -> dict[str, Any]:
        rungs = [h["rung"] for h in self.holes]
        total = len(rungs) + len(self.unresolved)
        resolved = sum(1 for r in rungs if r in ("deterministic", "search"))
        return {"holes": len(rungs), "deterministic": rungs.count("deterministic"), "search": rungs.count("search"),
                "unresolved": rungs.count("unresolved") + len(self.unresolved),
                "ratio": (resolved / total) if total else 1.0}


def src_root(checkout: Path) -> Path:
    """Phase 2 (P2-D12): the directory holding the package. A repository that moved its package under ``src/``
    keeps it at the top of the tree in older commits."""
    return checkout / "src" if (checkout / "src").is_dir() else checkout


def actual_path(checkout: Path, rel: str) -> str:
    """The repository path of a binding file (bindings name the ``src/`` layout) at ``checkout``."""
    if rel.startswith("src/") and not (checkout / "src").is_dir():
        return rel[len("src/"):]
    return rel


def read_pristine(checkout: Path) -> dict[str, str]:
    """The binding files at ``checkout``; a file the commit does not have reads as empty (P2-D12)."""
    out = {}
    for p in FILES:
        f = checkout / actual_path(checkout, p)
        out[p] = f.read_text(encoding="utf-8") if f.is_file() else ""
    return out


def public_cases(cases: list[Case]) -> list[Case]:
    return [c for c in cases if c.public]


def run_cases_locally(checkout: Path, files: dict[str, str], test_src: str, timeout: int = 300) -> tuple[bool, str]:
    """Copy the pristine tree's src + config to a temp dir, overlay ``files``, run pytest on ``test_src``."""
    work = Path(tempfile.mkdtemp(prefix="research-synth-"))
    try:
        shutil.copytree(src_root(checkout), work / "src",
                        ignore=shutil.ignore_patterns(".git", "tests", "docs", "examples", "artwork"))
        if (checkout / "pyproject.toml").is_file():
            shutil.copy(checkout / "pyproject.toml", work / "pyproject.toml")
        else:  # Phase 1: older target commits keep their pytest config in setup.cfg; use a neutral config instead
            (work / "pyproject.toml").write_text("[tool.pytest.ini_options]\n", encoding="utf-8")
        for rel, text in files.items():
            (work / rel).write_text(text, encoding="utf-8", newline="\n")
        for rel in files:
            try:
                py_compile.compile(str(work / rel), doraise=True)
            except py_compile.PyCompileError as exc:
                return False, f"compile error: {exc.msg[-500:]}"
        (work / "test_public.py").write_text(test_src, encoding="utf-8", newline="\n")
        env = {**os.environ, "PYTHONPATH": str(work / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-c", str(work / "pyproject.toml"), "--rootdir", str(work),
             "-p", "no:cacheprovider", "-q", "-x", str(work / "test_public.py")],
            capture_output=True, timeout=timeout, env=env, cwd=work,
        )
        out = (proc.stdout + proc.stderr).decode("utf-8", "replace")
        return proc.returncode == 0, out[-1500:]
    finally:
        shutil.rmtree(work, ignore_errors=True)


def git_diff_patch(pin_checkout: Path, files: dict[str, str], scratch: Path) -> str:
    """Write ``files`` into a pristine checkout of the pin and return ``git diff``."""
    if scratch.exists():
        require_lf_checkout(scratch)  # one left over from a converted clone
        subprocess.run(["git", "-C", str(scratch), "-c", "core.autocrlf=false", "checkout", "-q", "--", "."], check=True)
        subprocess.run(["git", "-C", str(scratch), "clean", "-qfd"], check=True)
    else:
        sha = subprocess.run(["git", "-C", str(pin_checkout), "rev-parse", "HEAD"], capture_output=True, text=True,
                             check=True).stdout.strip()
        # conversion off: a system-wide core.autocrlf=true must not make the derived tree CRLF
        subprocess.run(["git", "-C", str(pin_checkout), "-c", "core.autocrlf=false", "worktree", "add", "-f",
                        "--detach", str(scratch.resolve()), sha], check=True, capture_output=True)
    for rel, text in files.items():
        (scratch / actual_path(scratch, rel)).write_text(text, encoding="utf-8", newline="\n")
    diff = subprocess.run(["git", "-C", str(scratch), "-c", "core.autocrlf=false", "diff"], capture_output=True,
                          check=True).stdout.decode("utf-8")
    subprocess.run(["git", "-C", str(scratch), "-c", "core.autocrlf=false", "checkout", "-q", "--", "."], check=True)
    return diff


def compile_feature(feature: Feature, pin_checkout: Path, scratch: Path, *, cases: list[Case] | None = None,
                    max_tries: int = 400, verbose: bool = False, ladder: tuple[str, ...] = ("binding", "search"),
                    model: Any = None, llm_opts: dict[str, Any] | None = None) -> CompileResult:
    """Phase 3 ladder: ``binding`` and ``search`` are the Phase 0-2 compiler (they run together: a binding's
    holes are filled by search); ``llm`` (``synth.llm_patch``) runs only when they leave the feature unresolved, or
    alone when the ladder is ``("llm",)`` (model-only calibration)."""
    require_lf_checkout(pin_checkout)
    t0 = time.monotonic()
    pristine = read_pristine(pin_checkout)
    if ladder == ("advisor",):  # Phase 4: advisor-guided search alone (bindings off, as the model-only calibration)
        res = CompileResult(feature_id=feature.id, patch=None)
        _advisor_rung(res, feature, pin_checkout, scratch, llm_opts or {})
        res.seconds = round(time.monotonic() - t0, 1)
        return res
    if "binding" not in ladder:
        res = CompileResult(feature_id=feature.id, patch=None)
        _llm_rung(res, feature, pristine, pin_checkout, scratch, model, llm_opts or {})
        res.seconds = round(time.monotonic() - t0, 1)
        return res
    from repoforge.adapters.click_bindings.lint import lint
    lint_problems = lint(feature)
    units, unresolved = units_for(feature, pristine, pin_checkout) if not lint_problems else ([], [])
    unresolved = unresolved + [{"binding": "platform-lint", "why": m} for m in lint_problems]
    res = CompileResult(feature_id=feature.id, patch=None, unresolved=unresolved)
    if unresolved:
        res.log.append(f"unresolved bindings: {unresolved}")
    cases = cases if cases is not None else derive_cases(feature)
    pub = public_cases(cases)
    test_src = render_module(feature, pub, [], header=f"Public IR cases for {feature.id} (synthesis search).")

    for u in units:  # Phase 2 Stage 2.2: a multi-site template edits at most MAX_ANCHORS anchors
        if len(u.anchors) > MAX_ANCHORS:
            res.unresolved.append({"binding": u.name, "why": f"{len(u.anchors)} anchors > {MAX_ANCHORS}"})
    unresolved = res.unresolved
    holes = [(u, h) for u in units for h in u.holes]
    # Phase 2 Stage 2.2: each binding's holes are filled jointly; at most MAX_COMBOS fillings per binding are
    # enumerated (itertools.product order), and the search runs over the bindings' fillings in the same order as a
    # product over every hole (so a binding with <= MAX_COMBOS fillings is searched exactly as before).
    per_unit = []
    for u in units:
        full = 1
        for h in u.holes:
            full *= max(1, len(h.candidates))
        combos = list(itertools.islice(itertools.product(*[h.candidates for h in u.holes]), MAX_COMBOS))
        per_unit.append(combos)
        res.bindings.append({"unit": u.name, "anchors": list(u.anchors), "anchor_alternatives_resolved": u.resolved,
                             "holes": [h.id for h in u.holes], "space": full, "bound": MAX_COMBOS,
                             "enumerated": len(combos), "chosen": None})
    tried = 0
    winner: dict[str, Any] | None = None
    winner_files: dict[str, str] | None = None
    capture.decision("code.bindings", candidates=[{"unit": u.name, "anchors": list(u.anchors),
                                                    "anchor_alternatives_resolved": u.resolved,
                                                    "holes": {h.id: [str(c) for c in h.candidates] for h in u.holes}}
                                                   for u in units] + [{"unresolved": x} for x in unresolved],
                     chosen=[u.name for u in units] if not unresolved else None,
                     why="binding lookup per op (adapter bindings and their anchors)"
                         + (f"; unresolved: {unresolved}" if unresolved else ""))
    capture.input("public_tests", test_src)
    if not unresolved:
        for joint in itertools.product(*per_unit):
            if tried >= max_tries:
                break
            tried += 1
            combo = tuple(v for unit_combo in joint for v in unit_combo)
            values: dict[int, dict[str, Any]] = {}
            for (u, h), val in zip(holes, combo):
                values.setdefault(id(u), {})[h.id] = val
            with capture.substep("search-try", f"try {tried}") as st:
                st.input("values", {f"{u.name}.{h.id}": str(v) for (u, h), v in zip(holes, combo)})
                try:
                    edits = EditSet([e for u in units for e in u.render(values.get(id(u), {}))])
                    files = edits.apply_to(pristine)
                except (AnchorError, ValueError, SyntaxError, Exception) as exc:  # a template that cannot render
                    res.log.append(f"try {tried}: render failed: {type(exc).__name__}: {exc}"[:300])
                    st.fail("render_failed", res.log[-1])
                    continue
                changed = {k: v for k, v in files.items() if v != pristine[k]}
                st.output("files", changed)
                ok, out = run_cases_locally(pin_checkout, changed, test_src)
                label = {f"{u.name}.{h.id}": v for (u, h), v in zip(holes, combo)}
                res.log.append(f"try {tried}: {'PASS' if ok else 'fail'} {label}"
                               + ("" if ok else f" :: {out.strip().splitlines()[-1] if out.strip() else ''}"))
                st.output("oracle", {"passed": ok, "output": out})
                if not ok:
                    st.fail("public_case_fail", res.log[-1][-600:])
                if verbose:
                    print(res.log[-1], flush=True)
                if ok:
                    winner, winner_files = label, changed
                    for b, unit_combo, combos in zip(res.bindings, joint, per_unit):
                        b["chosen"] = {"index": combos.index(unit_combo), "values": [str(v) for v in unit_combo]}
                    break
    res.tried = tried
    for (u, h) in holes:
        key = f"{u.name}.{h.id}"
        rung = "unresolved"
        val = None
        if winner is not None:
            val = winner[key]
            rung = "deterministic" if len(h.candidates) == 1 else "search"
        res.holes.append({"unit": u.name, "hole": h.id, "source": h.source, "candidates": [str(c) for c in h.candidates],
                          "value": None if val is None else str(val), "rung": rung,
                          "position": None if val is None else h.candidates.index(val) + 1})
    for u in units:
        if not u.holes:
            res.holes.append({"unit": u.name, "hole": "(template, no holes)", "source": "binding", "candidates": [],
                              "value": "template", "rung": "deterministic" if winner is not None else "unresolved",
                              "position": None})
    capture.decision("code.holes", candidates=res.holes, chosen=None if winner is None else
                     {k: str(v) for k, v in winner.items()},
                     why=f"{tried} joint filling(s) tried against the public cases (the oracle); "
                         + ("first passing filling kept" if winner is not None else "none passed"))
    if winner_files is not None and not winner_files and (("llm" in ladder and model is not None)
                                                           or "advisor" in ladder):
        # Phase 3: every op was native here, so the bindings accepted an empty patch they could not test (the
        # replay discards it as no-binding-for-difference). An empty patch is not a resolution: fall through.
        res.log.append("bindings produced an empty patch: falling through to the next rung")
        winner_files = None
        _fallthrough(res, feature, pristine, pin_checkout, scratch, ladder, model, llm_opts or {})
    elif winner_files is not None:
        with capture.substep("apply", "patch from the winning filling") as st:
            res.patch = git_diff_patch(pin_checkout, winner_files, scratch)
            st.output("patch", res.patch)
        res.rung = "search" if any(h["rung"] == "search" for h in res.holes) else "deterministic"
    elif ("advisor" in ladder or ("llm" in ladder and model is not None)) and not lint_problems:
        _fallthrough(res, feature, pristine, pin_checkout, scratch, ladder, model, llm_opts or {})
    res.seconds = round(time.monotonic() - t0, 1)
    return res


def _fallthrough(res: CompileResult, feature: Feature, pristine: dict[str, str], checkout: Path, scratch: Path,
                 ladder: tuple[str, ...], model: Any, opts: dict[str, Any]) -> None:
    """Phase 4 ladder after binding and search: advisor-guided search, then the Phase 3 model writer."""
    if "advisor" in ladder and opts.get("ranker") is not None:
        _advisor_rung(res, feature, checkout, scratch, opts)
        if res.patch is not None:
            return
    if "llm" in ladder and model is not None:
        _llm_rung(res, feature, pristine, checkout, scratch, model, opts)


def _advisor_rung(res: CompileResult, feature: Feature, checkout: Path, scratch: Path, opts: dict[str, Any]) -> None:
    """Phase 4: advisor-guided search (``repoforge.advisor``): code lists candidates, the ranker orders them, the
    oracle (the spec's interpreter-derived tests) decides. Provenance ``advisor`` with the ranker and decision log."""
    import importlib

    from repoforge.advisor.run import advise

    name = feature.repo.adapter  # the spec names its repository's adapter
    adapter = importlib.import_module(f"repoforge.adapters.{name}_bindings.advisor")
    ranker = opts["ranker"]
    gate, own = opts.get("gate"), False  # Phase 5 Stage 3: the strict gate (repository tests inside the loop)
    if gate is None and opts.get("strict") and hasattr(adapter, "guard_modules"):
        from repoforge.advisor.gate import StrictGate

        gate, own = StrictGate(Path(checkout), adapter.guard_modules), True
    try:
        adv = advise(feature, checkout, adapter, ranker, budget=opts.get("budget"), scratch=scratch, gate=gate,
                     context={**(opts.get("context") or {}), "checkout": str(Path(checkout).resolve()), "adapter": name,
                              "strict": gate is not None})
    finally:
        if own:
            gate.close()
    if gate is not None:
        adv.record["gate"] = {"runs": gate.runs, "log": gate.log, "f2p": gate.f2p}
    res.advisor = adv.record
    res.tried += adv.record["compiles"]
    if adv.patch:
        res.patch = adv.patch
        # Phase 5: a bundle stacked from parts (advisor/stack.py) is the bundle rung; a single edit the advisor rung
        res.rung = "bundle" if adv.record["winner"]["template"] == "bundle" else "advisor"
        res.unresolved = []
        w = adv.record["winner"]
        res.holes.append({"unit": "advisor", "hole": "(advisor-guided edit)", "source": f"advisor/{ranker.name}",
                          "candidates": [], "value": f"{w['template']} at {w['site']}", "rung": "advisor",
                          "position": adv.record["compiles"]})
    else:
        res.unresolved.append({"binding": "advisor", "why": adv.record["stopped"]})


def _llm_rung(res: CompileResult, feature: Feature, pristine: dict[str, str], checkout: Path, scratch: Path,
              model: Any, opts: dict[str, Any]) -> None:
    """Phase 3: run the code rung and record it (provenance ``llm``: model, prompt hashes, seed, rounds)."""
    from repoforge.adapters.click_bindings.llm_hooks import ClickHooks, src_rel
    from repoforge.synth.llm_patch import run_rung
    from repoforge.synth.model import SEED

    if model is None:
        res.unresolved.append({"binding": "llm", "why": "no model configured"})
        return
    hooks = opts.get("hooks") or ClickHooks()
    with capture.substep("model-rung", "model fallback (synth.llm_patch)") as st:
        st.input("ladder_reason", "bindings and search left the feature unresolved" if res.unresolved or res.tried
                 else "model-only ladder")
        r = run_rung(feature, hooks, model, pristine, checkout, src_root(checkout), src_rel,
                 stage=opts.get("stage", "?"), attempt=opts.get("attempt", feature.id),
                 max_rounds=opts.get("max_rounds", 4), forbidden=opts.get("forbidden"), start=opts.get("start"),
                 task_note=opts.get("task_note", ""))
        st.metrics.update(rounds=r.rounds, calls=r.calls, accepted=r.accepted, stopped=r.stopped)
        if not r.accepted:
            st.fail("model_rejected", str(r.stopped or "not accepted"))
    res.llm = {"model": getattr(model, "model", "?"), "seed": SEED, "rounds": r.rounds, "calls": r.calls,
               "tokens_in": r.tokens_in, "tokens_out": r.tokens_out, "seconds": round(r.seconds, 1),
               "prompt_sha256": r.prompt_sha256, "leak_checks": r.leak_checks, "log": r.log, "context": r.context,
               "accepted": r.accepted, "stopped": r.stopped}
    res.tried += r.rounds
    if r.accepted and r.files is not None:
        res.patch = git_diff_patch(checkout, r.files, scratch)
        res.rung = "llm"
        res.unresolved = []
        res.holes.append({"unit": "llm", "hole": "(model-written patch)", "source": "model", "candidates": [],
                          "value": f"{len(r.files)} file(s)", "rung": "llm", "position": None})
    else:
        res.unresolved.append({"binding": "llm", "why": r.stopped or "not accepted"})
