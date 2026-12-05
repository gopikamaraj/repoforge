"""Phase 3: the code rung. A local model writes a patch; only running code accepts it.

Repo-agnostic. The adapter supplies a ``Hooks`` object: which files and functions are context, how the instruction
and tests are rendered, and how a failing test is described as a counterexample.

Ladder (``compile.compile_feature``): deterministic binding -> enumerative search -> this rung, called only for
what the earlier rungs leave unresolved (or alone, in Phase 3 Stage 2's model-only mode).

One rung run, at most ``max_rounds`` model calls:
1. **Context** (``select_context``): the hook's anchor functions and the files that hold them plus the files that
   define the spec's API owners, rendered whole and trimmed to a token budget by dropping whole functions furthest
   (in lines) from the anchors; never mid-function. What was dropped is recorded.
2. **Prompt**: the rendered instruction, the spec (compact YAML), the context, and the edit format. Mechanically
   leak-checked against forbidden lines (a replay's commit message, diff and changed tests) before it is sent.
3. **Edits** (``parse_edits``): strict SEARCH/REPLACE blocks. Malformed output is a failed round.
4. **Apply** (``apply_edits``): every SEARCH text must occur exactly once in the current file. A miss is a failed
   round. The patch is ``git diff`` against a pristine checkout (``compile.git_diff_patch``).
5. **Counterexample loop**: the interpreter-derived tests (public and hidden) run locally. On failure only the first
   failing case goes back (the hook describes it: invocation, the interpreter's expected outcome, the actual
   outcome); never test source and never the list of tests.
6. **Acceptance**: every interpreter-derived test passes. (Regression of the repository's own suite is checked by
   the caller: the replay harness or the task pipeline.)
"""

from __future__ import annotations

import ast
import hashlib
import os
import py_compile
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Protocol

CHARS_PER_TOKEN = 3  # the drafting client's conservative estimate (repoforge.drafting.base.estimate_tokens)
CONTEXT_TOKENS = 22000  # P3-D4: context budget (estimated tokens); see DECISIONS
OUTPUT_TOKENS = 6000
MAX_ROUNDS = 4

SYSTEM = (
    "You are an expert Python developer working in an existing repository. You change the repository's source code "
    "so that it implements a specified behaviour exactly. You answer only with edit blocks in the required format, "
    "and nothing else."
)

FORMAT = """\
Answer with edit blocks and nothing else. Start with a FILE line; it applies to every block after it until the
next FILE line:

FILE: <path, exactly as shown in a "### <path>" header above>
<<<<<<< SEARCH
<lines copied exactly from that file, including indentation; enough lines to be unique in the file>
=======
<the lines that replace them>
>>>>>>> REPLACE
<<<<<<< SEARCH
<another block for the same file>
=======
<its replacement>
>>>>>>> REPLACE

Rules: the SEARCH text must appear exactly once in the current file. Copy it character for character from the
code shown (never from a line marked "# [omitted"). Keep blocks small. To insert code, SEARCH an existing line and
repeat it in REPLACE together with the new lines. Do not write explanations, comments to the reader, tests or
Markdown fences.
"""


# --- edits ---------------------------------------------------------------------------------------------------


class ParseError(ValueError):
    """The model's answer is not in the edit format."""


class ApplyError(ValueError):
    """An edit does not apply to the current file."""


class SyntaxCheckError(ValueError):
    """The edits apply, but leave a Python file that does not parse (P3-D19)."""


def check_syntax(before: dict[str, str], after: dict[str, str]) -> None:
    """Raise SyntaxCheckError if a ``.py`` file the edits changed no longer parses. Such a file is never kept as the
    next round's source: the context selector parses it, and the tests could only report an import error."""
    for path in sorted(after):
        if not path.endswith(".py") or after[path] == before.get(path):
            continue
        try:
            ast.parse(after[path])
        except SyntaxError as exc:
            raise SyntaxCheckError(f"after your edits {path} does not parse: line {exc.lineno}: {exc.msg}") from None


@dataclass(frozen=True)
class Edit:
    path: str
    search: str
    replace: str


def parse_edits(text: str, allowed: set[str] | None = None) -> list[Edit]:
    """Strict parse (P3-D12). A ``FILE:`` line applies to every block after it until the next ``FILE:`` line.
    Any other non-blank line outside a block, a block before any FILE line, an unknown path, an unterminated block,
    an empty SEARCH or no block at all is a ParseError."""
    body = text.replace("\r\n", "\n").strip("\n")
    if body.startswith("```"):  # a single surrounding fence is tolerated (it carries no content)
        fenced = body.split("\n")
        if fenced[-1].strip() == "```":
            body = "\n".join(fenced[1:-1])
    edits: list[Edit] = []
    path: str | None = None
    lines = body.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.startswith("FILE:"):
            path = line[len("FILE:"):].strip()
            if not path or " " in path:
                raise ParseError(f"malformed FILE line: {line[:120]!r}")
            if allowed is not None and path not in allowed:
                raise ParseError(f"edit for a file not shown in the context: {path!r}")
            i += 1
            continue
        if line.rstrip() == "<<<<<<< SEARCH":
            if path is None:
                raise ParseError("an edit block before any FILE line")
            j = i + 1
            while j < len(lines) and lines[j].rstrip() != "=======":
                j += 1
            k = j + 1
            while k < len(lines) and lines[k].rstrip() != ">>>>>>> REPLACE":
                k += 1
            if j >= len(lines) or k >= len(lines):
                raise ParseError(f"unterminated edit block for {path}")
            search, replace = "\n".join(lines[i + 1:j]), "\n".join(lines[j + 1:k])
            if not search.strip():
                raise ParseError(f"empty SEARCH text for {path}")
            edits.append(Edit(path, search, replace))
            i = k + 1
            continue
        raise ParseError(f"text outside an edit block: {line.strip()[:120]!r}")
    if not edits:
        raise ParseError("no edit block found")
    return edits


def apply_edits(files: dict[str, str], edits: list[Edit]) -> dict[str, str]:
    """Apply edits in order to a copy of ``files``. Each SEARCH text must occur exactly once."""
    out = dict(files)
    for n, e in enumerate(edits, 1):
        if e.path not in out:
            raise ApplyError(f"edit {n}: unknown file {e.path}")
        text = out[e.path]
        count = text.count(e.search)
        if count == 0:
            raise ApplyError(f"edit {n} ({e.path}): the SEARCH text does not occur in the current file")
        if count > 1:
            raise ApplyError(f"edit {n} ({e.path}): the SEARCH text occurs {count} times; it must be unique")
        out[e.path] = text.replace(e.search, e.replace, 1)
    return out


# --- context -------------------------------------------------------------------------------------------------


@dataclass
class Context:
    text: str
    files: list[str]
    anchors: list[str]
    dropped: list[str] = field(default_factory=list)
    tokens: int = 0


def _functions(source: str) -> list[tuple[str, int, int, int]]:
    """(qualname, first line incl. decorators, last line, indent) of every module-level function and method."""
    out = []
    tree = ast.parse(source)
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            start = min([d.lineno for d in node.decorator_list] + [node.lineno])
            out.append((node.name, start, node.end_lineno or node.lineno, 0))
        elif isinstance(node, ast.ClassDef):
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    start = min([d.lineno for d in sub.decorator_list] + [sub.lineno])
                    out.append((f"{node.name}.{sub.name}", start, sub.end_lineno or sub.lineno, sub.col_offset))
    return out


def select_context(files: dict[str, str], anchors: list[tuple[str, str]], budget_tokens: int = CONTEXT_TOKENS,
                   order: list[str] | None = None) -> Context:
    """Render ``files`` whole, then drop whole functions furthest from the anchors until the budget holds.

    Distance of a function: 0 for an anchor; else the line distance to the nearest anchor in the same file; a
    function in a file with no anchor is dropped before any function in a file with one (then by size). A dropped
    function leaves a one-line ``# [omitted: <qualname>, N lines]`` marker at its indentation."""
    order = order or sorted(files)
    spans: dict[str, list[tuple[str, int, int, int]]] = {f: _functions(files[f]) for f in order}
    anchor_names = {(f, q) for f, q in anchors}
    cands = []
    for f in order:
        fa = [(s, e) for q, s, e, _i in spans[f] if (f, q) in anchor_names]
        for q, s, e, ind in spans[f]:
            if (f, q) in anchor_names:
                continue
            if fa:
                dist = min(min(abs(s - as_), abs(e - ae)) for as_, ae in fa)
            else:
                dist = 10 ** 7 + (e - s)
            cands.append((dist, f, q, s, e, ind))
    cands.sort(key=lambda c: (-c[0], c[1], c[3]))
    dropped: dict[str, list[tuple[int, int, int, str]]] = {f: [] for f in order}

    def render() -> str:
        parts = []
        for f in order:
            lines = files[f].split("\n")
            cut = sorted(dropped[f])
            out: list[str] = []
            i = 1
            for s, e, ind, q in cut:
                out += lines[i - 1:s - 1]
                out.append(" " * ind + f"# [omitted: {q}, {e - s + 1} lines]")
                i = e + 1
            out += lines[i - 1:]
            parts.append(f"### {f}\n" + "\n".join(out).rstrip("\n") + "\n")
        return "\n".join(parts)

    text = render()
    names: list[str] = []
    k = 0
    while len(text) // CHARS_PER_TOKEN > budget_tokens and k < len(cands):
        # drop in batches of 8 for speed; the order is fixed, so the result is deterministic
        for dist, f, q, s, e, ind in cands[k:k + 8]:
            dropped[f].append((s, e, ind, q))
            names.append(f"{f}::{q}")
        k += 8
        text = render()
    return Context(text=text, files=list(order), anchors=[f"{f}::{q}" for f, q in anchors], dropped=names,
                   tokens=len(text) // CHARS_PER_TOKEN)


# --- leak check ----------------------------------------------------------------------------------------------


def leak_check(prompt: str, forbidden: list[str], min_len: int = 16) -> list[str]:
    """Forbidden lines (whitespace-normalised, at least ``min_len`` characters) that occur in the prompt."""
    norm = " ".join(prompt.split())
    hits = []
    for line in forbidden:
        t = " ".join(line.split())
        if len(t) >= min_len and t in norm:
            hits.append(t[:120])
    return sorted(set(hits))


# --- the rung ------------------------------------------------------------------------------------------------


class Hooks(Protocol):
    def context(self, feature: Any, files: dict[str, str], checkout: Path) -> tuple[list[str], list[tuple[str, str]]]:
        """(context files, anchor (file, qualname) pairs) for the feature at this checkout."""

    def instruction(self, feature: Any, cases: list[Any]) -> str: ...

    def spec_text(self, feature: Any) -> str: ...

    def tests(self, feature: Any) -> tuple[str, Any]:
        """(the full interpreter-derived test module, an opaque handle for ``counterexample``)."""

    def counterexample(self, feature: Any, handle: Any, test: str, failure: list[str]) -> str: ...


@dataclass
class RungResult:
    accepted: bool
    files: dict[str, str] | None  # the accepted files (changed ones only), or None
    rounds: int = 0
    calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    seconds: float = 0.0
    prompt_sha256: list[str] = field(default_factory=list)
    leak_checks: list[dict[str, Any]] = field(default_factory=list)
    log: list[dict[str, Any]] = field(default_factory=list)
    context: dict[str, Any] = field(default_factory=dict)
    stopped: str = ""


def run_tests(checkout_src: Path, files: dict[str, str], test_src: str, src_rel: Callable[[str], str],
              config: Path | None = None, timeout: int = 600) -> tuple[bool, str, list[str]]:
    """Copy the package root to a temp dir, overlay ``files``, run pytest on ``test_src``.
    Returns (passed, first failing test name, its failure lines)."""
    work = Path(tempfile.mkdtemp(prefix="research-llm-"))
    try:
        shutil.copytree(checkout_src, work / "src", ignore=shutil.ignore_patterns(".git", "tests", "docs"))
        (work / "pyproject.toml").write_text("[tool.pytest.ini_options]\n", encoding="utf-8")
        for rel, text in files.items():
            target = work / "src" / src_rel(rel)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8", newline="\n")
            try:
                py_compile.compile(str(target), doraise=True)
            except py_compile.PyCompileError as exc:
                return False, "<compile>", [f"SyntaxError in {rel}: {str(exc.msg)[-400:]}"]
        (work / "test_spec.py").write_text(test_src, encoding="utf-8", newline="\n")
        env = {**os.environ, "PYTHONPATH": str(work / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-c", str(work / "pyproject.toml"), "--rootdir", str(work),
             "-p", "no:cacheprovider", "-p", "no:randomly", "-q", "-x", "--tb=short", "-rf",
             str(work / "test_spec.py")], capture_output=True, timeout=timeout, env=env, cwd=work)
        out = (proc.stdout + proc.stderr).decode("utf-8", "replace")
        if proc.returncode == 0:
            return True, "", []
        return False, *first_failure(out)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def first_failure(out: str) -> tuple[str, list[str]]:
    """The first failing test's name and its assertion lines (pytest's ``E`` lines; never source lines)."""
    m = re.search(r"^FAILED \S*?::(\S+)", out, re.M)
    name = m.group(1) if m else "<collection>"
    lines = [ln[1:].strip() for ln in out.splitlines() if ln.startswith("E ")]
    if not lines:
        tail = [ln for ln in out.splitlines() if "Error" in ln or "error" in ln]
        lines = tail[-6:]
    return name, lines[:40]


def run_rung(*args: Any, **kwargs: Any) -> RungResult:
    """The counterexample-guided loop (:func:`_run_rung`). With ``REPOFORGE_TRACE=1`` each sent round's verdict is
    also attached to the model call that produced it; tracing only reads the result."""
    res = _run_rung(*args, **kwargs)
    from repoforge import trace

    if trace.enabled():
        from repoforge.trace.live import rounds

        rounds(res.prompt_sha256, res.log)
    return res


def _log_round(res: "RungResult", sent: str, entry: dict[str, Any]) -> None:
    """One round of the code rung: its log entry, and (with capture on) a record of the round with the feedback
    that was sent back to the model (the first failing case, or why the previous answer was rejected)."""
    res.log.append(entry)
    from repoforge.stepper import capture

    capture.record("model.round", **entry, feedback_sent=sent or None)


def _run_rung(feature: Any, hooks: Hooks, model: Any, pristine: dict[str, str], checkout: Path,
             checkout_src: Path, src_rel: Callable[[str], str], *, stage: str, attempt: str,
             max_rounds: int = MAX_ROUNDS, forbidden: list[str] | None = None,
             start: dict[str, str] | None = None, task_note: str = "",
             budget_tokens: int = CONTEXT_TOKENS) -> RungResult:
    """The counterexample-guided loop. ``start``: files to begin from (default ``pristine``; Stage 3 starts from
    the reference patch). Only ``files`` that differ from ``pristine`` are returned."""
    from repoforge.synth.cases import derive_cases

    res = RungResult(accepted=False, files=None)
    current = dict(start or pristine)
    ctx_files, anchors = hooks.context(feature, current, checkout)
    cases = derive_cases(feature)
    instruction = hooks.instruction(feature, cases)
    spec = hooks.spec_text(feature)
    test_src, handle = hooks.tests(feature)
    feedback = ""
    own = ""  # the model's own answers so far, whitespace-normalised (P3-D15)
    # P3-D10: the spec and its rendered instruction are allowed sources; a forbidden line they contain is the
    # spec's own wording (e.g. a dev spec quoting its commit message), not a leak from the commit
    allowed = " ".join((instruction + " " + spec).split())
    given = list(forbidden or [])
    forbidden = [x for x in given if " ".join(x.split()) not in allowed]
    res.context["forbidden_lines"] = {"given": len(given), "in_spec_or_instruction": len(given) - len(forbidden)}
    for rnd in range(1, max_rounds + 1):
        ctx = select_context({f: current[f] for f in ctx_files}, anchors, budget_tokens)
        sent = feedback  # the failing case / rejection sent back to the model in this round
        if rnd == 1:
            res.context.update(files=ctx.files, anchors=ctx.anchors, dropped=ctx.dropped, tokens=ctx.tokens)
        prompt = "\n".join([
            "# Task", "", task_note or "Change the repository so that it implements the specification below.", "",
            "## Instruction (rendered from the specification)", "", instruction.strip(), "",
            "## Specification (compact)", "", "```yaml", spec.strip(), "```", "",
            "## Current source (only these files; functions far from the relevant code are omitted)", "",
            ctx.text, "",
            *(["## Result of your previous answer", "", feedback.strip(), ""] if feedback else []),
            "## Answer format", "", FORMAT])
        # P3-D15: a line the model itself wrote in an earlier round (now shown back as edited source) is its own
        # output, not information from the commit
        hits = [h for h in leak_check(prompt, forbidden or []) if h not in own]
        res.leak_checks.append({"round": rnd, "checked_lines": len(forbidden or []), "hits": hits})
        if hits:
            res.stopped = "leak-check refused the prompt"
            _log_round(res, sent, {"round": rnd, "outcome": "not sent: leak", "hits": hits})
            return res
        sha = hashlib.sha256(f"[system]\n{SYSTEM}\n\n[user]\n{prompt}\n".encode()).hexdigest()
        if sha in res.prompt_sha256:  # temperature 0, fixed seed: the same prompt gets the same answer (P3-D7)
            res.stopped = "repeated prompt: the model would repeat its answer"
            _log_round(res, sent, {"round": rnd, "outcome": "not sent: repeated prompt"})
            return res
        reply = model.complete(SYSTEM, prompt, stage=stage, purpose="patch", attempt=f"{attempt}-r{rnd}",
                               max_output_tokens=OUTPUT_TOKENS)
        res.rounds = rnd
        res.calls += reply.calls
        res.tokens_in += reply.tokens_in
        res.tokens_out += reply.tokens_out
        res.seconds += reply.seconds
        res.prompt_sha256.append(reply.prompt_sha256)
        if reply.text is not None:
            own += " " + " ".join(reply.text.split())
        if reply.text is None:
            _log_round(res, sent, {"round": rnd, "outcome": "call failed", "error": reply.error})
            res.stopped = f"model call failed: {reply.error}"
            return res
        cut = reply.tokens_out >= OUTPUT_TOKENS  # P3-D20: the answer stopped at the output cap
        try:
            edits = parse_edits(reply.text, allowed=set(ctx_files))
            new = apply_edits(current, edits)
            check_syntax(current, new)
        except (ParseError, ApplyError, SyntaxCheckError) as exc:
            kind = ("malformed" if isinstance(exc, ParseError) else
                    "did not apply" if isinstance(exc, ApplyError) else "does not parse")
            entry = {"round": rnd, "outcome": kind, "why": str(exc)}
            if cut:
                entry["cut_at_output_cap"] = True
            _log_round(res, sent, entry)
            feedback = (f"Your previous answer was rejected ({kind}): {exc}. The source above is unchanged. "
                        "Answer again in the required format.")
            if cut:
                feedback += (f" Your answer was cut off at the output limit ({OUTPUT_TOKENS} tokens) before it "
                             "ended. Answer with the edit blocks only: no reasoning, no repeated blocks, small "
                             "SEARCH texts.")
            continue
        changed = {k: v for k, v in new.items() if v != pristine[k]}
        ok, test, failure = run_tests(checkout_src, changed, test_src, src_rel)
        if ok:
            res.accepted, res.files = True, changed
            _log_round(res, sent, {"round": rnd, "outcome": "accepted", "edits": len(edits)})
            return res
        current = new
        cex = hooks.counterexample(feature, handle, test, failure)
        _log_round(res, sent, {"round": rnd, "outcome": "tests failed", "edits": len(edits), "first_failure": test})
        feedback = ("Your previous edits were applied; the source above includes them. The tests derived from the "
                    "specification still fail. The first failing case:\n\n" + cex +
                    "\n\nFix the code (you may change any of your earlier edits).")
    res.stopped = f"no accepted patch in {max_rounds} rounds"
    return res
