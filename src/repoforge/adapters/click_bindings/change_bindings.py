"""Phase 1 click bindings for *changes* to existing behaviour (compiling a replay spec onto a commit's parent).

Phase 0's bindings only add new API. A replay spec describes the behaviour at commit ``C`` in full, so when it is
compiled onto the parent ``P`` most of its operations are already implemented by click (``native``), and the
bindings only have to produce the difference. Each unit here is a template plus holes, like Phase 0's:

  unit                         anchor (click)                          holes / candidates
  ---------------------------  --------------------------------------  -------------------------------------------
  message method (new_function  the owner class in types.py / core.py   none: the message comes from the format_error
    with ``returns``)                                                  template, its fields from the type's attributes
  relax declaration            Option.__init__ / Parameter.__init__    none: the parent's error message, observed by
                                                                       declaring the fixture at P, names the guard
  default-table entry          Option.__init__                         insertion point (after each top-level
                                                                       statement mentioning ``self.default``; first
                                                                       candidate: no edit), the "no default declared"
                                                                       expression (locals named like default+missing)

``native(f, op)`` lists what click provides by itself given the fixture's declarations; a wrong claim is caught by
the replay's tests, never assumed correct.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from repoforge.adapters.click_bindings.edits import (
    AddMethod, Edit, InsertInMethod, RemoveRaiseGuard, assigned_names, raise_messages, top_level_statements,
)
from repoforge.ir.models import Feature

CORE = "src/click/core.py"
TYPES = "src/click/types.py"


from repoforge.adapters.click_bindings.bindings import Unbindable  # noqa: E402 - one exception for every binding


def _class_file(pristine: dict[str, str], cls: str) -> str | None:
    for path in (TYPES, CORE):
        if re.search(rf"^class {re.escape(cls)}\b", pristine.get(path, ""), re.M):
            return path
    return None


# --- native: what click already does, given the fixture -------------------------------------------------


def native(f: Feature, o: Any) -> str | None:
    """Why click implements ``o`` natively for this fixture (None: it needs a binding)."""
    if o.op == "validate" and o.predicate.kind == "required" and f.param(o.param).attrs.get("required"):
        return "click's required=True raises MissingParameter"
    if o.op == "validate" and o.predicate.kind == "one_of":
        p = f.param(o.param)
        if p.type == "Choice" and list(p.type_args.get("choices", [])) == list(o.predicate.values) \
                and o.predicate.case_sensitive == p.type_args.get("case_sensitive", True):
            return "click.Choice validates membership"
    if o.op == "accumulate" and o.max_count is None:
        p = f.param(o.param)
        if p.multiple or p.count:
            return "click collects multiple / counts count options"
    return None


# --- message method ------------------------------------------------------------------------------------


def _sig_args(signature: str) -> list[str]:
    m = re.search(r"\(([^)]*)\)", signature)
    if not m:
        return []
    return [a.strip().split(":")[0].split("=")[0].strip() for a in m.group(1).split(",") if a.strip()
            and a.strip() != "self"]


def message_method_unit(f: Feature, api: Any, pristine: dict[str, str], message_expr: Any, Unit: Any) -> Any:
    path = _class_file(pristine, api.owner)
    if path is None:
        raise Unbindable(f"class {api.owner} not found at this commit")
    args = _sig_args(api.signature)
    if len(args) != 1:
        raise Unbindable(f"{api.owner}.{api.name}: only one-argument message methods are bound")
    arg = args[0]
    exprs = {"raw.repr": f"repr({arg})", "raw.str": f"str({arg})",
             "choices": "\", \".join(map(str, self.choices))",
             "choices.repr": "\", \".join(map(repr, self.choices))"}
    msg = message_expr(f, api.returns, exprs)
    doc = (api.doc or f"The message for an invalid {arg}.").strip().replace('"""', "'''")

    def render(_: dict[str, Any]) -> list[Edit]:
        src = f"def {api.name}(self, {arg}: t.Any) -> str:\n    \"\"\"{doc}\"\"\"\n    return {msg}\n"
        return [AddMethod(path, f"{api.owner}.{api.name}", cls=api.owner, source=src)]
    return Unit(name=f"api:{api.name}", ops=[], render=render)


# --- fixture admissibility at the target commit ----------------------------------------------------------


def probe_declarations(f: Feature, checkout: Path) -> list[dict[str, str]]:
    """Declare each fixture parameter alone against ``checkout``'s click; report the errors raised."""
    from repoforge.adapters.click_bindings.tests_render import param_decorator, uses_none_default

    from repoforge.adapters.click_bindings.tests_render import EAGER_HELPERS

    from repoforge.adapters.click_bindings import extensions as ext_render

    pre = [x for block in ext_render.preambles(f) for x in block.splitlines()]  # Phase 2 Stage 7
    lines = ["import json, click", *EAGER_HELPERS.splitlines(), *pre, "defaults = {}", "plain = True", "out = []",
             "_UNSET = object()",
             f"NONE_IS_VALUE = {uses_none_default(f)!r}",
             "def _default(defaults, name, fallback):",
             "    value = defaults.get(name, fallback)",
             "    return {} if value is _UNSET or (value is None and not NONE_IS_VALUE) else {'default': value}"]
    new_types = {a.name for a in f.api if a.kind == "new_type"}
    for p in f.command.params:
        if p.type in new_types:  # the feature adds this type: declare the parameter without it
            p = p.model_copy(update={"type": "str"})
        deco = param_decorator(f, p).strip()
        lines += ["try:", f"    {deco[1:]}(lambda **kw: None)",
                  "except Exception as exc:",
                  f"    out.append({{'param': {p.name!r}, 'error': type(exc).__name__, 'message': str(exc)}})"]
    lines.append("print('PROBE' + json.dumps(out))")
    env = {**os.environ, "PYTHONPATH": str(checkout / "src" if (checkout / "src").is_dir() else checkout),
           "PYTHONDONTWRITEBYTECODE": "1"}
    proc = subprocess.run([sys.executable, "-c", "\n".join(lines)], capture_output=True, text=True, env=env,
                          timeout=120, encoding="utf-8")
    for line in proc.stdout.splitlines():
        if line.startswith("PROBE"):
            return json.loads(line[5:])
    return [{"param": "*", "error": "probe-failed", "message": (proc.stderr or proc.stdout)[-300:]}]


def relax_units(f: Feature, pristine: dict[str, str], checkout: Path | None, Unit: Any) -> list[Any]:
    if checkout is None:
        return []
    units = []
    seen: set[str] = set()
    for err in probe_declarations(f, checkout):
        if err["message"] in seen:
            continue  # one guard rejects several fixture params: remove it once
        seen.add(err["message"])
        if err["error"] not in ("TypeError", "ValueError"):
            raise Unbindable(f"declaring {err['param']} fails at this commit: {err['error']}: {err['message']}")
        where = None
        for cls, meth in (("Option", "__init__"), ("Parameter", "__init__")):
            if err["message"] in raise_messages(pristine[CORE], cls, meth):
                where = (cls, meth)
                break
        if where is None:
            q = next((x for x in f.command.params if x.name == err["param"]), None)
            if q is not None and q.kind == "argument" and "unexpected keyword argument 'help'" in err["message"]:
                continue  # Phase 2 Stage 5: bound by argument_help_units
            raise Unbindable(f"declaring {err['param']} raises {err['message']!r}; no guard with that literal")
        cls, meth = where

        def render(_: dict[str, Any], cls: str = cls, meth: str = meth, msg: str = err["message"]) -> list[Edit]:
            return [RemoveRaiseGuard(CORE, f"{cls}.{meth} accepts the declaration", cls=cls, meth=meth, message=msg)]
        units.append(Unit(name=f"relax:{err['param']}", ops=[], render=render))
    return units


# --- default table: the IR's value when no default is declared --------------------------------------------


DEFAULT_ENTRY = """\
if <<cond>> and <<missing>>:
    self.default = <<value>>
"""


def default_units(f: Feature, pristine: dict[str, str], Unit: Any, Hole: Any, fill: Any) -> list[Any]:
    """IR default-table entries click's parent may not have: a multiple flag without a declared default is ()."""
    combos = []
    for p in f.command.params:
        if p.kind == "flag" and p.multiple and not p.has_default:
            if ("self.is_flag and self.multiple", "()") not in combos:
                combos.append(("self.is_flag and self.multiple", "()"))
    if not combos:
        return []
    stmts = top_level_statements(pristine[CORE], "Option", "__init__")
    after = [i + 1 for i, s in enumerate(stmts) if "self.default" in s]
    missing = [n for n in assigned_names(pristine[CORE], "Option", "__init__")
               if "default" in n and "missing" in n] or ["self.default is None"]
    holes = [Hole("index", [None, *after], "no edit, or after each top-level statement of Option.__init__ that "
                                           "mentions self.default"),
             Hole("missing", missing, "locals of Option.__init__ named like default + missing")]

    def render(v: dict[str, Any]) -> list[Edit]:
        if v["index"] is None:
            return []
        src = "\n".join(fill(DEFAULT_ENTRY, cond=c, missing=v["missing"], value=val) for c, val in combos)
        return [InsertInMethod(CORE, "default-table entry in Option.__init__", cls="Option", meth="__init__",
                               index=v["index"], source=src)]
    return [Unit(name="default-table", ops=[], holes=holes, render=render)]


# --- precedence as data (Stage 2.4) ----------------------------------------------------------------------

PRECEDENCE_STEP = {
    "cli": "value = opts.get(self.name, UNSET)\nif value is not UNSET:\n    return value, ParameterSource.COMMANDLINE\n",
    "env": "value = self.value_from_envvar(ctx)\nif value is not None:\n    return value, ParameterSource.ENVIRONMENT\n",
    "config": ("value = ctx.lookup_default(self.name)\nif value is not None or ctx._default_map_has(self.name):\n"
               "    return value, ParameterSource.DEFAULT_MAP\n"),
    "default": "value = self.get_default(ctx)\nif value is not UNSET:\n    return value, ParameterSource.DEFAULT\n",
}


def _selectors(f: Feature, name: str) -> list[str]:
    """Code that is true exactly for the fixture parameter ``name`` (candidates, in search order)."""
    p = f.param(name)
    out = []
    for k in p.api_args:
        out.append(f"getattr(self, {k!r}, None)")
    if p.type not in ("str", "int", "bool", "float", "Choice", "Path", "IntRange"):
        out.append(f"isinstance(self.type, types.{p.type})")
    for q in f.command.params:
        for k, v in q.api_args.items():
            if isinstance(v, (list, tuple)) and name in v:
                out.append(f"any({name!r} == n and self.name == n for o in ctx.command.params "
                           f"for n in getattr(o, {k!r}, ()) or ())")
    return list(dict.fromkeys(out))


def precedence_units(f: Feature, pristine: dict[str, str], ops: list[Any], Unit: Any, Hole: Any) -> list[Any]:
    """A resolve_precedence op with a non-standard order: compile its order list into Parameter.consume_value."""
    units = []
    stmts = top_level_statements(pristine[CORE], "Parameter", "consume_value")
    at = 1 if stmts and stmts[0].lstrip().startswith(('"""', "'''", 'r"""')) else 0
    for o in ops:
        sel = _selectors(f, o.param)
        if not sel:
            raise Unbindable(f"precedence {list(o.order)} for {o.param}: no API keyword, type or reference "
                             "selects this parameter, so a per-parameter order cannot be bound")
        steps = "".join(PRECEDENCE_STEP[s] for s in o.order)
        holes = [Hole("selector", sel, f"expressions that select {o.param} (its API keywords, type, references)")]

        def render(v: dict[str, Any], steps: str = steps, oid: str = o.id) -> list[Edit]:
            body = "\n".join("    " + ln if ln else ln for ln in steps.splitlines())
            src = f"if {v['selector']}:\n{body}\n    return UNSET, ParameterSource.DEFAULT\n"
            return [InsertInMethod(CORE, f"precedence order of {oid}", cls="Parameter", meth="consume_value",
                                   index=at, source=src)]
        units.append(Unit(name=f"precedence:{o.param}", ops=[o.id], holes=holes, render=render))
    return units


# --- merge: arbitration of a shared destination (Stage 2.2) ---------------------------------------------

SLOT_CAPTURE = """\
_slot_value = ctx.params.get(self.name, UNSET)
_slot_source = ctx.get_parameter_source(self.name)
_slot_explicit = ctx.__dict__.setdefault("_param_default_explicit", {}).get(self.name, False)
"""

SLOT_WRITE = """\
if self.expose_value:
    _win = <<win>>

    if _win:
        ctx.set_parameter_source(self.name, source)
        ctx.params[self.name] = value
        ctx.__dict__.setdefault("_param_default_explicit", {})[self.name] = self._default_explicit
    elif _slot_source is not None:
        ctx.set_parameter_source(self.name, _slot_source)
"""


def _win_expr(op: Any) -> str:
    empty = "_slot_value is UNSET or _slot_source is None"
    tie = {"last-wins": "True", "first-wins": "False", "error": "True",
           "explicit-over-default": ("not (source == ParameterSource.DEFAULT and _slot_explicit"
                                     " and not self._default_explicit)")}[op.policy]
    if op.by_source:
        return f"({empty}) or source < _slot_source or (source == _slot_source and {tie})"
    return f"({empty}) or ({tie})"


def merge_units(f: Feature, pristine: dict[str, str], ops: list[Any], Unit: Any) -> list[Any]:
    """One arbitration template for every merge op of the feature (they must agree on the policy)."""
    if len({(o.policy, o.by_source) for o in ops}) != 1:
        raise Unbindable("merge ops with different policies: click has one arbitration for every shared name")
    if any(o.policy == "error" for o in ops):
        raise Unbindable("merge policy 'error' has no click binding")
    op = ops[0]
    if "ctx.params[self.name] = value" not in pristine[CORE]:
        raise Unbindable("no 'ctx.params[self.name] = value' write in core.py at this commit")

    def render(_: dict[str, Any]) -> list[Edit]:
        from repoforge.adapters.click_bindings.bindings import fill
        from repoforge.adapters.click_bindings.edits import (
            InsertAfterStatementContaining, InsertInMethod, ReplaceStatementContaining,
        )
        stmts = top_level_statements(pristine[CORE], "Parameter", "handle_parse_result")
        at = 1 if stmts and stmts[0].lstrip().startswith(('"""', "'''")) else 0
        return [
            InsertAfterStatementContaining(CORE, "Parameter records an explicit default", cls="Parameter",
                                           meth="__init__", needle="self.default",
                                           source="self._default_explicit: bool = default is not UNSET\n"),
            InsertInMethod(CORE, "handle_parse_result captures the slot", cls="Parameter",
                           meth="handle_parse_result", index=at, source=SLOT_CAPTURE),
            ReplaceStatementContaining(CORE, "handle_parse_result arbitrates the slot", cls="Parameter",
                                       meth="handle_parse_result", needle="ctx.params[self.name] = value",
                                       source=fill(SLOT_WRITE, win=_win_expr(op))),
        ]
    return [Unit(name="merge:arbitration", ops=[o.id for o in ops], render=render)]


# --- declare_check: a constructor check in Option.__init__ (Stage 4) -----------------------------------


def _cond(o: Any) -> str:
    parts = []
    for t in o.when:
        a = f"self.{t.attr}"
        if t.lt is not None:
            parts.append(f"isinstance({a}, int) and {a} < {t.lt!r}")
        elif t.gt_attr is not None:
            parts.append(f"{a} is not None and self.{t.gt_attr} is not None and {a} > self.{t.gt_attr}")
        elif t.is_ is None:
            parts.append(f"{a} is None")
        elif t.is_ is True:
            parts.append(a)
        elif t.is_ is False:
            parts.append(f"not {a}")
        else:
            parts.append(f"{a} == {t.is_!r}")
    return " and ".join(parts)


def probe_attrs(checkout: Path, attrs_list: list[dict[str, Any]]) -> list[tuple[str, str] | None]:
    """Construct ``click.Option(['--opt'], **attrs)`` at ``checkout`` for each; the error raised, if any."""
    lines = ["import json, click", "out = []"]
    for a in attrs_list:
        lines += ["try:", f"    click.Option(['--opt'], **{a!r})", "    out.append(None)",
                  "except Exception as exc:", "    out.append([type(exc).__name__, str(exc)])"]
    lines.append("print('PROBE' + json.dumps(out))")
    env = {**os.environ, "PYTHONPATH": str(checkout / "src" if (checkout / "src").is_dir() else checkout),
           "PYTHONDONTWRITEBYTECODE": "1"}
    proc = subprocess.run([sys.executable, "-c", "\n".join(lines)], capture_output=True, text=True, env=env,
                          timeout=120, encoding="utf-8")
    for line in proc.stdout.splitlines():
        if line.startswith("PROBE"):
            return [tuple(x) if x else None for x in json.loads(line[5:])]
    raise Unbindable("declaration probe failed: " + (proc.stderr or proc.stdout)[-300:])


def declare_units(f: Feature, pristine: dict[str, str], ops: list[Any], Unit: Any, Hole: Any,
                  checkout: Path | None = None) -> list[Any]:
    import string

    from repoforge.synth.cases import derive_decl_cases

    if checkout is not None:  # a check the target commit already enforces with the same message is native
        bad = {c.op_id: c.attrs for c in derive_decl_cases(f) if c.label == "violates"}
        seen = probe_attrs(checkout, [bad[o.id] for o in ops if o.id in bad])
        native_ids = set()
        for o, got in zip([o for o in ops if o.id in bad], seen):
            from repoforge.ir.interpreter import declare
            want = declare(f, ("--opt",), bad[o.id])
            if got is not None and (got[0], got[1]) == (want.error_class, want.message):
                native_ids.add(o.id)
        ops = [o for o in ops if o.id not in native_ids]
        if not ops:
            return []

    stmts = top_level_statements(pristine[CORE], "Option", "__init__")
    sup = next((i for i, x in enumerate(stmts) if "super().__init__" in x), None)
    if sup is None:
        raise Unbindable("Option.__init__ has no super().__init__ call at this commit")
    holes = [Hole("index", [-1, *range(sup + 1, len(stmts))],
                  "end of Option.__init__, then every statement boundary after super().__init__")]

    def render(v: dict[str, Any]) -> list[Edit]:
        blocks = []
        for o in ops:
            names = {n for _, n, _, _ in string.Formatter().parse(o.template) if n}
            args = []
            for n in sorted(names):
                if n == "name":
                    args.append("name=self.opts[0] if self.opts else self.name")
                elif n.startswith("attr_"):
                    args.append(f"{n}=self.{n[5:]}")
            msg = f"{o.template!r}.format({', '.join(args)})" if args else repr(o.template)
            blocks.append(f"if {_cond(o)}:\n    raise {o.error_class}({msg})\n")
        return [InsertInMethod(CORE, "declaration checks in Option.__init__", cls="Option", meth="__init__",
                               index=v["index"], source="\n".join(blocks))]
    return [Unit(name="declare-checks", ops=[o.id for o in ops], holes=holes, render=render)]


# --- activate: three parameters, three templates (Stage 3) -------------------------------------------------

SENTINEL_TEST = {
    "all-flags": "value is True and self.is_flag",
    "non-bool-flags": "value is True and self.is_flag and not self.is_bool_flag",
}

ENV_FLAG_VALUE = """\
if self.is_flag and self.flag_value:
    return str(self.flag_value)
"""

OPTIONAL_MULTIPLE = """\
if self.multiple and value is not None and not isinstance(value, str) and any(
    v is <<sentinel>> for v in value
):
    value = [self.flag_value if v is <<sentinel>> else v for v in value]
    source = ParameterSource.COMMANDLINE
"""


def _uniform_sentinel_equivalent(f: Feature, rule: str) -> bool:
    """Is the spec, with ``rule`` as the default=True sentinel of every activate op, observably the same?"""
    from repoforge.synth.mutants import equivalent

    data = f.model_dump(mode="json")
    for o in data["ops"]:
        if o["op"] == "activate":
            o["default_true_sentinel"] = rule
    try:
        return equivalent(f, Feature.model_validate(data))["equivalent"]
    except Exception:  # noqa: BLE001 - an invalid variant is not equivalent
        return False


def activate_units(f: Feature, pristine: dict[str, str], ops: list[Any], Unit: Any) -> list[Any]:
    """One unit per activate parameter whose behaviour needs code; parameters click already has need none.

    * ``default_true_sentinel`` all-flags / non-bool-flags: rewrite click's ``value is True and self.is_flag``
      test in Option.get_default (where it exists; at the pin non-bool-flags is native);
    * ``env: flag_value_if_set``: Option.value_from_envvar returns ``str(flag_value)`` for a flag;
    * an optional-value option with ``multiple``: Option.consume_value replaces the parser's placeholder.
    """
    from repoforge.adapters.click_bindings.bindings import fill
    from repoforge.adapters.click_bindings.edits import (
        InsertAfterStatementContaining, RewriteIfTest, if_test_exists,
    )

    from repoforge.adapters.click_bindings.bindings import Hole

    edits_by_unit: dict[str, Any] = {}
    resolved_notes: dict[str, list[str]] = {}  # Phase 2: which anchor alternative each unit resolved
    units_extra: list[Any] = []
    core = pristine[CORE]
    from repoforge.ir import eras

    rules = {eras.activate_rule(f, o, "default_true_sentinel") for o in ops
             if f.param(o.param).kind == "flag" and f.param(o.param).has_flag_value}
    rules &= set(SENTINEL_TEST)
    if len(rules) > 1:
        # Phase 2: a delta stated on some flags and the era's rule inherited by others. Click has one rule for all
        # flags; take the single rule that, given to every flag, the interpreter cannot tell from the spec.
        rules = {r for r in sorted(rules) if _uniform_sentinel_equivalent(f, r)}
        if len(rules) != 1:
            raise Unbindable("activate ops disagree on the default=True sentinel; click has one rule for all flags")
    if rules:
        rule = rules.pop()
        # Phase 2 Stage 2.3: where the sentinel is decided depends on the version (anchor rule, anchors.py)
        from repoforge.adapters.click_bindings.anchors import RULES as ANCHOR_RULES, resolve
        from repoforge.adapters.click_bindings.edits import module_names

        hit = resolve("flag-default-sentinel", pristine)
        n_alts = len(ANCHOR_RULES["flag-default-sentinel"])
        if hit is not None and hit[1].name == "get_default-if-test":
            resolved_notes["activate:sentinel"] = [
                f"flag-default-sentinel: {hit[1].name} (alternative {hit[0] + 1} of {n_alts})"]
            edits_by_unit["activate:sentinel"] = lambda rule=rule: [RewriteIfTest(
                CORE, "default=True sentinel scope", cls="Option", meth="get_default",
                needles=("value is True", "is_flag"), new_test=SENTINEL_TEST[rule])]
        elif hit is not None and hit[1].name == "init-after-flag-default" and rule in SENTINEL_TEST:
            resolved_notes["activate:sentinel"] = [
                f"flag-default-sentinel: {hit[1].name} (alternative {hit[0] + 1} of {n_alts})"]
            unset = "UNSET" if "UNSET" in module_names(core) else "None"
            scope = "" if rule == "all-flags" else " and not isinstance(self.flag_value, bool)"
            src = (f"if self.default is True and self.flag_value is not {unset}{scope}:\n"
                   "    self.default = self.flag_value\n")
            edits_by_unit["activate:sentinel"] = lambda src=src: [InsertAfterStatementContaining(
                CORE, "a flag's default=True aligns to its flag_value", cls="Option", meth="__init__",
                needle="self.default = False", source=src)]
        elif rule != "non-bool-flags":
            raise Unbindable(f"default=True sentinel {rule}: no anchor alternative of flag-default-sentinel resolves "
                             "at this commit")
    env_ops = [o for o in ops if eras.activate_rule(f, o, "env") == "flag_value_if_set"]
    gated = [o for o in env_ops if f.param(o.param).api_args]
    if env_ops and "def value_from_envvar" not in core:
        raise Unbindable("no Option.value_from_envvar at this commit")
    if gated:  # a new keyword turns presence activation on for the options that set it
        sel = list(dict.fromkeys(x for o in gated for x in _selectors(f, o.param)))
        act = [x for x in ("self.flag_activation_value", "self.flag_value") if x.split(".")[1] in core]
        holes_env = [Hole("selector", sel, "expressions selecting the options with the keyword"),
                     Hole("activation", act, "attributes holding a flag's activation value")]

        def r_env(v: dict[str, Any]) -> list[Edit]:
            return [InsertAfterStatementContaining(
                CORE, "the keyword's envvar presence activates the flag", cls="Option", meth="value_from_envvar",
                needle="if rv is None", source=f"if {v['selector']} and self.is_flag:\n    return {v['activation']}\n")]
        units_extra.append(Unit(name="activate:env-presence", ops=[o.id for o in gated], holes=holes_env,
                                render=r_env))
    elif env_ops:
        edits_by_unit["activate:env"] = lambda: [InsertAfterStatementContaining(
            CORE, "a flag's envvar gives flag_value", cls="Option", meth="value_from_envvar",
            needle="if rv is None", source=ENV_FLAG_VALUE)]
    if any(f.param(o.param).kind == "option" and f.param(o.param).has_flag_value and f.param(o.param).multiple
           for o in ops):
        sentinel = "_flag_needs_value" if "_flag_needs_value" in core else "FLAG_NEEDS_VALUE"
        edits_by_unit["activate:optional-multiple"] = lambda sentinel=sentinel: [InsertAfterStatementContaining(
            CORE, "multiple optional-value option uses flag_value", cls="Option", meth="consume_value",
            needle="super().consume_value", source=fill(OPTIONAL_MULTIPLE, sentinel=sentinel))]
    units = list(units_extra)
    for name, make in edits_by_unit.items():
        units.append(Unit(name=name, ops=[o.id for o in ops], render=lambda _v, make=make: make(),
                          resolved=resolved_notes.get(name, [])))
    if not units:
        units.append(Unit(name="activate:native", ops=[o.id for o in ops], render=lambda _v: []))
    return units


# --- help records (Stage 5): one template per help-fragment parameter ----------------------------------

HELP_SPEC = """\
def <<name>>(self, ctx: Context) -> str:
    \"\"\"The left column of this option's help record, even when the option is hidden.\"\"\"
    hidden, self.hidden = self.hidden, False

    try:
        record = self.get_help_record(ctx)
    finally:
        self.hidden = hidden

    return record[0] if record else ""
"""


def help_units(f: Feature, pristine: dict[str, str], Unit: Any, Hole: Any) -> list[Any]:
    """Help-fragment parameters whose behaviour the target commit lacks, each as one small template.

    The names, help and hidden slots and the default extra's standard renderings are native (click's own
    get_help_record); a wrong native claim is caught by the replay's help tests.
    """
    from repoforge.adapters.click_bindings.bindings import fill
    from repoforge.adapters.click_bindings.edits import (
        AddImport, AddMethod, InsertAfterStatementContaining, InsertElifBeforeElse, InsertInMethod,
        ReplaceExpression, method_source,
    )

    core = pristine[CORE]
    frs = [o for o in f.ops if o.op == "help_fragment"]
    units: list[Any] = []
    rec_meth = "get_help_extra" if method_source(core, "Option", "get_help_extra") else "get_help_record"
    rec_src = method_source(core, "Option", rec_meth)
    init_src = method_source(core, "Option", "__init__")
    for a in f.api:
        if a.kind == "new_function" and a.returns_help == "left":
            def r_spec(_v: dict[str, Any], name: str = a.name) -> list[Edit]:
                return [AddMethod(CORE, f"Option.{name}", cls="Option", source=fill(HELP_SPEC, name=name),
                                  after_method="get_help_record")]
            units.append(Unit(name=f"api:{a.name}", ops=[], render=r_spec))
    multiline = any("\n" in str(q.attrs.get("help", "")) for q in f.command.params)  # Phase 2: observable only then
    if multiline and any(o.slot == "help" and o.dedent for o in frs) and init_src and "cleandoc" not in init_src \
            and "help:" in init_src:
        units.append(Unit(name="help:dedent", ops=[], render=lambda _v: [
            AddImport(CORE, "core.py imports inspect", statement="import inspect"),
            InsertInMethod(CORE, "Option dedents its help", cls="Option", meth="__init__", index=0,
                           source="if help:\n    help = inspect.cleandoc(help)\n")]))
    defaults = [o for o in frs if o.slot == "extra" and o.key == "default"]
    from repoforge.ir import eras

    empty = any(q.default == "" for q in f.command.params)  # Phase 2: observable only with an empty-string default
    if empty and any(eras.help_render(f, o).get("empty_string", "quoted") == "quoted" for o in defaults) and rec_src \
            and "'\"\"'" not in rec_src and "default_string" in rec_src:
        names = [n for n in assigned_names(core, "Option", rec_meth) if "default" in n and n != "default_string"]
        holes = [Hole("value", names, f"locals of Option.{rec_meth} holding the default")]

        def r_empty(v: dict[str, Any]) -> list[Edit]:
            return [InsertElifBeforeElse(CORE, "an empty-string default renders as \"\"", cls="Option", meth=rec_meth,
                                         needle="default_string =",
                                         test=f'isinstance({v["value"]}, str) and {v["value"]} == ""',
                                         body="default_string = '\"\"'")]
        units.append(Unit(name="help:empty-string", ops=[], holes=holes, render=r_empty))
    def _switch(o: Any) -> bool:
        ps = [f.param(n) for n in o.params] if o.params else list(f.command.params)
        return any(q.kind == "flag" and q.secondary for q in ps)

    if any(o.default_from == "default_map" and _switch(o) for o in defaults) and \
            "self.opts if self.default else self.secondary_opts" in rec_src:
        names = [n for n in assigned_names(core, "Option", rec_meth) if "default" in n and n != "default_string"]
        holes = [Hole("value", names, f"locals of Option.{rec_meth} holding the resolved default")]
        units.append(Unit(name="help:switch-default", ops=[], holes=holes, render=lambda v: [ReplaceExpression(
            CORE, "a switch's help default reads the resolved default", cls="Option", meth=rec_meth,
            old="self.opts if self.default else self.secondary_opts",
            new=f"self.opts if {v['value']} else self.secondary_opts")]))
    seps = {o.label_separator for o in frs if o.slot == "help"}
    if seps and "help + deprecated_message" in init_src:
        sep = seps.pop()
        units.append(Unit(name="help:label-separator", ops=[], render=lambda _v, sep=sep: [ReplaceExpression(
            CORE, "help and deprecation label joined by the separator", cls="Option", meth="__init__",
            old="help + deprecated_message", new=f'f"{{help}}{sep}{{deprecated_message}}"')]))
    for o in frs:  # an extra item from a declared attribute or new keyword
        if o.slot != "extra" or o.key != "attr":
            continue
        params = list(o.params) or [q.name for q in f.command.params]
        sel = list(dict.fromkeys(x for n in params for x in _selectors(f, n))) or ["True"]
        gate = " and ".join(f"getattr(self, {w.attr!r}, None)" for w in o.when if w.truthy)
        holes_a = [Hole("selector", sel, "expressions selecting the options the fragment applies to")]

        def r_attr(v: dict[str, Any], o: Any = o, gate: str = gate) -> list[Edit]:
            cond = " and ".join(x for x in (v["selector"], gate, f"self.{o.attr} is not None") if x)
            src = (f"if {cond}:\n    extra_items.append({o.template!r}.format(value=self.{o.attr}))\n")
            return [InsertAfterStatementContaining(CORE, f"help extra from {o.attr}", cls="Option",
                                                   meth="get_help_record", needle='if "required" in extra',
                                                   source=src)]
        units.append(Unit(name=f"help:attr:{o.id}", ops=[], holes=holes_a, render=r_attr))
    units += _show_default_units(f, pristine, defaults, rec_meth, rec_src, Unit, Hole)
    return units


def _variant_equivalent(f: Feature, change: Any) -> bool:
    """Is the spec, changed by ``change(data)`` (in place on its JSON form), observably the same?"""
    from repoforge.synth.mutants import equivalent

    data = f.model_dump(mode="json")
    change(data)
    try:
        return equivalent(f, Feature.model_validate(data))["equivalent"]
    except Exception:  # noqa: BLE001 - an invalid variant is not equivalent
        return False


def _show_default_units(f: Feature, pristine: dict[str, str], defaults: list[Any], rec_meth: str, rec_src: str,
                        Unit: Any, Hole: Any) -> list[Any]:
    """Phase 2 Stage 2.2/2.3: the default extra's settings and renderings that the parent lacks.

    * settings: a parent that ORs Option.show_default with Context.show_default is native for a spec whose
      settings combine by OR, and for any spec whose fixture cannot tell OR from its precedence (the equivalence
      filter decides). Otherwise the precedence option > context is a **two-site** template: Option.__init__'s
      ``show_default`` keyword defaults to None, and the help extra reads the option's setting unless it is None.
      The OR expression is found by the version-aware anchor rule ``help-show-default``.
    * an empty default string is not shown (the oracle never shows ``default: `` with nothing after it): the
      parent's ``extra.append(... default ...)`` is guarded by ``if default_string:``.
    * ``bool_flag_false: hidden``: a single boolean flag's False default is not shown (an elif in the default chain).
    """
    from repoforge.adapters.click_bindings.anchors import RULES, resolve
    from repoforge.adapters.click_bindings.edits import (
        GuardStatementContaining, InsertElifBeforeElse, ReplaceExpression, SetKeywordDefault,
    )
    from repoforge.ir import eras

    units: list[Any] = []
    core = pristine[CORE]
    if not defaults:
        return units
    ors = "self.show_default or ctx.show_default"
    hit = resolve("help-show-default", pristine)
    if hit is not None and ors in method_source_of(core, hit[1]):
        alt_i, alt = hit
        combine = {eras.settings_combine(f, o) for o in defaults}
        order = {tuple(eras.settings_order(f, o)) for o in defaults}

        def as_or(data: dict) -> None:
            for o in data["ops"]:
                if o["op"] == "help_fragment" and o.get("slot") == "extra" and o.get("key") == "default":
                    o["settings_combine"] = "or"
        if combine != {"or"} and not _variant_equivalent(f, as_or):
            if order != {("option", "context")} or combine != {"precedence"}:
                raise Unbindable(f"show_default settings {sorted(order)} / {sorted(combine)}: only the precedence "
                                 "option > context has a template")
            new = "(self.show_default if self.show_default is not None else ctx.show_default)"
            units.append(Unit(
                name="help:show-default-precedence", ops=[], anchors=("Option.__init__", f"Option.{alt.meth}"),
                resolved=[f"help-show-default: {alt.name} (alternative {alt_i + 1} of {len(RULES['help-show-default'])})"],
                render=lambda _v, meth=alt.meth: [
                    SetKeywordDefault(CORE, "Option.show_default defaults to None (not set)", cls="Option",
                                      meth="__init__", param="show_default", value="None"),
                    ReplaceExpression(CORE, "Option.show_default overrides Context.show_default", cls="Option",
                                      meth=meth, old=ors, new=new)]))
    names = [n for n in assigned_names(core, "Option", rec_meth) if "default" in n and n != "default_string"]
    append = 'extra.append(_("default: {default}")'
    if "default_string" in rec_src and append in rec_src and "if default_string:" not in rec_src \
            and any(q.multiple for q in f.command.params):  # an empty tuple is the default that renders as ""
        units.append(Unit(name="help:hide-empty-default", ops=[], render=lambda _v: [GuardStatementContaining(
            CORE, "an empty default string is not shown", cls="Option", meth=rec_meth, needle=append,
            test="default_string")]))
    if any(eras.help_render(f, o).get("bool_flag_false", "hidden") == "hidden" for o in defaults) \
            and "default_string" in rec_src and "not self.secondary_opts" not in rec_src and names \
            and any(q.kind == "flag" and not q.secondary and q.default is False for q in f.command.params):
        holes = [Hole("value", names, f"locals of Option.{rec_meth} holding the default")]
        units.append(Unit(name="help:bool-flag-false", ops=[], holes=holes, render=lambda v: [InsertElifBeforeElse(
            CORE, "a single boolean flag's False default is not shown", cls="Option", meth=rec_meth,
            needle="default_string =", test=f"self.is_bool_flag and not self.secondary_opts and not {v['value']}",
            body='default_string = ""')]))
    return units


def method_source_of(code: str, alt: Any) -> str:
    from repoforge.adapters.click_bindings.edits import method_source

    return method_source(code, alt.cls, alt.meth)


# --- conditional error fields (Stage 6.2) ---------------------------------------------------------------


def conditional_units(f: Feature, pristine: dict[str, str], Unit: Any) -> list[Any]:
    """A conditional ``(env var: ...)`` hint: the target's ``if self.show_envvar`` guard in Option.get_error_hint
    is rewritten to the field's conditions."""
    from repoforge.adapters.click_bindings.edits import RewriteIfTest, if_test_exists

    units = []
    for o in f.ops:
        if o.op != "format_error":
            continue
        for alias, cf in o.conditional.items():
            if "env var" not in cf.template:
                raise Unbindable(f"conditional field {alias}: only the envvar hint has a click binding")
            if not if_test_exists(pristine[CORE], "Option", "get_error_hint", ("self.show_envvar",)):
                raise Unbindable("no `if self.show_envvar` guard in Option.get_error_hint at this commit")
            test = " and ".join((f"self.{w.attr} is not None" if w.attr == "envvar" else f"self.{w.attr}")
                                if w.truthy else f"not self.{w.attr}" for w in cf.when)
            units.append(Unit(name=f"conditional:{o.id}.{alias}", ops=[], render=lambda _v, test=test: [
                RewriteIfTest(CORE, "the envvar hint is conditional", cls="Option", meth="get_error_hint",
                              needles=("self.show_envvar",), new_test=test)]))
    return units


# --- the implicit help option (Phase 2, Stage 4) -------------------------------------------------------------

DECORATORS = "src/click/decorators.py"

HELP_DEFAULTS = """\
if not param_decls:
    param_decls = ("--help",)

kwargs.setdefault("is_flag", True)
kwargs.setdefault("expose_value", False)
kwargs.setdefault("is_eager", True)
kwargs.setdefault("help", _("Show this message and exit."))
kwargs.setdefault("callback", <<callback>>)
"""


def help_option_units(f: Feature, pristine: dict[str, str], ops: list[Any], Unit: Any, Hole: Any) -> list[Any]:
    """Each help-option rule whose behaviour the parent lacks, as one small template (native otherwise).

    * names in declaration order: Command.get_help_option_names returns ``list(all_names)`` of a set; the template
      returns the context's names in declaration order, deduplicated, keeping only those in the set;
    * invocation order among eager options: Command.get_help_option builds a new option per call, so the parser's
      invocation order never finds it; the template caches it on the command (``CacheFinalReturn``);
    * a declared help option with a custom class: the decorator only defaults ``cls``; the template sets the help
      option's defaults in ``help_option`` itself (decorators.py).
    """
    from repoforge.adapters.click_bindings.bindings import fill
    from repoforge.adapters.click_bindings.edits import (
        CacheFinalReturn, InsertBeforeReturnInFunction, ReplaceStatementContaining, function_source, method_source,
    )
    from repoforge.ir import eras

    core, deco = pristine[CORE], pristine.get(DECORATORS, "")
    base = eras.baseline(f)
    op = ops[0]
    units: list[Any] = []
    names_src = method_source(core, "Command", "get_help_option_names")
    if (op.names_order or base.help_names_order) == "declaration" and "set(ctx.help_option_names)" in names_src \
            and "return list(all_names)" in names_src:
        units.append(Unit(name="help-option:names-order", ops=[op.id], anchors=("Command.get_help_option_names",),
                          render=lambda _v: [ReplaceStatementContaining(
                              CORE, "help option names keep their declaration order", cls="Command",
                              meth="get_help_option_names", needle="return list(all_names)",
                              source="return [name for name in dict.fromkeys(ctx.help_option_names) "
                                     "if name in all_names]\n")]))
    opt_src = method_source(core, "Command", "get_help_option")
    if (op.eager_order or base.help_eager_order) == "invocation" and opt_src and "self._help_option" not in opt_src:
        units.append(Unit(name="help-option:cache", ops=[op.id], anchors=("Command.get_help_option",),
                          render=lambda _v: [CacheFinalReturn(
                              CORE, "the help option is created once per command", cls="Command",
                              meth="get_help_option", attr="_help_option")]))
    custom = [p for p in f.command.params if p.kind == "help" and p.attrs.get("cls")]
    fn_src = function_source(deco, "help_option")
    if custom and fn_src and "is_eager" not in fn_src:
        cands = [x for x in ("HelpOption.show_help",) if "class HelpOption" in deco and "def show_help" in deco]
        if not cands:
            raise Unbindable("help_option: no show_help callback in decorators.py at this commit")
        holes = [Hole("callback", cands, "help-showing callbacks defined in decorators.py")]
        units.append(Unit(name="help-option:decorator-defaults", ops=[op.id], holes=holes,
                          anchors=("decorators.help_option",),
                          render=lambda v: [InsertBeforeReturnInFunction(
                              DECORATORS, "the help-option decorator sets the defaults for any class",
                              func="help_option", source=fill(HELP_DEFAULTS, callback=v["callback"]))]))
    return units


# --- Phase 2 Stage 5: in-family binding gaps of the enlarged dev set ------------------------------------------

ARG_HELP_STORE = """\
if help:
    help = inspect.cleandoc(help)

self.help = help
"""

ARG_HELP_RECORD = """\
def get_help_record(self, ctx: Context) -> tuple[str, str] | None:
    \"\"\"The argument's help record: its metavar and its help, or None without help.\"\"\"
    if self.help is None:
        return None

    return <<metavar>>, self.help
"""


def argument_help_units(f: Feature, pristine: dict[str, str], Unit: Any, Hole: Any) -> list[Any]:
    """An argument with ``help`` that the parent cannot declare (its Argument has no ``help`` keyword): a three-anchor
    template adds the keyword to Argument.__init__, stores the dedented help after super().__init__, and gives
    Argument a help record (metavar, help)."""
    from repoforge.adapters.click_bindings.edits import (
        AddImport, AddKeywordParam, AddMethod, InsertAfterSuperInit, method_params, method_source,
    )
    from repoforge.adapters.click_bindings.bindings import fill

    core = pristine[CORE]
    if not any(p.kind == "argument" and "help" in p.attrs for p in f.command.params):
        return []
    if "help" in [n for n, _ in method_params(core, "Argument", "__init__")]:
        return []
    if not any(o.op == "help_fragment" for o in f.ops):
        return []
    takes_ctx = "ctx" in [n for n, _ in method_params(core, "Argument", "make_metavar")]
    holes = [Hole("metavar", ["self.make_metavar(ctx)" if takes_ctx else "self.make_metavar()"],
                  "Argument.make_metavar's signature at this commit")]

    def render(v: dict[str, Any]) -> list[Edit]:
        out: list[Edit] = [
            AddImport(CORE, "core.py imports inspect", statement="import inspect"),
            AddKeywordParam(CORE, "Argument.__init__ gains help", cls="Argument", meth="__init__",
                            param_source="help: str | None = None"),
            InsertAfterSuperInit(CORE, "Argument stores its help", cls="Argument", source=ARG_HELP_STORE),
        ]
        if not method_source(core, "Argument", "get_help_record"):
            out.append(AddMethod(CORE, "Argument.get_help_record", cls="Argument",
                                 source=fill(ARG_HELP_RECORD, metavar=v["metavar"]), after_method="make_metavar"))
        return out
    return [Unit(name="argument:help", ops=[], holes=holes, render=render,
                 anchors=("Argument.__init__", "Argument.get_help_record"))]


LENIENT_CAST = """\
try:
    return self.type_cast_value(ctx, value)
except BadParameter:
    if ctx.resilient_parsing:
        return value

    raise
"""

LENIENT_HELP_DEFAULT = """\
resilient = ctx.resilient_parsing
ctx.resilient_parsing = True

try:
    default_value = self.get_default(ctx, call=False)
finally:
    ctx.resilient_parsing = resilient
"""


def _invalid_default(p: Any) -> bool:
    if not p.has_default or not isinstance(p.default, str):
        return False
    conv = {"int": int, "float": float}.get(p.type)
    if conv is None:
        return False
    try:
        conv(p.default)
    except ValueError:
        return True
    return False


def lenient_default_units(f: Feature, pristine: dict[str, str], Unit: Any) -> list[Any]:
    """A help record of an option whose declared default is invalid for its type: the parent's help record raises
    while casting the default. Two-site template: Parameter.get_default returns the raw value when the cast fails
    under resilient parsing, and the help record reads the default with resilient parsing on."""
    from repoforge.adapters.click_bindings.edits import ReplaceSimpleStatement, method_source

    core = pristine[CORE]
    if not any(_invalid_default(p) for p in f.command.params) or not any(
            o.op == "help_fragment" and o.slot == "extra" and o.key == "default" for o in f.ops):
        return []
    rec_meth = "get_help_extra" if method_source(core, "Option", "get_help_extra") else "get_help_record"
    gd, rec = method_source(core, "Parameter", "get_default"), method_source(core, "Option", rec_meth)
    needle_cast = "return self.type_cast_value(ctx, value)"
    needle_rec = "default_value = self.get_default(ctx, call=False)"
    if needle_cast not in gd or needle_rec not in rec or "resilient" in rec:
        return []
    return [Unit(name="help:lenient-default", ops=[], anchors=("Parameter.get_default", f"Option.{rec_meth}"),
                 render=lambda _v: [
                     ReplaceSimpleStatement(CORE, "a failed default cast is tolerated under resilient parsing",
                                            cls="Parameter", meth="get_default", needle=needle_cast,
                                            source=LENIENT_CAST),
                     ReplaceSimpleStatement(CORE, "the help record reads the default resiliently", cls="Option",
                                            meth=rec_meth, needle=needle_rec, source=LENIENT_HELP_DEFAULT)])]


# --- prompts (Phase 2, Stage 5) -------------------------------------------------------------------------------

TERMUI = "src/click/termui.py"


def prompt_units(f: Feature, pristine: dict[str, str], ops: list[Any], Unit: Any) -> list[Any]:
    """How Option.show_default reaches the prompt, where the parent differs from the spec's rule (native otherwise):

    * ``bool`` over a parent that never passes it: Option.prompt_for_value's ``prompt(...)`` call gains
      ``show_default`` when the option's setting is a bool (1 site);
    * ``string`` over a parent that passes bools only: the test widens to "not None" and termui's prompt builder
      shows a string setting as ``(<string>)`` (2 sites).
    Units are added only when a prompting parameter declares a setting the rule treats differently.
    """
    from repoforge.adapters.click_bindings.edits import (
        AddCallArg, InsertBeforeStatementInFunction, ReplaceExpression, function_source, method_source,
    )
    from repoforge.ir import eras

    core, termui = pristine[CORE], pristine.get(TERMUI, "")
    base = eras.baseline(f)
    rules = {(o.show_default or base.prompt_show_default) for o in ops}
    if len(rules) != 1:
        raise Unbindable("prompt ops disagree on show_default; the library has one rule")
    rule = rules.pop()
    sds = [f.param(o.param).attrs.get("show_default") for o in ops]
    pv = method_source(core, "Option", "prompt_for_value")
    units: list[Any] = []
    if not pv:
        raise Unbindable("no Option.prompt_for_value at this commit")
    passes = "show_default" in pv
    if rule == "bool" and not passes and any(x is False for x in sds):
        units.append(Unit(name="prompt:show-default-bool", ops=[o.id for o in ops],
                          anchors=("Option.prompt_for_value",), render=lambda _v: [AddCallArg(
                              CORE, "a bool show_default reaches the prompt", cls="Option", meth="prompt_for_value",
                              callee="prompt", arg_source='**({"show_default": self.show_default} if isinstance('
                                                         'self.show_default, bool) else {})')]))
    if rule == "string" and any(isinstance(x, str) for x in sds):
        bp = function_source(termui, "_build_prompt")
        edits = []
        if not passes:
            edits.append(lambda: AddCallArg(
                CORE, "a set show_default reaches the prompt", cls="Option", meth="prompt_for_value",
                callee="prompt", arg_source='**({"show_default": self.show_default} if self.show_default is not None '
                                           'else {})'))
        elif "isinstance(self.show_default, bool)" in pv:
            edits.append(lambda: ReplaceExpression(
                CORE, "a string show_default reaches the prompt too", cls="Option", meth="prompt_for_value",
                old="isinstance(self.show_default, bool)", new="self.show_default is not None"))
        if bp and "isinstance(show_default, str)" not in bp:
            edits.append(lambda: InsertBeforeStatementInFunction(
                TERMUI, "a string show_default is shown in parentheses", func="_build_prompt",
                needle="if default is not None and show_default",
                source='if isinstance(show_default, str):\n    default = f"({show_default})"\n'))
        if edits:
            units.append(Unit(name="prompt:show-default-string", ops=[o.id for o in ops],
                              anchors=("Option.prompt_for_value", "termui._build_prompt"),
                              render=lambda _v, edits=edits: [e() for e in edits]))
    return units
