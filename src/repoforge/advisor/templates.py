"""Edit templates and their fills: what code to write at a candidate position, listed by code.

A template is an edit shape with typed slots. It applies to some position kinds (an ``if`` condition, a statement, a
class body). Its fills come from the scope at the position and from the spec: names the code can see (parameters,
locals assigned earlier, ``self`` attributes the class uses, imported helpers) and the spec's literals (separators,
message templates, ``""``, ``None``). Every edit is located with ``ast`` positions and applied as an exact text span;
the edited module must round-trip through libcst (``validate``).

Templates (``TEMPLATES``):
  cond-and        if <test>:            -> if <test> and <pred>:
  cond-and-not    if <test>:            -> if <test> and not <pred>:
  cond-or         if <test>:            -> if <test> or <pred>:
  cond-replace    if <test>:            -> if <pred>:
  guard-wrap      <stmt>                -> if <pred>:\\n    <stmt>
  elif-assign     if/elif chain assigning V -> one more ``elif <pred>: V = <lit>`` before its else
  guard-raise     insert ``if <pred>: raise <Error>(<msg>)``
  guard-return    insert ``if <pred>: return <value>``
  transform-var   insert ``if V: V = <helper>(V)``
  swap-name       replace one name / attribute in a statement by another of the scope
  join-sep        ``a + b`` in a statement -> ``f"{a}<sep>{b}"``
  memoize         ``return <Call>`` -> cache it on ``self`` and return the cached object
  drop-raise      delete an ``if <test>: raise ...`` statement
  attr-init       insert ``self.<attr> = <expr>`` after ``super().__init__`` (attribute init)
  append          insert ``<list>.append(<expr>)`` (append or extend)
"""

from __future__ import annotations

import ast
import hashlib
import itertools
import re
from dataclasses import dataclass, field
from typing import Any, Iterator

from repoforge.advisor.candidates import Func, Index, Position, Site, positions, words

TEMPLATES: dict[str, dict[str, Any]] = {
    "cond-and": {"on": ["if-condition"], "slots": ["pred"], "family": "guard"},
    "cond-and-not": {"on": ["if-condition"], "slots": ["pred"], "family": "guard"},
    "cond-or": {"on": ["if-condition"], "slots": ["pred"], "family": "guard"},
    "cond-replace": {"on": ["if-condition"], "slots": ["pred"], "family": "guard"},
    "guard-wrap": {"on": ["literal-stmt", "stmt"], "slots": ["pred"], "family": "guard"},
    "elif-assign": {"on": ["if-condition"], "slots": ["pred", "value"], "family": "branch"},
    "guard-raise": {"on": ["body-start", "before-return", "body-end"], "slots": ["pred", "raise"], "family": "raise"},
    "guard-return": {"on": ["body-start", "before-return"], "slots": ["pred", "value"], "family": "branch"},
    "transform-var": {"on": ["body-start", "after-super-init", "before-return"], "slots": ["var", "helper"],
                      "family": "format"},
    "swap-name": {"on": ["literal-stmt", "stmt", "if-condition", "before-return"], "slots": ["old", "new"],
                  "family": "fill"},
    "swap-call": {"on": ["literal-stmt", "stmt", "if-condition", "before-return"], "slots": ["old", "new"],
                  "family": "fill"},
    "join-sep": {"on": ["literal-stmt", "stmt"], "slots": ["sep"], "family": "format"},
    "memoize": {"on": ["before-return"], "slots": [], "family": "attr"},
    "drop-raise": {"on": ["if-condition"], "slots": [], "family": "relax"},
    "attr-init": {"on": ["after-super-init", "body-end"], "slots": ["attr", "value"], "family": "attr"},
    "append": {"on": ["before-return", "body-end"], "slots": ["list", "value"], "family": "append"},
    # Phase 5 (advisor/create.py): kinds that create code, generated from the spec's declarations (no positions here:
    # ``create.generate`` lists them); ``part`` kinds are never a whole fix alone, they are stacked into bundles
    "new-kwarg": {"on": [], "slots": ["name"], "family": "create", "part": True},
    "class-attr": {"on": [], "slots": ["name", "value"], "family": "create", "part": True},
    "module-const": {"on": [], "slots": ["name", "value"], "family": "create", "part": True},
    "check-attr": {"on": [], "slots": ["value", "raise"], "family": "create", "part": True},
    "transform-attr": {"on": [], "slots": ["var", "expr"], "family": "create", "part": True},
    "help-append": {"on": [], "slots": ["list"], "family": "create", "part": True},
    "reorder": {"on": [], "slots": ["first", "second"], "family": "create"},
    "bundle": {"on": [], "slots": ["parts"], "family": "bundle"},
}


@dataclass
class Candidate:
    """A candidate patch, described (position, template, fills); its source is made on demand (``materialize``)."""
    id: str
    site: str
    position: str
    template: str
    fills: dict[str, str]
    path: str
    func: str = ""  # the site's index key
    line: int = 0
    rank: tuple = ()
    snippet: str = ""
    new_source: str | None = None
    parts: list["Candidate"] = field(default_factory=list)  # Phase 5: a bundle's parts, in order
    new_files: dict[str, str] | None = None  # Phase 5: a bundle's merged files

    def files(self) -> dict[str, str]:
        if self.new_files is not None:
            return self.new_files
        if self.new_source is None:
            raise ValueError(f"{self.id} is not materialized")
        return {self.path: self.new_source}


def cand_id(position: str, template: str, fills: dict[str, str]) -> str:
    key = position + "|" + template + "|" + "|".join(f"{k}={v}" for k, v in sorted(fills.items()))
    return "c-" + hashlib.sha1(key.encode()).hexdigest()[:10]


def parses(source: str) -> bool:
    """A fast syntax check, used while enumerating."""
    try:
        ast.parse(source)
        return True
    except SyntaxError:
        return False


def validate(source: str) -> bool:
    """The edited module round-trips through libcst (checked for the patch the controller applies)."""
    try:
        import libcst

        return libcst.parse_module(source).code == source
    except Exception:  # noqa: BLE001 - any parse failure rejects the edit
        return False


# --- scope ---------------------------------------------------------------------------------------------------------


@dataclass
class Scope:
    names: list[str] = field(default_factory=list)  # parameters and locals assigned before the position
    attrs: list[str] = field(default_factory=list)  # self.<attr> the class reads or sets
    helpers: list[str] = field(default_factory=list)  # callables imported or defined at module level
    lists: list[str] = field(default_factory=list)  # local names bound to lists
    chains: list[str] = field(default_factory=list)  # self.<attr>.<attr> chains the function reads


def scope_at(index: Index, f: Func, line: int) -> Scope:
    s = Scope()
    node = f.node
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        for a in node.args.posonlyargs + node.args.args + node.args.kwonlyargs:
            if a.arg not in ("self", "cls"):
                s.names.append(a.arg)
        for n in ast.walk(node):
            if isinstance(n, ast.Assign) and n.lineno < line:
                for t in n.targets:
                    for nm in ast.walk(t):
                        if isinstance(nm, ast.Name) and nm.id not in s.names:
                            s.names.append(nm.id)
                if isinstance(n.value, (ast.List, ast.ListComp)) or (
                        isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Name) and n.value.func.id == "list"):
                    for t in n.targets:
                        if isinstance(t, ast.Name):
                            s.lists.append(t.id)
            elif isinstance(n, (ast.AnnAssign, ast.AugAssign)) and n.lineno < line and isinstance(n.target, ast.Name):
                if n.target.id not in s.names:
                    s.names.append(n.target.id)
                if isinstance(n, ast.AnnAssign) and isinstance(n.value, ast.List):
                    s.lists.append(n.target.id)
            elif isinstance(n, (ast.For, ast.comprehension)) and getattr(n, "lineno", line) < line:
                for nm in ast.walk(n.target):
                    if isinstance(nm, ast.Name) and nm.id not in s.names:
                        s.names.append(nm.id)
    if f.cls:
        cls = index.funcs.get(f.cls)
        src = (cls.source if cls else "") + "\n" + f.source
        seen = set()
        for m in re.finditer(r"\bself\.([A-Za-z_]\w*)\b(?!\s*\()", src):
            if m.group(1) not in seen:
                seen.add(m.group(1))
                s.attrs.append(m.group(1))
    for m in re.finditer(r"\bself\.([A-Za-z_]\w*)\.([A-Za-z_]\w*)\b(?!\s*\()", f.source):
        ch = f"self.{m.group(1)}.{m.group(2)}"
        if ch not in s.chains:
            s.chains.append(ch)
    tree_src = index.files.get(f.path, "")
    for m in re.finditer(r"^(?:from\s+[\w.]+\s+)?import\s+(.+)$", tree_src, re.M):
        for part in m.group(1).replace("(", "").replace(")", "").split(","):
            nm = part.strip().split(" as ")[-1].strip()
            if nm and nm.isidentifier():
                s.helpers.append(nm)
    return s


# --- fills ---------------------------------------------------------------------------------------------------------


def spec_literals(feature: Any) -> list[str]:
    """String literals the spec carries (separators, templates), as Python literals; plus "" and None."""
    out: list[str] = []

    def walk(v: Any) -> None:
        if isinstance(v, str):
            if len(v) <= 60 and repr(v) not in out:
                out.append(repr(v))
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, (list, tuple)):
            for x in v:
                walk(x)

    for o in feature.ops:
        d = o.model_dump(mode="json")
        for k in ("label_separator", "separator", "template", "label", "text", "message"):
            if k in d:
                walk(d[k])
    for p in feature.command.params:  # a string default as help renders it: quoted ('""' for the empty string)
        if p.has_default and isinstance(p.default, str) and len(p.default) <= 30:
            for x in (repr(repr(p.default).replace("'", '"')), repr(p.default)):
                if x not in out:
                    out.append(x)
    for x in ('""', "None", "True", "False", "0"):
        if x not in out:
            out.append(x)
    return out


def preds(scope: Scope, terms: set[str], *, context: str = "", limit: int = 60, lits: list[str] | None = None,
          chains: list[str] | None = None) -> list[str]:
    """Small predicates over the scope. Atoms rank first when the statement at the position already uses them, then by
    word overlap with that statement, then with the spec's terms. Atoms include attribute chains the function already
    reads (``self.type.min``). Forms: the atom, ``not`` it, ``is None`` / ``is not None``, ``== ""``, ``isinstance(...,
    str)``, ``== 0``, then conjunctions of two and three atoms."""
    atoms = [n for n in scope.names] + [f"self.{a}" for a in scope.attrs] + list(chains or [])
    ctx_words = words(context)

    def used(a: str) -> bool:
        return bool(context) and re.search(r"(?<![\w.])" + re.escape(a) + r"(?![\w])", context) is not None

    def score(a: str) -> tuple:
        w = words(a.replace("self.", ""))
        return (-3 * used(a) - len(w & ctx_words) - len(w & terms), len(a), a)

    atoms = sorted(dict.fromkeys(atoms), key=score)[:16]
    out: list[str] = list(atoms)  # bare atoms first, then the forms, then conjunctions
    for form in ("not {a}", "{a} is None", "{a} is not None", '{a} == ""', "isinstance({a}, str)", "{a} == 0"):
        out += [form.format(a=a) for a in atoms[:8]]
    top = atoms[:5]
    for a, b in itertools.combinations(top, 2):
        out += [f"{a} and {b}", f"{a} and not {b}", f"not {a} and {b}", f"not {a} and not {b}"]
    for a, b, c in itertools.combinations(top[:4], 3):
        out += [f"{a} and {b} and {c}", f"{a} and not {b} and not {c}", f"{a} and {b} and not {c}"]
    return list(dict.fromkeys(out))[:limit]


def diagonal(xs: list, ys: list, limit: int) -> list[tuple]:
    """Pairs ordered by the sum of their ranks (so neither slot is exhausted before the other moves)."""
    pairs = [(i + j, i, j) for i in range(len(xs)) for j in range(len(ys))]
    pairs.sort()
    return [(xs[i], ys[j]) for _, i, j in pairs[:limit]]


# --- edits ---------------------------------------------------------------------------------------------------------


def _lines(src: str) -> list[str]:
    return src.split("\n")


def _offset(lines: list[str], line: int, col: int) -> int:
    return sum(len(x) + 1 for x in lines[:line - 1]) + col


def _replace_span(src: str, node: ast.AST, text: str) -> str:
    lines = _lines(src)
    a = _offset(lines, node.lineno, node.col_offset)
    b = _offset(lines, node.end_lineno, node.end_col_offset)
    return src[:a] + text + src[b:]


def _insert_before(src: str, line: int, block: str, indent: int) -> str:
    lines = _lines(src)
    pad = " " * indent
    new = [pad + ln if ln.strip() else ln for ln in block.split("\n")]
    return "\n".join(lines[:line - 1] + new + lines[line - 1:])


def _stmt_at(f: Func, line: int) -> ast.stmt | None:
    best = None
    for n in ast.walk(f.node):
        if isinstance(n, ast.stmt) and n.lineno == line and n is not f.node:
            if best is None or (n.end_lineno or 0) <= (best.end_lineno or 0):
                best = n
    return best


def _if_at(f: Func, line: int) -> ast.If | None:
    for n in ast.walk(f.node):
        if isinstance(n, ast.If) and n.lineno == line:
            return n
    return None


def apply(template: str, src: str, f: Func, pos: Position, fills: dict[str, str]) -> str | None:
    """The module source with the edit applied, or None when it does not apply."""
    if template.startswith("cond-") or template in ("elif-assign", "drop-raise"):
        node = _if_at(f, pos.line)
        if node is None:
            return None
        test = ast.get_source_segment(src, node.test)
        if test is None:
            return None
        if template == "cond-and":
            return _replace_span(src, node.test, f"({test}) and ({fills['pred']})" if " or " in test
                                 else f"{test} and {fills['pred']}")
        if template == "cond-and-not":
            return _replace_span(src, node.test, f"({test}) and not ({fills['pred']})" if " or " in test
                                 else f"{test} and not ({fills['pred']})" if " " in fills["pred"]
                                 else f"{test} and not {fills['pred']}")
        if template == "cond-or":
            return _replace_span(src, node.test, f"{test} or {fills['pred']}")
        if template == "cond-replace":
            return _replace_span(src, node.test, fills["pred"])
        if template == "drop-raise":
            if not (len(node.body) == 1 and isinstance(node.body[0], ast.Raise)) or node.orelse:
                return None
            lines = _lines(src)
            return "\n".join(lines[:node.lineno - 1] + lines[node.end_lineno:])
        if template == "elif-assign":
            body = node.body
            if not (len(body) == 1 and isinstance(body[0], ast.Assign) and len(body[0].targets) == 1
                    and isinstance(body[0].targets[0], ast.Name)):
                return None
            var = body[0].targets[0].id
            block = f"elif {fills['pred']}:\n    {var} = {fills['value']}"
            # after the first branch (before the next elif/else), in the chain's indentation
            after = body[-1].end_lineno + 1
            return _insert_before(src, after, block, node.col_offset)
    if template == "swap-call":
        st = _if_at(f, pos.line) or _stmt_at(f, pos.line)
        if st is None:
            return None
        target = st.test if isinstance(st, ast.If) else st
        for n in ast.walk(target):
            if isinstance(n, ast.Call) and ast.get_source_segment(src, n.func) == fills["old"] and len(n.args) == 1:
                return with_imports(_replace_span(src, n.func, fills["new"]), fills["new"])
        return None
    if template in ("guard-wrap", "swap-name", "join-sep"):
        st = _stmt_at(f, pos.line)
        if st is None or isinstance(st, (ast.If, ast.For, ast.While, ast.With, ast.Try, ast.FunctionDef)):
            return None
        seg = ast.get_source_segment(src, st)
        if seg is None:
            return None
        if template == "guard-wrap":
            body = "\n".join("    " + ln if i else ln for i, ln in enumerate(seg.split("\n")))
            return _replace_span(src, st, f"if {fills['pred']}:\n{' ' * st.col_offset}    {body}")
        if template == "swap-name":
            old, new = fills["old"], fills["new"]
            pat = re.compile(r"(?<![\w.])" + re.escape(old) + r"(?![\w])")
            if not pat.search(seg):
                return None
            return _replace_span(src, st, pat.sub(new, seg, count=1))
        if template == "join-sep":
            for n in ast.walk(st):
                if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
                    a = ast.get_source_segment(src, n.left)
                    b = ast.get_source_segment(src, n.right)
                    if a and b and not isinstance(n.left, ast.BinOp):
                        sep = ast.literal_eval(fills["sep"])
                        sep = sep.replace("{", "{{").replace("}", "}}").replace('"', '\\"')
                        return _replace_span(src, n, f'f"{{{a}}}{sep}{{{b}}}"')
            return None
    if template == "guard-raise":
        return _insert_before(src, pos.line, f"if {fills['pred']}:\n    {fills['raise']}", pos.indent)
    if template == "guard-return":
        return _insert_before(src, pos.line, f"if {fills['pred']}:\n    return {fills['value']}", pos.indent)
    if template == "transform-var":
        v = fills["var"]
        return with_imports(_insert_before(src, pos.line, f"if {v}:\n    {v} = {fills['helper']}({v})", pos.indent),
                            fills["helper"])
    if template == "attr-init":
        return _insert_before(src, pos.line, f"self.{fills['attr']} = {fills['value']}", pos.indent)
    if template == "append":
        return _insert_before(src, pos.line, f"{fills['list']}.append({fills['value']})", pos.indent)
    if template == "memoize":
        st = _stmt_at(f, pos.line)
        if not isinstance(st, ast.Return) or not isinstance(st.value, ast.Call):
            return None
        call = ast.get_source_segment(src, st.value)
        name = f"_{f.name.removeprefix('get_')}_cache"
        pad = " " * st.col_offset
        inner = "\n".join(("    " + ln) if i else ln for i, ln in enumerate(call.split("\n")))
        block = (f"if getattr(self, {name!r}, None) is None:\n{pad}    self.{name} = {inner}\n\n"
                 f"{pad}return self.{name}")
        return _replace_span(src, st, block)
    return None


# --- enumeration ---------------------------------------------------------------------------------------------------


FAMILY_PRIOR = {  # IR op family -> template families most likely to express it (lower = earlier)
    "help_fragment": {"guard": 0, "branch": 0, "format": 0, "fill": 1, "attr": 2},
    "help_option": {"attr": 0, "guard": 1, "fill": 1},
    "validate": {"raise": 0, "guard": 0, "relax": 1},
    "format_error": {"format": 0, "fill": 0, "raise": 1},
    "declare_check": {"raise": 0, "relax": 0, "guard": 1},
    "activate": {"guard": 0, "branch": 1, "fill": 1, "attr": 1},
    "read_source": {"guard": 0, "branch": 0, "fill": 1},
    "resolve_precedence": {"guard": 0, "branch": 0},
    "extension": {"attr": 0, "guard": 1, "fill": 1},
    "prompt": {"guard": 0, "branch": 0, "fill": 1},
}


def template_prior(feature: Any, template: str) -> int:
    fam = TEMPLATES[template]["family"]
    best = 3
    for o in feature.ops:
        best = min(best, FAMILY_PRIOR.get(o.op, {}).get(fam, 3))
    return best


def fills_for(template: str, scope: Scope, terms: set[str], lits: list[str], f: Func, src: str,
              pos: Position, raises: list[str]) -> Iterator[dict[str, str]]:
    ps = preds(scope, terms, context=pos.snippet + " " + str(pos.detail.get("test") or ""), chains=scope.chains)
    if template in ("cond-and", "cond-and-not", "cond-or", "cond-replace", "guard-wrap"):
        for p in ps:
            yield {"pred": p}
    elif template == "elif-assign":
        for p, v in diagonal(ps[:20], lits[:6], 60):
            yield {"pred": p, "value": v}
    elif template == "guard-raise":
        for p, r in diagonal(ps[:20], raises, 60):
            yield {"pred": p, "raise": r}
    elif template == "guard-return":
        for p, v in diagonal(ps[:20], lits[:4], 60):
            yield {"pred": p, "value": v}
    elif template == "transform-var":
        # P4-D19: (variable, helper) pairs by fit: a string helper with a variable annotated ``str`` first, then the
        # variable's words shared with the spec's terms, then declaration order. Variable-major order with the
        # per-slot cap only ever reached the first two or three parameters (2c70a0c1: ``help`` is the 13th).
        order = {n: i for i, n in enumerate(scope.names)}
        ann: dict[str, str] = {}
        if isinstance(f.node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for a in f.node.args.posonlyargs + f.node.args.args + f.node.args.kwonlyargs:
                if a.annotation is not None:
                    ann[a.arg] = ast.unparse(a.annotation)
        helpers = [f"{m}.{fn}" for m, fn in HELPER_FUNCS]

        def fit(v: str, h: str) -> tuple:
            typed = h in STR_HELPERS and re.search(r"\bstr\b", ann.get(v, "")) is not None
            return (-2 * typed - len(words(v) & terms), order[v], helpers.index(h))

        for v, h in sorted(((v, h) for v in scope.names for h in helpers), key=lambda p: fit(*p))[:48]:
            yield {"var": v, "helper": h}
    elif template == "swap-name":
        st = _stmt_at(f, pos.line)
        seg = ast.get_source_segment(src, st) if st is not None else ""
        cands = list(dict.fromkeys(scope.names + [f"self.{a}" for a in scope.attrs]))
        pairs = []
        for old in cands:
            if seg and re.search(r"(?<![\w.])" + re.escape(old) + r"(?![\w])", seg):
                wo = words(old.replace("self.", ""))
                for new in cands:
                    if new != old:  # a name that means the same thing first (self.default -> default_value)
                        wn = words(new.replace("self.", ""))
                        pairs.append((-len(wo & wn), -len(wn & terms), len(new), old, new))
        for *_, old, new in sorted(pairs):
            yield {"old": old, "new": new}
    elif template == "swap-call":
        st = _if_at(f, pos.line) or _stmt_at(f, pos.line)
        seg = ast.get_source_segment(src, st) if st is not None else ""
        for old_f, news in CALL_SWAPS.items():
            if seg and re.search(r"(?<![\w.])" + re.escape(old_f) + r"\(", seg):
                for nw in news:
                    yield {"old": old_f, "new": nw}
    elif template == "join-sep":
        for v in lits:
            if v.startswith(("'", '"')) and len(v) <= 6:
                yield {"sep": v}
    elif template in ("memoize", "drop-raise"):
        yield {}
    elif template == "attr-init":
        for a in scope.attrs[:10]:
            for v in lits[:4]:
                yield {"attr": a, "value": v}
    elif template == "append":
        for lst in scope.lists:
            for v in lits[:6]:
                yield {"list": lst, "value": v}


HELPER_FUNCS = [("inspect", "cleandoc"), ("inspect", "isfunction"), ("inspect", "ismethod"), ("inspect", "isclass"),
                ("os", "fspath")]
CALL_SWAPS = {"callable": ["inspect.isfunction", "inspect.ismethod", "inspect.isclass"],
              "isinstance": [], "len": [], "str": ["repr"], "repr": ["str"]}
STDLIB = {"inspect", "os", "re", "typing"}
STR_HELPERS = {"inspect.cleandoc", "os.fspath"}  # helpers that take a string


def with_imports(src: str, expr: str) -> str:
    """Add ``import <module>`` for a standard-library module ``expr`` uses that the module does not import (after the
    last top-level import)."""
    mod = expr.split(".", 1)[0] if "." in expr else ""
    if mod not in STDLIB:
        return src
    try:
        tree = ast.parse(src)
    except SyntaxError:  # the edit itself does not parse: leave it to the caller's check, which rejects it
        return src
    for n in tree.body:
        if isinstance(n, ast.Import) and any(a.name == mod and a.asname is None for a in n.names):
            return src
    last = max((n.end_lineno for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))
                and not (isinstance(n, ast.ImportFrom) and n.module == "__future__")), default=0)
    lines = src.split("\n")
    return "\n".join(lines[:last] + [f"import {mod}"] + lines[last:])


def enumerate_candidates(index: Index, sites: list[Site], feature: Any, terms: set[str], raises: list[str], *,
                         per_site: int = 5000, per_slot: int = 15,
                         templates: list[str] | None = None) -> list[Candidate]:
    """Every candidate patch for the sites, described (not yet applied), in a deterministic order: fill rank band,
    template prior, site rank, fill rank, line. ``materialize`` applies one."""
    lits = spec_literals(feature)
    out: list[Candidate] = []
    for si, site in enumerate(sites):
        f = index.funcs[site.key]
        if f.kind != "def":
            continue
        src = index.files[f.path]
        n_site = 0
        for pos in positions(index, site):
            scope = scope_at(index, f, pos.line)
            kinds = {pos.kind, "stmt"} if pos.kind in ("literal-stmt", "before-return") else {pos.kind}
            for tname, tpl in TEMPLATES.items():
                if templates is not None and tname not in templates:
                    continue
                if not kinds & set(tpl["on"]):
                    continue
                prior = template_prior(feature, tname)
                for fi, fl in enumerate(fills_for(tname, scope, terms, lits, f, src, pos, raises)):
                    if fi >= per_slot or n_site >= per_site:
                        break
                    out.append(Candidate(cand_id(pos.id, tname, fl), site.id, pos.id, tname, fl, f.path, site.key,
                                         pos.line, rank=(si, prior, fi, pos.line), snippet=pos.snippet))
                    n_site += 1
    out.sort(key=lambda c: (heuristic_key(c, terms), c.id))
    return out


W_PRIOR, W_SITE, W_FILL, W_POS = 2.0, 0.15, 0.5, 1.5  # heuristic weights (tuned on dev)


def heuristic_key(c: Candidate, terms: set[str]) -> float:
    """The no-model order: template prior for the spec's op families, site rank, fill rank, and how many of the
    spec's terms the edited statement mentions."""
    site_rank, prior, fill_rank, _line = c.rank
    pos_rel = len(words(c.snippet) & terms)
    return W_PRIOR * prior + W_SITE * site_rank + W_FILL * fill_rank - W_POS * pos_rel


def materialize(index: Index, cand: Candidate) -> Candidate | None:
    """Apply a candidate's edit to its file (None when the edit does not apply or does not parse)."""
    if cand.new_source is not None or cand.new_files is not None:
        return cand
    from repoforge.advisor import create

    if cand.template == "bundle":
        return materialize_bundle(index, cand)
    if cand.template in create.KINDS:
        return create.materialize(index, cand)
    f = index.funcs[cand.func]
    src = index.files[f.path]
    pos = next((p for p in positions(index, _site_of(index, cand)) if p.id == cand.position), None)
    if pos is None:
        return None
    new = apply(cand.template, src, f, pos, cand.fills)
    if new is None or new == src or not parses(new):
        return None
    cand.new_source = new
    return cand


def make_bundle(parts: list[Candidate]) -> Candidate:
    """A candidate made of other candidates (Phase 5): its id is a hash of the part ids in order."""
    from repoforge.advisor.create import bundle_id

    ids = [p.id for p in parts]
    paths = sorted({p.path for p in parts})
    return Candidate(bundle_id(ids), "bundle", "bundle", "bundle", {"parts": "+".join(ids)}, ",".join(paths),
                     parts=list(parts), snippet=" + ".join(p.template for p in parts))


def materialize_bundle(index: Index, cand: Candidate) -> Candidate | None:
    """Apply every part and merge their hunks (None when a part does not apply or two parts overlap)."""
    from repoforge.advisor.create import merge

    got = []
    for p in cand.parts:
        m = materialize(index, p)
        if m is None:
            return None
        got.append(m.files())
    files = merge(index.files, got)
    if files is None or any(not parses(t) for t in files.values()):
        return None
    cand.new_files = files
    return cand


def _site_of(index: Index, cand: Candidate) -> Site:
    f = index.funcs[cand.func]
    return Site(cand.site, f.path, f.qualname, f.kind, f.start, 0, 0.0, "", "")


def take(index: Index, cands: list[Candidate], n: int, *, start: int = 0) -> tuple[list[Candidate], int]:
    """The next ``n`` candidates that apply, from ``start``; returns them and the index after the last one taken."""
    got: list[Candidate] = []
    i = start
    while i < len(cands) and len(got) < n:
        c = materialize(index, cands[i])
        i += 1
        if c is not None:
            got.append(c)
    return got, i
