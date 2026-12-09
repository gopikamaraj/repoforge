"""Stage 1c check 1 (safety) and the sandbox every model-written file runs in.

* Python lint (AST, before anything runs): only whitelisted imports; no ``eval``, ``exec``, ``compile``, ``open``,
  ``__import__``, ``getattr``/``setattr``/``delattr``, ``globals``/``locals``/``vars``, ``input``, ``breakpoint``; no
  attribute or name that starts with a double underscore (reflection); no ``global``/``nonlocal``.
* Lean lint (text, before anything builds): no ``import`` (core Lean only, ``Init`` is implicit), no ``IO``,
  ``#eval``, ``run_cmd``/``run_tac``/``run_elab``, ``unsafe``, ``extern``, ``implemented_by``, ``macro``, ``syntax``,
  ``elab``, ``initialize``, ``axiom``, ``sorry``, ``admit``, ``native_decide``. The harness that feeds inputs is
  written by code, not the model.
* Container: an existing local Python 3.12 image (no image is pulled or built), ``--network none``, ``--read-only``
  root, a small ``/tmp`` tmpfs, 512 MB memory, 1 CPU, 64 processes, a wall-clock limit; the plug-in and the harness are
  mounted read-only, and pure-Python Hypothesis is mounted read-only from the project's own environment.
"""

from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from repoforge.adapters import world_targets as _A

ALLOWED_IMPORTS = {"math", "re", "string", "itertools", "functools", "collections", "dataclasses", "typing",
                   "json", "decimal", "fractions", "unicodedata", "operator", "__future__", "hypothesis",
                   "hypothesis.strategies", "textwrap", "enum"}
FORBIDDEN_CALLS = {"eval", "exec", "compile", "open", "__import__", "getattr", "setattr", "delattr", "globals",
                   "locals", "vars", "input", "breakpoint", "memoryview", "exit", "quit", "help"}
LEAN_FORBIDDEN = ("import", "IO", "#eval", "#print", "run_cmd", "run_tac", "run_elab", "unsafe", "extern",
                  "implemented_by", "macro", "syntax", "elab", "initialize", "axiom", "sorry", "admit",
                  "native_decide", "opaque", "@[export", "set_option")
IMAGE_PREFIX = _A.IMAGE_PREFIX
DEPS = ("hypothesis", "sortedcontainers")


def lint_python(name: str, src: str) -> list[str]:
    try:
        tree = ast.parse(src)
    except SyntaxError as exc:
        return [f"{name}: syntax error line {exc.lineno}: {exc.msg}"]
    errs = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name not in ALLOWED_IMPORTS:
                    errs.append(f"{name}:{n.lineno}: import {a.name} is not allowed")
        elif isinstance(n, ast.ImportFrom):
            if (n.module or "") not in ALLOWED_IMPORTS or n.level:
                errs.append(f"{name}:{n.lineno}: from {'.' * n.level}{n.module} import is not allowed")
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FORBIDDEN_CALLS:
            errs.append(f"{name}:{n.lineno}: {n.func.id}() is not allowed")
        elif isinstance(n, ast.Name) and n.id in FORBIDDEN_CALLS:
            errs.append(f"{name}:{n.lineno}: {n.id} is not allowed")
        elif isinstance(n, ast.Attribute) and n.attr.startswith("__"):
            errs.append(f"{name}:{n.lineno}: attribute {n.attr} is not allowed (reflection)")
        elif isinstance(n, ast.Name) and n.id.startswith("__") and n.id != "__name__":
            errs.append(f"{name}:{n.lineno}: name {n.id} is not allowed (reflection)")
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            errs.append(f"{name}:{n.lineno}: global/nonlocal is not allowed")
    return errs


def lint_lean(src: str) -> list[str]:
    errs = []
    code = re.sub(r"--[^\n]*|/-.*?-/", " ", src, flags=re.S)
    for w in LEAN_FORBIDDEN:
        pat = re.escape(w) if not w[0].isalpha() else r"\b" + re.escape(w) + r"\b"
        if re.search(pat, code):
            errs.append(f"lean: {w!r} is not allowed")
    if not re.search(r"\bstructure\s+Args\b", code):
        errs.append("lean: missing `structure Args`")
    if not re.search(r"\bdef\s+run\s*\(\s*a\s*:\s*Args\s*\)\s*\(\s*v\s*:", code):
        errs.append("lean: missing `def run (a : Args) (v : <INPUT>) : <OUTPUT>`")
    return errs


def image() -> str | None:
    p = subprocess.run(["docker", "images", "--format", "{{.Repository}}:{{.Tag}}"], capture_output=True, text=True,
                       timeout=60)
    imgs = sorted(i for i in p.stdout.split() if i.startswith(IMAGE_PREFIX) and i.endswith(tuple("0123456789abcdef"))
                  and "env" not in i)
    return imgs[0] if imgs else None


def deps_dir(dest: Path) -> Path:
    """Pure-Python Hypothesis (and its one dependency) copied from this environment: nothing is downloaded."""
    site = Path(next(p for p in sys.path if p.endswith("site-packages")))
    d = dest / "deps"
    if not d.is_dir():
        for name in DEPS:
            shutil.copytree(site / name, d / name, ignore=shutil.ignore_patterns("__pycache__"))
        for f in site.glob("_hypothesis_*.py"):  # Hypothesis's own top-level helper modules
            shutil.copyfile(f, d / f.name)
        # the wheel's native module is Windows-only: replace it with the pure-Python stand-ins (V20-D16)
        import hypothesis

        nat = d / "hypothesis" / "_native"
        for f in (d / "hypothesis").glob("_native*.pyd"):
            f.unlink()
        (nat / "internal").mkdir(parents=True)
        (nat / "__init__.py").write_text(f"__version__ = {hypothesis.__version__!r}\n", encoding="utf-8")
        (nat / "internal" / "__init__.py").write_text("", encoding="utf-8")
        here = Path(__file__).parent / "hypothesis_native"
        for f in ("floats.py", "cathetus.py"):
            shutil.copyfile(here / f, nat / "internal" / f)
    return d


def busy() -> bool:
    p = subprocess.run(["docker", "ps", "-q"], capture_output=True, text=True, timeout=60)
    return bool(p.stdout.strip())


def run(plugin: Path, harness: Path, work: Path, *, timeout: int = 600) -> dict[str, Any]:
    """Run ``harness/harness.py`` against ``plugin`` in the container; its last stdout line is JSON."""
    img = image()
    if img is None:
        return {"ok": False, "error": "no local Python image for the sandbox (none is pulled)"}
    if busy():
        return {"ok": False, "error": "docker is busy with another job (one job at a time)"}
    deps = deps_dir(work)
    cmd = ["docker", "run", "--rm", "--network", "none", "--read-only", "--tmpfs", "/tmp:rw,size=64m",
           "--memory", "512m", "--cpus", "1", "--pids-limit", "64", "--user", "65534:65534",
           "-e", "PYTHONPATH=/deps", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "HOME=/tmp", "-w", "/tmp",
           "-v", f"{plugin.resolve()}:/op:ro", "-v", f"{harness.resolve()}:/h:ro", "-v", f"{deps.resolve()}:/deps:ro",
           "--entrypoint", "python", img, "/h/harness.py"]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"sandbox time limit ({timeout} s) exceeded"}
    lines = [ln for ln in p.stdout.splitlines() if ln.strip()]
    try:
        out = json.loads(lines[-1])
    except (IndexError, ValueError):
        return {"ok": False, "error": f"sandbox exit {p.returncode}: {(p.stderr or p.stdout)[-600:]}"}
    out.setdefault("ok", p.returncode == 0)
    out["image"] = img
    return out
