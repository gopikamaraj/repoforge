"""libcst edits addressed by AST anchors (class / function names plus an anchor rule). No string surgery:
every target file is parsed with libcst, changed as a tree, and printed back.

Code *snippets* (the bindings' templates after their holes are filled) are parsed with libcst too, so a
snippet that does not parse is rejected before any file is touched.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import libcst as cst


class AnchorError(LookupError):
    pass


class _NoIndentBlankLines(cst.CSTTransformer):
    """Blank lines inside inserted snippets carry no indentation (no trailing whitespace in the patch)."""

    def leave_EmptyLine(self, original: cst.EmptyLine, updated: cst.EmptyLine) -> cst.EmptyLine:
        return updated.with_changes(indent=False) if updated.comment is None else updated


def _stmts(source: str, blank: int = 0) -> list[cst.BaseStatement]:
    body = list(cst.parse_module(source).visit(_NoIndentBlankLines()).body)
    if blank:
        body = [n.with_changes(leading_lines=[cst.EmptyLine(indent=False)] * blank)
                if isinstance(n, (cst.ClassDef, cst.FunctionDef)) else n for n in body]
        body[0] = body[0].with_changes(leading_lines=[cst.EmptyLine(indent=False)] * blank)
    return body


def _find_class(body: list, name: str) -> tuple[int, cst.ClassDef]:
    for i, node in enumerate(body):
        if isinstance(node, cst.ClassDef) and node.name.value == name:
            return i, node
    raise AnchorError(f"class {name} not found")


def _find_func(body: list, name: str) -> tuple[int, cst.FunctionDef]:
    """The function named ``name``; with ``typing.overload`` stubs, the last definition (the implementation, the
    one Python keeps at runtime; Phase 2 Stage 5)."""
    hit = None
    for i, node in enumerate(body):
        if isinstance(node, cst.FunctionDef) and node.name.value == name:
            hit = (i, node)
    if hit is None:
        raise AnchorError(f"function {name} not found")
    return hit


def _with_class_body(mod: cst.Module, cls: str, fn: Callable[[list], list]) -> cst.Module:
    body = list(mod.body)
    i, node = _find_class(body, cls)
    inner = list(node.body.body)
    node = node.with_changes(body=node.body.with_changes(body=fn(inner)))
    body[i] = node
    return mod.with_changes(body=body)


def _with_method_body(mod: cst.Module, cls: str, meth: str, fn: Callable[[list], list]) -> cst.Module:
    def on_class(inner: list) -> list:
        j, f = _find_func(inner, meth)
        fbody = list(f.body.body)
        inner[j] = f.with_changes(body=f.body.with_changes(body=fn(fbody)))
        return inner
    return _with_class_body(mod, cls, on_class)


# --- edits ---------------------------------------------------------------------------------------


@dataclass
class Edit:
    path: str  # repository-relative file
    describe: str = ""

    def apply(self, mod: cst.Module) -> cst.Module:  # pragma: no cover - interface
        raise NotImplementedError


@dataclass
class AddImport(Edit):
    statement: str = ""

    def apply(self, mod: cst.Module) -> cst.Module:
        code = mod.code
        if any(line.strip() == self.statement for line in code.splitlines()):
            return mod
        new = _stmts(self.statement + "\n")[0]
        body = list(mod.body)
        last = 0
        for i, node in enumerate(body):
            if isinstance(node, cst.SimpleStatementLine) and isinstance(node.body[0], (cst.Import, cst.ImportFrom)):
                imp = node.body[0]
                if isinstance(imp, cst.ImportFrom) and imp.relative:
                    break  # stdlib imports come before the package's relative imports
                last = i + 1
        body.insert(last, new)
        return mod.with_changes(body=body)


@dataclass
class AddSortedReexport(Edit):
    """``from .<module> import Name as Name`` placed in case-insensitive order among its siblings."""

    module: str = ""
    name: str = ""

    def apply(self, mod: cst.Module) -> cst.Module:
        body = list(mod.body)
        sibling: list[tuple[int, str]] = []
        for i, node in enumerate(body):
            if isinstance(node, cst.SimpleStatementLine) and isinstance(node.body[0], cst.ImportFrom):
                imp = node.body[0]
                mname = imp.module.value if isinstance(imp.module, cst.Name) else None
                if imp.relative and mname == self.module and not isinstance(imp.names, cst.ImportStar):
                    sibling.append((i, imp.names[0].name.value))
        if not sibling:
            raise AnchorError(f"no 'from .{self.module} import' lines")
        pos = next((i for i, n in sibling if n.lower() > self.name.lower()), sibling[-1][0] + 1)
        body.insert(pos, _stmts(f"from .{self.module} import {self.name} as {self.name}\n")[0])
        return mod.with_changes(body=body)


@dataclass
class AddTopLevel(Edit):
    """Insert top-level statements (classes, helpers, constants) after an anchor class."""

    after_class: str = ""
    source: str = ""

    def apply(self, mod: cst.Module) -> cst.Module:
        body = list(mod.body)
        i, _ = _find_class(body, self.after_class)
        new = _stmts(self.source, blank=2)
        body[i + 1:i + 1] = new
        return mod.with_changes(body=body)


@dataclass
class AddMethod(Edit):
    cls: str = ""
    source: str = ""
    after_method: str | None = None

    def apply(self, mod: cst.Module) -> cst.Module:
        new = _stmts(self.source, blank=1)

        def fn(inner: list) -> list:
            if self.after_method:
                j, _ = _find_func(inner, self.after_method)
                return inner[:j + 1] + new + inner[j + 1:]
            return inner + new
        return _with_class_body(mod, self.cls, fn)


@dataclass
class AddKeywordParam(Edit):
    """Add a keyword parameter to ``cls.meth`` just before its ``**kwargs``."""

    cls: str = ""
    meth: str = ""
    param_source: str = ""  # e.g. "conflicts_with: cabc.Sequence[str] | str | None = None"

    def apply(self, mod: cst.Module) -> cst.Module:
        fn_src = f"def f(self, {self.param_source}): pass\n"
        new_param = cst.ensure_type(cst.parse_module(fn_src).body[0], cst.FunctionDef).params.params[1]
        body = list(mod.body)
        i, cnode = _find_class(body, self.cls)
        inner = list(cnode.body.body)
        j, f = _find_func(inner, self.meth)
        params = f.params
        old = list(params.params)
        last = old[-1]
        new_param = new_param.with_changes(comma=last.comma, whitespace_after_param=last.whitespace_after_param)
        if len(old) >= 2 and isinstance(old[-2].comma, cst.Comma):
            # the old last parameter now takes the separator (and indentation) its predecessor uses
            old[-1] = last.with_changes(comma=old[-2].comma)
        plist = old + [new_param]
        inner[j] = f.with_changes(params=params.with_changes(params=plist))
        body[i] = cnode.with_changes(body=cnode.body.with_changes(body=inner))
        return mod.with_changes(body=body)


@dataclass
class InsertInMethod(Edit):
    """Insert statements into ``cls.meth`` at a body index (the index is a hole the search fills)."""

    cls: str = ""
    meth: str = ""
    index: int = 0
    source: str = ""

    def apply(self, mod: cst.Module) -> cst.Module:
        new = _stmts(self.source)

        def fn(body: list) -> list:
            index = len(body) if self.index == -1 else self.index  # Phase 1: -1 = at the end
            if not 0 <= index <= len(body):
                raise AnchorError(f"index {self.index} outside {self.cls}.{self.meth} body")
            return body[:index] + new + body[index:]
        return _with_method_body(mod, self.cls, self.meth, fn)


@dataclass
class InsertAfterSuperInit(Edit):
    cls: str = ""
    source: str = ""

    def apply(self, mod: cst.Module) -> cst.Module:
        new = _stmts(self.source)

        def fn(body: list) -> list:
            for k, node in enumerate(body):
                if isinstance(node, cst.SimpleStatementLine) and "super().__init__" in cst.Module([node]).code:
                    return body[:k + 1] + new + body[k + 1:]
            raise AnchorError(f"no super().__init__ call in {self.cls}.__init__")
        return _with_method_body(mod, self.cls, "__init__", fn)


@dataclass
class InsertBeforeReturn(Edit):
    cls: str = ""
    meth: str = ""
    source: str = ""

    def apply(self, mod: cst.Module) -> cst.Module:
        new = _stmts(self.source)

        def fn(body: list) -> list:
            for k in range(len(body) - 1, -1, -1):
                node = body[k]
                if isinstance(node, cst.SimpleStatementLine) and isinstance(node.body[0], cst.Return):
                    return body[:k] + new + body[k:]
            raise AnchorError(f"no final return in {self.cls}.{self.meth}")
        return _with_method_body(mod, self.cls, self.meth, fn)


def method_body_len(code: str, cls: str, meth: str) -> int:
    mod = cst.parse_module(code)
    _, c = _find_class(list(mod.body), cls)
    _, f = _find_func(list(c.body.body), meth)
    return len(f.body.body)


def method_params(code: str, cls: str, meth: str) -> list[tuple[str, str]]:
    """(name, annotation source) of ``cls.meth``'s positional parameters: the 'variables in scope'."""
    mod = cst.parse_module(code)
    _, c = _find_class(list(mod.body), cls)
    _, f = _find_func(list(c.body.body), meth)
    out = []
    for p in f.params.params:
        ann = mod.code_for_node(p.annotation.annotation) if p.annotation else ""
        out.append((p.name.value, ann))
    return out


def module_names(code: str) -> set[str]:
    """Names bound at module level (imports, classes, functions, assignments)."""
    mod = cst.parse_module(code)
    names: set[str] = set()
    for node in mod.body:
        if isinstance(node, (cst.ClassDef, cst.FunctionDef)):
            names.add(node.name.value)
        elif isinstance(node, cst.SimpleStatementLine):
            for s in node.body:
                if isinstance(s, cst.ImportFrom) and not isinstance(s.names, cst.ImportStar):
                    for a in s.names:
                        names.add((a.asname.name if a.asname else a.name).value)  # type: ignore[union-attr]
                elif isinstance(s, cst.Import):
                    for a in s.names:
                        n = a.asname.name if a.asname else a.name
                        names.add(cst.Module([]).code_for_node(n).split(".")[0])
                elif isinstance(s, (cst.Assign, cst.AnnAssign)):
                    targets = [t.target for t in s.targets] if isinstance(s, cst.Assign) else [s.target]
                    for t in targets:
                        if isinstance(t, cst.Name):
                            names.add(t.value)
    return names


@dataclass
class EditSet:
    edits: list[Edit] = field(default_factory=list)

    def apply_to(self, files: dict[str, str]) -> dict[str, str]:
        out = dict(files)
        mods: dict[str, cst.Module] = {}
        for e in self.edits:
            if e.path not in mods:
                mods[e.path] = cst.parse_module(out[e.path])
            mods[e.path] = e.apply(mods[e.path])
        for path, mod in mods.items():
            out[path] = mod.code
        return out


# --- Phase 1: edits that change existing behaviour ---------------------------------------------------


def string_literal_text(node: cst.CSTNode) -> str | None:
    """The text of a (possibly implicitly concatenated, possibly gettext-wrapped) string literal."""
    if isinstance(node, cst.Call) and isinstance(node.func, cst.Name) and node.func.value in ("_", "ngettext") \
            and node.args:
        return string_literal_text(node.args[0].value)
    if isinstance(node, cst.SimpleString):
        return node.evaluated_value if isinstance(node.evaluated_value, str) else None
    if isinstance(node, cst.ConcatenatedString):
        a, b = string_literal_text(node.left), string_literal_text(node.right)
        return None if a is None or b is None else a + b
    return None


def raise_messages(code: str, cls: str, meth: str) -> list[str]:
    """Literal messages of every ``raise X("...")`` anywhere inside ``cls.meth``."""
    mod = cst.parse_module(code)
    _, c = _find_class(list(mod.body), cls)
    _, f = _find_func(list(c.body.body), meth)
    out: list[str] = []

    class V(cst.CSTVisitor):
        def visit_Raise(self, node: cst.Raise) -> None:
            if isinstance(node.exc, cst.Call) and node.exc.args:
                t = string_literal_text(node.exc.args[0].value)
                if t is not None:
                    out.append(t)
    f.visit(V())
    return out


@dataclass
class RemoveRaiseGuard(Edit):
    """Remove the ``if <cond>: raise X("<message>")`` statement (at any depth) inside ``cls.meth``.

    An emptied block gets ``pass``. Used when the spec's fixture declares something the parent rejects.
    """

    cls: str = ""
    meth: str = ""
    message: str = ""

    def apply(self, mod: cst.Module) -> cst.Module:
        msg = self.message
        hits = []

        def is_target(node: cst.CSTNode) -> bool:
            if not isinstance(node, cst.If) or node.orelse is not None:
                return False
            body = node.body.body
            if len(body) != 1 or not isinstance(body[0], cst.SimpleStatementLine):
                return False
            r = body[0].body[0]
            return isinstance(r, cst.Raise) and isinstance(r.exc, cst.Call) and bool(r.exc.args) \
                and string_literal_text(r.exc.args[0].value) == msg

        class T(cst.CSTTransformer):
            def leave_If(self, original: cst.If, updated: cst.If) -> cst.If | cst.RemovalSentinel:
                if is_target(original):
                    hits.append(1)
                    return cst.RemoveFromParent()
                return updated

            def leave_IndentedBlock(self, original: cst.IndentedBlock,
                                    updated: cst.IndentedBlock) -> cst.IndentedBlock:
                if not updated.body:
                    return updated.with_changes(body=[cst.SimpleStatementLine([cst.Pass()])])
                return updated

        def fn(body: list) -> list:
            wrapper = cst.Module(body=body)
            new = wrapper.visit(T())
            if not hits:
                raise AnchorError(f"no 'if ...: raise ...({msg!r})' in {self.cls}.{self.meth}")
            return list(new.body) or [cst.SimpleStatementLine([cst.Pass()])]
        return _with_method_body(mod, self.cls, self.meth, fn)


def top_level_statements(code: str, cls: str, meth: str) -> list[str]:
    """Source of each top-level statement of ``cls.meth`` (for anchor-relative insertion points)."""
    mod = cst.parse_module(code)
    _, c = _find_class(list(mod.body), cls)
    _, f = _find_func(list(c.body.body), meth)
    return [mod.code_for_node(n) for n in f.body.body]


def assigned_names(code: str, cls: str, meth: str) -> list[str]:
    """Plain local names assigned anywhere in ``cls.meth`` (variables in scope after their assignment)."""
    mod = cst.parse_module(code)
    _, c = _find_class(list(mod.body), cls)
    _, f = _find_func(list(c.body.body), meth)
    out: list[str] = []

    class V(cst.CSTVisitor):
        def visit_Assign(self, node: cst.Assign) -> None:
            for t in node.targets:
                if isinstance(t.target, cst.Name) and t.target.value not in out:
                    out.append(t.target.value)

        def visit_AnnAssign(self, node: cst.AnnAssign) -> None:
            if isinstance(node.target, cst.Name) and node.target.value not in out:
                out.append(node.target.value)
    f.visit(V())
    return out


def _matches(mod_code_for: Callable[[cst.CSTNode], str], node: cst.CSTNode, needle: str) -> bool:
    return needle in mod_code_for(node)


@dataclass
class ReplaceStatementContaining(Edit):
    """Replace the top-level statement of ``cls.meth`` whose source contains ``needle`` (exactly one must)."""

    cls: str = ""
    meth: str = ""
    needle: str = ""
    source: str = ""

    def apply(self, mod: cst.Module) -> cst.Module:
        new = _stmts(self.source)

        def fn(body: list) -> list:
            hits = [k for k, n in enumerate(body) if self.needle in cst.Module([n]).code]
            if len(hits) != 1:
                raise AnchorError(f"{len(hits)} statements of {self.cls}.{self.meth} contain {self.needle!r}")
            k = hits[0]
            new[0] = new[0].with_changes(leading_lines=body[k].leading_lines)
            return body[:k] + new + body[k + 1:]
        return _with_method_body(mod, self.cls, self.meth, fn)


@dataclass
class InsertAfterStatementContaining(Edit):
    """Insert after the first top-level statement of ``cls.meth`` whose source contains ``needle``."""

    cls: str = ""
    meth: str = ""
    needle: str = ""
    source: str = ""

    def apply(self, mod: cst.Module) -> cst.Module:
        new = _stmts(self.source)

        def fn(body: list) -> list:
            for k, n in enumerate(body):
                if self.needle in cst.Module([n]).code:
                    return body[:k + 1] + new + body[k + 1:]
            raise AnchorError(f"no statement of {self.cls}.{self.meth} contains {self.needle!r}")
        return _with_method_body(mod, self.cls, self.meth, fn)


@dataclass
class RewriteIfTest(Edit):
    """Replace the test of the (first, any depth) ``if`` in ``cls.meth`` whose test source contains every needle."""

    cls: str = ""
    meth: str = ""
    needles: tuple[str, ...] = ()
    new_test: str = ""

    def apply(self, mod: cst.Module) -> cst.Module:
        new_expr = cst.parse_expression(self.new_test)
        done = []
        needles = self.needles

        class T(cst.CSTTransformer):
            def leave_If(self, original: cst.If, updated: cst.If) -> cst.If:
                code = cst.Module([]).code_for_node(original.test)
                if not done and all(n in code for n in needles):
                    done.append(1)
                    return updated.with_changes(test=new_expr)
                return updated

        def fn(body: list) -> list:
            new = cst.Module(body=body).visit(T())
            if not done:
                raise AnchorError(f"no if-test containing {needles} in {self.cls}.{self.meth}")
            return list(new.body)
        return _with_method_body(mod, self.cls, self.meth, fn)


def if_test_exists(code: str, cls: str, meth: str, needles: tuple[str, ...]) -> bool:
    mod = cst.parse_module(code)
    try:
        _, c = _find_class(list(mod.body), cls)
        _, f = _find_func(list(c.body.body), meth)
    except AnchorError:
        return False
    found = []

    class V(cst.CSTVisitor):
        def visit_If(self, node: cst.If) -> None:
            if all(n in mod.code_for_node(node.test) for n in needles):
                found.append(1)
    f.visit(V())
    return bool(found)



def _norm(code: str) -> str:
    out = " ".join(code.replace("(", " ( ").replace(")", " ) ").split())
    while out.startswith("( ") and out.endswith(" )"):
        out = out[2:-2]
    return out


@dataclass
class ReplaceExpression(Edit):
    """Replace the (first) expression in ``cls.meth`` whose source equals ``old`` (whitespace-insensitive)."""

    cls: str = ""
    meth: str = ""
    old: str = ""
    new: str = ""

    def apply(self, mod: cst.Module) -> cst.Module:
        target = _norm(self.old)
        new_expr = cst.parse_expression(self.new)
        done = []

        class T(cst.CSTTransformer):
            def on_leave(self, original, updated):  # type: ignore[override]
                if not done and isinstance(original, cst.BaseExpression) and \
                        _norm(cst.Module([]).code_for_node(original)) == target:
                    done.append(1)
                    if hasattr(updated, "lpar") and hasattr(new_expr, "lpar"):
                        return new_expr.with_changes(lpar=updated.lpar, rpar=updated.rpar)  # keep grouping
                    return new_expr
                return updated

        def fn(body: list) -> list:
            new = cst.Module(body=body).visit(T())
            if not done:
                raise AnchorError(f"no expression {self.old!r} in {self.cls}.{self.meth}")
            return list(new.body)
        return _with_method_body(mod, self.cls, self.meth, fn)


@dataclass
class InsertElifBeforeElse(Edit):
    """In the if/elif chain of ``cls.meth`` whose branches assign ``needle``, add a branch before the ``else``."""

    cls: str = ""
    meth: str = ""
    needle: str = ""
    test: str = ""
    body: str = ""

    def apply(self, mod: cst.Module) -> cst.Module:
        test = cst.parse_expression(self.test)
        body = cst.ensure_type(cst.parse_module(f"if x:\n    {self.body}\n").body[0], cst.If).body
        done = []
        needle = self.needle

        def rebuild(node: cst.If) -> cst.If:
            if isinstance(node.orelse, cst.If):
                return node.with_changes(orelse=rebuild(node.orelse))
            if isinstance(node.orelse, cst.Else):
                done.append(1)
                return node.with_changes(orelse=cst.If(test=test, body=body, orelse=node.orelse))
            return node

        class T(cst.CSTTransformer):
            def leave_If(self, original: cst.If, updated: cst.If) -> cst.If:
                if done or needle not in cst.Module([]).code_for_node(original):
                    return updated
                n, branches = original, 0
                while isinstance(n, cst.If):
                    if needle in cst.Module([]).code_for_node(n.body):
                        branches += 1
                    n = n.orelse
                if branches >= 2 and isinstance(n, cst.Else):
                    return rebuild(updated)
                return updated

        def fn(b: list) -> list:
            new = cst.Module(body=b).visit(T())
            if not done:
                raise AnchorError(f"no if/elif/else chain assigning {needle!r} in {self.cls}.{self.meth}")
            return list(new.body)
        return _with_method_body(mod, self.cls, self.meth, fn)


def method_source(code: str, cls: str, meth: str) -> str:
    mod = cst.parse_module(code)
    try:
        _, c = _find_class(list(mod.body), cls)
        _, f = _find_func(list(c.body.body), meth)
    except AnchorError:
        return ""
    return mod.code_for_node(f)


# --- Phase 2 Stage 2.2: edits for multi-site templates ------------------------------------------------------


@dataclass
class SetKeywordDefault(Edit):
    """Change the default value of the parameter ``param`` in the signature of ``cls.meth``."""

    cls: str = ""
    meth: str = ""
    param: str = ""
    value: str = ""  # Python source of the new default

    def apply(self, mod: cst.Module) -> cst.Module:
        body = list(mod.body)
        i, cnode = _find_class(body, self.cls)
        inner = list(cnode.body.body)
        j, f = _find_func(inner, self.meth)
        hit = False

        def fix(ps: tuple) -> list:
            nonlocal hit
            out = []
            for p in ps:
                if p.name.value == self.param and p.default is not None:
                    p = p.with_changes(default=cst.parse_expression(self.value))
                    hit = True
                out.append(p)
            return out

        params = f.params.with_changes(params=fix(f.params.params), kwonly_params=fix(f.params.kwonly_params))
        if not hit:
            raise AnchorError(f"no parameter {self.param!r} with a default in {self.cls}.{self.meth}")
        inner[j] = f.with_changes(params=params)
        body[i] = cnode.with_changes(body=cnode.body.with_changes(body=inner))
        return mod.with_changes(body=body)


@dataclass
class GuardStatementContaining(Edit):
    """Wrap the one simple statement of ``cls.meth`` (at any depth) whose source contains ``needle`` in
    ``if <test>:``."""

    cls: str = ""
    meth: str = ""
    needle: str = ""
    test: str = ""

    def apply(self, mod: cst.Module) -> cst.Module:
        hits: list[int] = []
        needle, test = self.needle, self.test

        class _T(cst.CSTTransformer):
            def leave_SimpleStatementLine(self, orig: cst.SimpleStatementLine,  # noqa: N802
                                          upd: cst.SimpleStatementLine) -> cst.BaseStatement:
                if needle not in cst.Module([orig]).code:
                    return upd
                hits.append(1)
                return cst.If(test=cst.parse_expression(test),
                              body=cst.IndentedBlock(body=[upd.with_changes(leading_lines=[])]),
                              leading_lines=orig.leading_lines)

        def fn(body: list) -> list:
            new = [n.visit(_T()) for n in body]
            if len(hits) != 1:
                raise AnchorError(f"{len(hits)} statements of {self.cls}.{self.meth} contain {needle!r}")
            return new
        return _with_method_body(mod, self.cls, self.meth, fn)


@dataclass
class CacheFinalReturn(Edit):
    """Phase 2 (Stage 4): ``cls.meth``'s final ``return X`` becomes a per-instance cache of X in ``self.<attr>``."""

    cls: str = ""
    meth: str = ""
    attr: str = ""

    def apply(self, mod: cst.Module) -> cst.Module:
        def fn(body: list) -> list:
            last = body[-1]
            if not (isinstance(last, cst.SimpleStatementLine) and isinstance(last.body[0], cst.Return)
                    and last.body[0].value is not None):
                raise AnchorError(f"{self.cls}.{self.meth} does not end with `return <value>`")
            value = cst.Module([]).code_for_node(last.body[0].value)
            src = (f"if getattr(self, {self.attr!r}, None) is None:\n    self.{self.attr} = {value}\n\n"
                   f"return self.{self.attr}\n")
            new = _stmts(src)
            new[0] = new[0].with_changes(leading_lines=last.leading_lines)
            return body[:-1] + new
        return _with_method_body(mod, self.cls, self.meth, fn)


@dataclass
class InsertBeforeReturnInFunction(Edit):
    """Phase 2 (Stage 4): insert statements before the final return of the module-level function ``func``."""

    func: str = ""
    source: str = ""

    def apply(self, mod: cst.Module) -> cst.Module:
        body = list(mod.body)
        i, f = _find_func(body, self.func)
        fbody = list(f.body.body)
        if not (isinstance(fbody[-1], cst.SimpleStatementLine) and isinstance(fbody[-1].body[0], cst.Return)):
            raise AnchorError(f"function {self.func} does not end with a return")
        new = _stmts(self.source)
        body[i] = f.with_changes(body=f.body.with_changes(body=fbody[:-1] + new + fbody[-1:]))
        return mod.with_changes(body=body)


def function_source(code: str, func: str) -> str:
    try:
        _, f = _find_func(list(cst.parse_module(code).body), func)
    except AnchorError:
        return ""
    return cst.Module([]).code_for_node(f)


@dataclass
class ReplaceSimpleStatement(Edit):
    """Phase 2 (Stage 5): replace the one simple statement of ``cls.meth`` (at any depth) whose source contains
    ``needle`` with ``source`` (one or more statements, compound allowed)."""

    cls: str = ""
    meth: str = ""
    needle: str = ""
    source: str = ""

    def apply(self, mod: cst.Module) -> cst.Module:
        hits: list[int] = []
        needle, src = self.needle, self.source

        class _T(cst.CSTTransformer):
            def leave_SimpleStatementLine(self, orig: cst.SimpleStatementLine,  # noqa: N802
                                          upd: cst.SimpleStatementLine) -> object:
                if needle not in cst.Module([orig]).code:
                    return upd
                hits.append(1)
                new = _stmts(src)
                new[0] = new[0].with_changes(leading_lines=orig.leading_lines)
                return cst.FlattenSentinel(new)

        def fn(body: list) -> list:
            out = []
            for n in body:
                r = n.visit(_T())
                out.extend(r.nodes if isinstance(r, cst.FlattenSentinel) else [r])
            if len(hits) != 1:
                raise AnchorError(f"{len(hits)} statements of {self.cls}.{self.meth} contain {needle!r}")
            return out
        return _with_method_body(mod, self.cls, self.meth, fn)


@dataclass
class AddCallArg(Edit):
    """Phase 2 (Stage 5): add an argument (``arg_source``, e.g. ``**kw`` or ``x=1``) to the one call of the name
    ``callee`` inside ``cls.meth``."""

    cls: str = ""
    meth: str = ""
    callee: str = ""
    arg_source: str = ""

    def apply(self, mod: cst.Module) -> cst.Module:
        new_arg = cst.ensure_type(cst.parse_expression(f"f({self.arg_source})"), cst.Call).args[0]
        hits: list[int] = []
        callee = self.callee

        class _T(cst.CSTTransformer):
            def leave_Call(self, orig: cst.Call, upd: cst.Call) -> cst.Call:  # noqa: N802
                if isinstance(orig.func, cst.Name) and orig.func.value == callee:
                    hits.append(1)
                    args = list(upd.args)
                    last = args[-1]
                    if isinstance(last.comma, cst.Comma):  # a multi-line call: the new argument gets its own line
                        return upd.with_changes(args=[*args, new_arg.with_changes(comma=last.comma)])
                    args[-1] = last.with_changes(comma=cst.Comma(whitespace_after=cst.SimpleWhitespace(" ")))
                    return upd.with_changes(args=[*args, new_arg])
                return upd

        def fn(body: list) -> list:
            out = [n.visit(_T()) for n in body]
            if len(hits) != 1:
                raise AnchorError(f"{len(hits)} calls of {callee} in {self.cls}.{self.meth}")
            return out
        return _with_method_body(mod, self.cls, self.meth, fn)


@dataclass
class InsertBeforeStatementInFunction(Edit):
    """Phase 2 (Stage 5): insert before the first top-level statement of the module function ``func`` whose source
    contains ``needle``."""

    func: str = ""
    needle: str = ""
    source: str = ""

    def apply(self, mod: cst.Module) -> cst.Module:
        body = list(mod.body)
        i, f = _find_func(body, self.func)
        fbody = list(f.body.body)
        for k, n in enumerate(fbody):
            if self.needle in cst.Module([n]).code:
                new = _stmts(self.source)
                body[i] = f.with_changes(body=f.body.with_changes(body=fbody[:k] + new + fbody[k:]))
                return mod.with_changes(body=body)
        raise AnchorError(f"no statement of {self.func} contains {self.needle!r}")
