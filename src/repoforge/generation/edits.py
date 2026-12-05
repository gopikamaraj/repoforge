"""Apply a model's code edits in memory, then write the patch with difflib.

Models are poor at writing unified diffs by hand (line numbers, context, hunk counts) and at
quoting existing code exactly, so the implementer and the adversary return **whole replacement
blocks** instead, and code turns them into a unified diff against the pin:
  * ``replace_symbol``: the complete new source of a top-level function, class or module-level
    assignment/import, or of a method or class attribute (``Class.method``, ``Class.attr``);
  * ``insert_after_symbol``: a complete new block inserted after a symbol, at its indentation;
  * ``create_file``: a new file (it must not exist).

``replace_text`` (an exact snippet of existing text) still exists for code and unit tests, but is
not offered to models: in Step 3 run 2 the most common implementer failure was a quoted snippet
that did not occur in the file.

Edits apply to a ``Tree``: the pinned checkout on disk plus an in-memory overlay, so candidate
drafts (best-of-N) are applied, compiled and diffed without touching the checkout. Source given
for a symbol is dedented and re-indented to the symbol's column, so a model does not have to get
class indentation right. Every failure raises ``EditError`` with a message precise enough to feed
back to the model in a repair round.
"""

from __future__ import annotations

import ast
import difflib
import re
import subprocess
import textwrap
from pathlib import Path, PurePosixPath
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class EditError(Exception):
    pass


class Edit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    op: Literal["replace_symbol", "insert_after_symbol", "replace_text", "create_file"]
    path: str = Field(description="Repository-relative path, e.g. src/pkg/module.py")
    symbol: str | None = Field(default=None, description="For *_symbol ops: 'name' or 'Class.method'")
    old: str | None = Field(default=None, description="For replace_text: the exact existing text (unique)")
    new: str = Field(description="The new source text")


# Model-facing schema: one object per operation, so structured output enforces each one's required fields.
class _E(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str = Field(description="Repository-relative path, e.g. src/pkg/module.py")


class ReplaceSymbol(_E):
    op: Literal["replace_symbol"]
    symbol: str = Field(min_length=1, description="bare name, e.g. 'pass_obj', 'Option.get_default' or 'Class.attr'")
    new: str = Field(description="the COMPLETE new source of the symbol (whole function, method, class or statement)")


class InsertAfterSymbol(_E):
    op: Literal["insert_after_symbol"]
    symbol: str = Field(min_length=1, description="bare name of the symbol to insert after")
    new: str = Field(description="complete new block(s) to insert, at the symbol's indentation level")


class ReplaceText(_E):
    op: Literal["replace_text"]
    old: str = Field(min_length=1, description="exact existing text that occurs once in the file")
    new: str = Field(description="replacement text")


class CreateFile(_E):
    op: Literal["create_file"]
    new: str = Field(description="full content of the new file")


# Offered to models: whole blocks only (see the module docstring).
ModelEdit = ReplaceSymbol | InsertAfterSymbol | CreateFile


def as_edit(m: BaseModel) -> Edit:
    if isinstance(m, Edit):
        return m
    return Edit(op=m.op, path=m.path, symbol=getattr(m, "symbol", None), old=getattr(m, "old", None),  # type: ignore[attr-defined]
                new=m.new)  # type: ignore[attr-defined]


# --- the tree edits apply to ---------------------------------------------------------------

class Tree:
    """Files of a pinned checkout plus in-memory changes. Paths are repository-relative POSIX."""

    def __init__(self, root: Path, changed: dict[str, str] | None = None) -> None:
        self.root = Path(root)
        self.changed: dict[str, str] = dict(changed or {})

    def original(self, rel: str) -> str | None:
        p = self.root / rel
        return p.read_bytes().decode("utf-8") if p.is_file() else None

    def exists(self, rel: str) -> bool:
        return rel in self.changed or (self.root / rel).is_file()

    def read(self, rel: str) -> str:
        if rel in self.changed:
            return self.changed[rel]
        text = self.original(rel)
        if text is None:
            raise EditError(f"file {rel!r} does not exist")
        return text

    def write(self, rel: str, text: str) -> None:
        self.changed[rel] = text

    def modules(self, package_dir: str) -> list[str]:
        """Top-level ``*.py`` files of a package directory, on disk or new in the overlay."""
        on_disk = {f"{package_dir}/{p.name}" for p in (self.root / package_dir).glob("*.py")}
        depth = package_dir.count("/") + 1
        new = {r for r in self.changed if r.startswith(package_dir + "/") and r.count("/") == depth and r.endswith(".py")}
        return sorted(on_disk | new)

    def copy(self) -> Tree:
        return Tree(self.root, self.changed)

    def flush(self) -> None:
        """Write the overlay to disk (LF, UTF-8)."""
        for rel, text in self.changed.items():
            target = self.root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(text.encode("utf-8"))


def unified_diff(tree: Tree) -> bytes:
    """A ``git apply``-compatible unified diff (difflib) of the overlay against the files on disk."""
    out: list[str] = []
    for rel in sorted(tree.changed):
        old, new = tree.original(rel), tree.changed[rel]
        if old == new:
            continue
        out.append(f"diff --git a/{rel} b/{rel}\n")
        if old is None:
            out.append("new file mode 100644\n")
        hunks = difflib.unified_diff((old or "").splitlines(keepends=True), new.splitlines(keepends=True),
                                     fromfile=f"a/{rel}" if old is not None else "/dev/null", tofile=f"b/{rel}", n=3)
        for line in hunks:
            out.append(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n")
    return "".join(out).encode("utf-8")


def _first_line(n: ast.stmt) -> int:
    return min([n.lineno, *(d.lineno for d in getattr(n, "decorator_list", []))])


def changed_symbols(tree: Tree) -> dict[str, list[str]]:
    """For each changed Python file: the innermost functions/methods (or classes, or ``<line N>``
    module-level statements) whose new source contains a changed line. Import lines are skipped."""
    found: dict[str, list[str]] = {}
    for rel in sorted(tree.changed):
        old, new = tree.original(rel) or "", tree.changed[rel]
        if not rel.endswith(".py") or old == new:
            continue
        sm = difflib.SequenceMatcher(a=old.split("\n"), b=new.split("\n"), autojunk=False)
        changed = {j + 1 for tag, _i1, _i2, j1, j2 in sm.get_opcodes() if tag != "equal"
                   for j in range(j1, max(j2, j1 + 1))}
        try:
            parsed = ast.parse(new)
        except SyntaxError:
            continue
        names: list[str] = []
        for n in parsed.body:
            first, last = _first_line(n), n.end_lineno or n.lineno
            hit = {ln for ln in changed if first <= ln <= last}
            if not hit or isinstance(n, (ast.Import, ast.ImportFrom)):
                continue
            if isinstance(n, ast.ClassDef):
                methods = [m for m in n.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))
                           and any(_first_line(m) <= ln <= (m.end_lineno or m.lineno) for ln in hit)]
                inside = {ln for m in methods for ln in hit if _first_line(m) <= ln <= (m.end_lineno or m.lineno)}
                if methods and inside == hit:
                    names += [f"{n.name}.{m.name}" for m in methods]
                else:
                    names.append(n.name)
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                names.append(n.name)
            else:
                names.append(f"<line {n.lineno}>")
        found[rel] = names
    return found


def symbol_source(text: str, symbol: str) -> str:
    """The source of a symbol (with decorators); ``<line N>`` names the top-level statement at line N."""
    parsed = ast.parse(text)
    lines = text.split("\n")
    if symbol.startswith("<line "):
        ln = int(symbol[6:-1])
        node = next(n for n in parsed.body if n.lineno == ln)
        return "\n".join(lines[node.lineno - 1 : node.end_lineno or node.lineno])
    first, last, _ = _span(parsed, symbol)
    return "\n".join(lines[first - 1 : last])


# --- applying edits ------------------------------------------------------------------------

def _hoist_imports(text: str, snippet: str) -> tuple[str, str]:
    """Move import lines a model put at the top of a symbol's source into the module's import block.
    ``from __future__`` lines are dropped (they must stay first in the file and already are)."""
    body = textwrap.dedent(snippet.replace("\r\n", "\n")).strip("\n")
    try:
        nodes = ast.parse(body).body
    except SyntaxError:
        return text, snippet
    lead = []
    for n in nodes:
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            lead.append(n)
        else:
            break
    if not lead:
        return text, snippet
    src_lines = body.split("\n")
    imports = ["\n".join(src_lines[n.lineno - 1 : n.end_lineno]) for n in lead
               if not (isinstance(n, ast.ImportFrom) and n.module == "__future__")]
    rest = "\n".join(src_lines[(lead[-1].end_lineno or lead[-1].lineno):])
    file_lines = text.split("\n")
    tree = ast.parse(text)
    last = max((n.end_lineno or n.lineno for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))), default=0)
    new_imports = [imp for imp in imports if imp not in file_lines]
    file_lines[last:last] = new_imports
    return "\n".join(file_lines), rest


_SYMBOL = re.compile(r"^\s*(?:async\s+)?(?:def|class)\s+([A-Za-z_]\w*)")


def normalise_symbol(symbol: str) -> str:
    """Accept the forms models actually write: 'name', 'Class.method', 'path::Class.method',
    'def name(...)', 'class Name(...)'."""
    s = symbol.strip().split("::")[-1].strip()
    if m := _SYMBOL.match(s):
        return m.group(1)
    if s.startswith(("from ", "import ")):  # an import line: anchor on the last name it binds
        return re.findall(r"[A-Za-z_]\w*", s)[-1]
    return s.split("(")[0].strip()


def top_symbols(text: str) -> list[str]:
    """Names a model may use as symbols in a file (top-level defs/classes and class methods)."""
    out: list[str] = []
    for n in ast.parse(text).body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.append(n.name)
        elif isinstance(n, ast.ClassDef):
            out.append(n.name)
            out += [f"{n.name}.{m.name}" for m in n.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]
    return out


def _assigned(n: ast.stmt) -> list[str]:
    if isinstance(n, (ast.Assign, ast.AnnAssign)):
        targets = n.targets if isinstance(n, ast.Assign) else [n.target]
        return [t.id for t in targets if isinstance(t, ast.Name)]
    return []


def _span(tree: ast.Module, symbol: str) -> tuple[int, int, int]:
    """(first line incl. decorators, last line, column) of a symbol, 1-based lines."""
    parts = normalise_symbol(symbol).split(".")
    body: list[ast.stmt] = tree.body
    node: ast.AST | None = None
    for depth, part in enumerate(parts):
        node = next((n for n in body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                     and n.name == part), None)
        if node is None and depth > 0 and depth == len(parts) - 1:
            # a class attribute ('Class.attr') is a valid symbol: its whole assignment statement
            for n in body:
                if part in _assigned(n):
                    return n.lineno, n.end_lineno or n.lineno, n.col_offset
        if node is None:
            if len(parts) == 1:
                # a top-level import or assignment that binds the name is a valid anchor too
                for n in tree.body:
                    bound = ([a.asname or a.name.split(".")[0] for a in n.names]
                             if isinstance(n, (ast.Import, ast.ImportFrom)) else _assigned(n))
                    if part in bound:
                        return n.lineno, n.end_lineno or n.lineno, n.col_offset
            raise EditError(f"symbol {symbol!r} not found (looked for {part!r})")
        body = node.body if isinstance(node, ast.ClassDef) else []
    assert isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    return _first_line(node), node.end_lineno or node.lineno, node.col_offset


def _indent(code: str, col: int) -> list[str]:
    body = textwrap.dedent(code.replace("\r\n", "\n")).strip("\n")
    return [(" " * col + ln) if ln.strip() else "" for ln in body.split("\n")]


WORKDIR_PREFIXES = ("/app/", "./")  # the task instruction names /app; models echo it back


def normalise_path(rel: str) -> str:
    for prefix in WORKDIR_PREFIXES:
        if rel.startswith(prefix):
            return rel[len(prefix):]
    return rel


def safe_path(root: Path, rel: str, allowed_prefixes: tuple[str, ...]) -> Path:
    p = PurePosixPath(rel)
    if p.is_absolute() or ".." in p.parts or "\\" in rel:
        raise EditError(f"path {rel!r} must be relative and inside the repository")
    if not any(rel == a or rel.startswith(a.rstrip("/") + "/") for a in allowed_prefixes):
        raise EditError(f"path {rel!r} is outside the editable source tree {list(allowed_prefixes)}")
    return root / rel


def apply_edits(root: Path | Tree, edits: list[Any], allowed_prefixes: tuple[str, ...]) -> list[str]:
    """Apply edits in order to a ``Tree`` (or, given a path, to that checkout on disk). Returns the
    touched paths. Python results must compile; on any failure the tree is left unchanged."""
    tree = root if isinstance(root, Tree) else Tree(root)
    work = tree.copy()
    touched: list[str] = []
    for i, raw in enumerate(edits, 1):
        e = as_edit(raw)
        e = e.model_copy(update={"path": normalise_path(e.path)})
        where = f"edit {i} ({e.op} {e.path}{' ' + e.symbol if e.symbol else ''})"
        safe_path(work.root, e.path, allowed_prefixes)
        if e.op == "create_file":
            if work.exists(e.path):
                raise EditError(f"{where}: file already exists; edit it instead")
            text = e.new.replace("\r\n", "\n").rstrip("\n") + "\n"
        else:
            if not work.exists(e.path):
                raise EditError(f"{where}: file does not exist")
            text = work.read(e.path)
            if e.op == "replace_text":
                if not e.old:
                    raise EditError(f"{where}: 'old' is required")
                n = text.count(e.old)
                if n != 1:
                    raise EditError(f"{where}: 'old' must occur exactly once in the file, found {n} times")
                text = text.replace(e.old, e.new)
            elif e.op == "insert_after_symbol" and not e.symbol:
                # no anchor given: append at the end of the module
                text = text.rstrip("\n") + "\n\n\n" + "\n".join(_indent(e.new, 0)) + "\n"
            else:
                if not e.symbol:
                    raise EditError(f"{where}: 'symbol' is required")
                if e.path.endswith(".py"):
                    try:
                        text, snippet = _hoist_imports(text, e.new)
                    except SyntaxError as exc:
                        raise EditError(f"{where}: the file no longer parses after earlier edits: {exc}") from None
                    e = e.model_copy(update={"new": snippet})
                try:
                    parsed = ast.parse(text)
                except SyntaxError as exc:
                    raise EditError(f"{where}: the file no longer parses after earlier edits: {exc}") from None
                try:
                    first, last, col = _span(parsed, e.symbol)
                except EditError as exc:
                    names = top_symbols(text)
                    hint = (" To ADD a new function or class, use op 'insert_after_symbol' with an existing symbol "
                            "as the anchor and the complete new definition as 'new'."
                            if e.op == "replace_symbol" else "")
                    raise EditError(f"{where}: {exc}.{hint} Symbols in {e.path} include: "
                                    f"{', '.join(names[:80])}") from None
                lines = text.split("\n")
                new = _indent(e.new, col)
                if e.op == "replace_symbol":
                    lines[first - 1 : last] = new
                else:
                    lines[last:last] = ["", *new] if col else ["", "", *new]
                text = "\n".join(lines)
        if e.path.endswith(".py"):  # checked before keeping: a failed edit leaves the tree unchanged
            try:
                compile(text, e.path, "exec")
            except SyntaxError as exc:
                raise EditError(f"{where}: result does not compile: {exc.msg} at line {exc.lineno}: "
                                f"{(exc.text or '').strip()}") from None
        work.write(e.path, text)
        if e.path not in touched:
            touched.append(e.path)
    tree.changed = work.changed
    if not isinstance(root, Tree):
        tree.flush()
    return touched


def ensure_exports(root: Path | Tree, package_dir: str, names: list[str]) -> list[str]:
    """Re-export new top-level names from the package ``__init__.py`` when an edit defined them in a
    submodule but forgot the export. Uses the file's own style (``from .mod import X as X`` or
    ``from .mod import X``). Returns the lines added (recorded in the attempt; deterministic code)."""
    tree = root if isinstance(root, Tree) else Tree(root)
    init_rel = f"{package_dir}/__init__.py"
    if not tree.exists(init_rel):
        return []
    text = tree.read(init_rel)
    parsed = ast.parse(text)
    bound = {a.asname or a.name for n in parsed.body if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
    bound |= {n.name for n in parsed.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    style_as = " as " in text
    added: list[str] = []
    lines = text.split("\n")
    for name in names:
        if name in bound:
            continue
        owner = None
        for rel in tree.modules(package_dir):
            stem = rel.rsplit("/", 1)[-1][:-3]
            if stem.startswith("__"):
                continue
            try:
                body = ast.parse(tree.read(rel)).body
            except SyntaxError:
                continue
            if any(isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name == name for n in body):
                owner = stem
                break
        if owner is None:
            continue
        line = f"from .{owner} import {name} as {name}" if style_as else f"from .{owner} import {name}"
        same = [i for i, ln in enumerate(lines) if ln.startswith(f"from .{owner} import ")]
        at = (max(same) + 1) if same else next((i for i, ln in enumerate(lines) if ln.startswith("from .")), 0)
        lines.insert(at, line)
        added.append(line)
        bound.add(name)
    if added:
        tree.write(init_rel, "\n".join(lines))
        if not isinstance(root, Tree):
            tree.flush()
    return added


# --- git helpers (checkouts, and the git-based diff the unit tests compare against) -----------

def git(root: Path, *args: str, input_bytes: bytes | None = None) -> bytes:
    proc = subprocess.run(["git", "-C", str(root), "-c", "core.autocrlf=false", *args],  # noqa: S603,S607
                          capture_output=True, input=input_bytes, check=False)
    if proc.returncode != 0:
        raise EditError(f"git {' '.join(args[:2])} failed: {proc.stderr.decode('utf-8', 'replace')[-600:]}")
    return proc.stdout


def checkout(clone: Path, commit: str, dest: Path) -> Path:
    """A private LF checkout of ``commit`` (shared object store, so it is fast and small)."""
    if dest.exists():
        raise EditError(f"checkout target exists: {dest}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(["git", "-c", "core.autocrlf=false", "clone", "-q", "--shared", "--no-checkout",  # noqa: S603,S607
                           str(clone.resolve()), str(dest)], capture_output=True, check=False)
    if proc.returncode != 0:
        raise EditError(f"git clone failed: {proc.stderr.decode('utf-8', 'replace')[-600:]}")
    git(dest, "config", "core.autocrlf", "false")
    git(dest, "checkout", "-q", "--detach", commit)
    return dest


def diff(root: Path) -> bytes:
    """``git diff`` of the working tree against HEAD, new files included."""
    git(root, "add", "-A", "-N")
    return git(root, "diff", "--no-color", "--no-ext-diff", "HEAD")


def reset(root: Path) -> None:
    git(root, "reset", "-q", "--hard", "HEAD")
    git(root, "clean", "-q", "-fdx")


def apply_patch(root: Path, patch: bytes) -> None:
    if patch.strip():
        git(root, "apply", "--whitespace=nowarn", "-", input_bytes=patch)
