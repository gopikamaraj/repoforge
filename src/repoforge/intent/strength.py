"""Wrong-solution strength for new intent runs: flag a wrong solution that fails few feature tests, and derive extra
boundary cases for it. Code only (taken from ``research/factory-set`` b23ea635, without its local runner).

``boundary_cases`` searches a fixed pool of inputs, for every spec mutant, for ones where the interpreter says the
mutant behaves differently from the specification, until at least ``NEED`` tests would fail. The expected outcome of
every added case is the specification's, from the interpreter, as for every other case.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from repoforge.ir.interpreter import Interpreter, Invocation, Unsupported
from repoforge.synth.cases import Case, Deriver, _key
from repoforge.synth.mutants import equivalent, mutants

MIN_FAILING = 3   # a wrong solution that fails fewer feature tests than this is flagged
NEED = 4          # distinguishing cases aimed for (one spare)
COMPANION = "name"

#: fixed adversarial values; the values the specification itself names are added to them
POOL = ("alpha", "ALPHA", "MiXeD", "  padded  ", "\tbeta ", " gamma", "delta ", "x1", "1x", "9", "!!", "a-b", "a b", "",
        "   ", "name=value", " name=value ", "NAME=v", "name=", "=v", "1name=v", "novalue", "a=b=c", "key_1=x",
        "9key=y", "1h", "1m1h", "1h1h", "1H", " 1s ", "90", "1x30")


def feature_failing(names: list[str]) -> int:
    """How many of the failing test names are feature tests (guard tests do not count)."""
    return sum(1 for n in names if "guard" not in n and "without_keyword" not in n)


def weak(kept: list[dict[str, Any]]) -> dict[str, int]:
    """Wrong solutions that fail fewer than ``MIN_FAILING`` feature tests, with their number."""
    counts = {m["id"]: feature_failing(m.get("failing") or []) for m in kept}
    return {k: v for k, v in sorted(counts.items()) if v < MIN_FAILING}


def _values(d: Deriver, f: Any) -> list[str]:
    own = [str(v) for o in f.ops if o.op == "validate" and o.predicate.kind == "one_of" for v in o.predicate.values]
    shaped = [x for v in own for x in (v, v.upper(), v.title(), f"  {v}  ", f"{v} ", f" {v.upper()}", f"{v}x")]
    return list(dict.fromkeys(shaped + list(POOL)))


def _lists(values: list[str]) -> list[str]:
    head = values[:10]
    out = []
    for a, b in zip(head, head[1:] + head[:1], strict=True):
        out += [f"{a},{b}", f" {a} , {b} ", f"{a},,{b}", f"{a},"]
    return out + ["name=v,other=w", " name=v , other=w ", ",", "a=1,,b=2"]


def pool(f: Any, d: Deriver) -> list[Invocation]:
    values = _values(d, f)
    good = [str(v) for p in f.command.params if p.name != COMPANION for v in d.samples(p)][:3] or ["alpha"]
    out: list[Invocation] = []
    for p in f.command.params:
        if p.name == COMPANION:
            continue
        for v in values:
            out.append(Invocation(argv=d.cli(p, [v])))
            if p.envvar:
                out.append(Invocation(env={p.envvar: v}))
        for v in values:
            out.append(Invocation(config={p.key: [v] if p.multiple else v}))
        if p.envvar:
            if p.multiple:
                out += [Invocation(env={p.envvar: t}) for t in _lists(values) + _lists(good + values)]
            for a in good:
                for b in values[:12]:
                    out.append(Invocation(argv=d.cli(p, [a]), env={p.envvar: b}))
        if p.multiple:
            out += [Invocation(argv=d.cli(p, [a, b])) for a in good for b in values[:12]]
    return out


def _run(it: Interpreter, inv: Invocation) -> Any:
    try:
        o = it.run(inv)
    except Unsupported:
        return None
    return (repr(o.values), None if o.error is None else (o.error.error_class, o.error.message))


def wrong_candidates(f: Any) -> list[Any]:
    """Spec mutants that break the feature itself (a changed source order is the library's rule, not the task's)."""
    return [m for m in mutants(f) if m.kind != "flip-precedence" and not equivalent(f, m.feature)["equivalent"]]


def _node_op(f: Any, node: str) -> str:
    """The op a mutant's node names (a node may carry a suffix such as ``-value`` or a side)."""
    ids = sorted((o.id for o in f.ops), key=len, reverse=True)
    return next((i for i in ids if node == i or node.startswith(i + "-")), node)


def boundary_cases(f: Any, cases: list[Case]) -> list[Case]:
    d = Deriver(f)
    spec = Interpreter(f)
    inputs = pool(f, d)
    have = {_key(c.inv, c.plain) for c in cases}
    expected = [(c.inv, _run(spec, c.inv)) for c in cases if not c.plain]
    out: list[Case] = []
    for m in wrong_candidates(f):
        other = Interpreter(m.feature)
        count = sum(1 for inv, want in expected if want is not None and _run(other, inv) not in (None, want))
        for inv in inputs:
            if count >= NEED:
                break
            if _key(inv, False) in have:
                continue
            want, got = _run(spec, inv), _run(other, inv)
            if want is None or got is None or want == got:
                continue
            have.add(_key(inv, False))
            expected.append((inv, want))
            case = Case(op_id=_node_op(f, m.node), kind="boundary", label=f"extra-{len(out) + 1}", inv=inv,
                        outcome=spec.run(inv), case_id=f"x{len(out) + 1:03d}")
            case.tags = [(case.op_id, "boundary")]
            out.append(case)
            count += 1
    return out


def local_run(checkout: Path, tests: str, patch: str | None, timeout: int = 600) -> dict[str, Any]:
    """The test module on a copy of the pinned package with ``patch`` applied (no Docker; a pre-screen only)."""
    from repoforge.synth.compile import src_root

    work = Path(tempfile.mkdtemp(prefix="setb-local-"))
    try:
        root = src_root(checkout)
        shutil.copytree(root, work / root.name, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        shutil.copy(checkout / "pyproject.toml", work / "pyproject.toml")
        if patch:
            (work / "change.diff").write_text(patch, encoding="utf-8", newline="\n")
            done = subprocess.run(["git", "apply", "change.diff"], cwd=work, capture_output=True)
            if done.returncode != 0:
                return {"applied": False, "tests": 0, "failing": []}
        (work / "test_feature.py").write_text(tests, encoding="utf-8", newline="\n")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("OLLAMA", "REPOFORGE", "P4_"))}
        env.update(PYTHONPATH=str(work / root.name), PYTHONDONTWRITEBYTECODE="1")
        subprocess.run([sys.executable, "-m", "pytest", "-c", str(work / "pyproject.toml"), "--rootdir", str(work),
                        "-p", "no:cacheprovider", "-q", f"--junitxml={work / 'junit.xml'}",
                        str(work / "test_feature.py")], capture_output=True, timeout=timeout, env=env, cwd=work)
        names: list[str] = []
        failing: list[str] = []
        junit = work / "junit.xml"
        if junit.is_file():
            for tc in ET.parse(junit).getroot().iter("testcase"):
                name = tc.get("name") or ""
                names.append(name)
                if any(c.tag in ("failure", "error") for c in tc):
                    failing.append(name)
        return {"applied": True, "tests": len(names), "failing": sorted(failing)}
    finally:
        shutil.rmtree(work, ignore_errors=True)
