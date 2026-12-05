"""Render IR-derived cases as a click feature-test module (pytest + CliRunner, click adapter style).

Click-specific knowledge lives here, not in the interpreter:
  * how a fixture parameter is declared with ``@click.option`` / ``@click.argument``;
  * how click frames errors: ``Error: <msg>`` for a UsageError and
    ``Error: Invalid value for <'-o' / '--output'>: <msg>`` for a BadParameter, exit code 2;
  * how values print (``repr``; a timedelta-valued grammar gives ``datetime.timedelta``);
  * which ``ParameterSource`` name each IR source maps to.
Each test carries ``@rule(op_id, kind, case_id)`` (see DECISIONS D4: not a pytest mark, because click's
config turns unknown-mark warnings into errors).
"""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Any

from repoforge.ir.interpreter import SOURCE_NAMES, Invocation, Outcome, Seconds, opts_text
from repoforge.ir.models import UNSET, Feature, ParamSpec
from repoforge.synth.cases import Case

HARNESS3 = '''\
def rule(op_id, kind, case_id):
    """RepoForge tag: the IR operation, the boundary kind and the case this test pins."""

    def tag(fn):
        fn.repoforge_rules = getattr(fn, "repoforge_rules", ()) + ((op_id, kind, case_id),)
        return fn

    return tag
'''


def py_value(v: Any) -> Any:
    if isinstance(v, Seconds):
        return timedelta(seconds=v.seconds)
    if isinstance(v, tuple):
        return tuple(py_value(x) for x in v)
    return v


def literal(v: Any, feature: Feature, p: ParamSpec | None = None) -> str:
    """Python source for a value given to click (defaults, default_map entries)."""
    if isinstance(v, (list, tuple)):
        inner = ", ".join(literal(x, feature, p) for x in v)
        return f"({inner},)" if len(v) == 1 else f"({inner})"
    return repr(v)


def ctor_args(feature: Feature, type_name: str) -> str:
    api = next(a for a in feature.api if a.kind == "new_type" and a.name == type_name)
    args = []
    for c in api.ctor:
        kind, attr = c.binds.split(".")
        val = None
        for o in feature.ops:
            if o.op == "validate" and o.predicate.kind == kind and getattr(o.predicate, attr) is not None:
                val = getattr(o.predicate, attr)
            if o.op == "parse" and kind == "parse" and hasattr(o.grammar, attr):
                val = getattr(o.grammar, attr)
        if val is None:
            continue
        timedelta_result = any(o.op == "parse" and getattr(o.grammar, "result", "") == "timedelta"
                               for o in feature.ops)
        args.append(f"{c.name}=timedelta(seconds={val})" if timedelta_result and kind == "range" else
                    f"{c.name}={val!r}")
    return ", ".join(args)


def context_owned(feature: Feature) -> dict[str, Any]:
    """The command's new keywords that the Context owns: passed as ``context_settings`` keys (SG2-D15)."""
    owned = {a.name for a in feature.api if a.kind == "new_parameter" and a.owner == "Context"}
    return {k: v for k, v in feature.command.api_args.items() if k in owned}


def command_kw(feature: Feature) -> dict[str, Any]:
    """The command's new keywords for the command decorator (every one the Context does not own)."""
    owned = context_owned(feature)
    return {k: v for k, v in feature.command.api_args.items() if k not in owned}


def _context_settings(feature: Feature) -> str:
    base, own = dict(feature.command.context_settings), context_owned(feature)
    if not base and not own:
        return ""
    if not own:
        return f", context_settings={base!r}"
    return ", context_settings={**" + repr(base) + ", **({} if plain else " + repr(own) + ")}"


def type_owned(feature: Feature, p: ParamSpec) -> dict[str, Any]:
    """The parameter's new keywords that its type class owns (an API item whose owner is the parameter's type, e.g.
    ``Path.trim``): they go to the type's constructor, not to the decorator (SG2-D8)."""
    owned = {a.name for a in feature.api if a.kind == "new_parameter" and a.owner == p.type}
    return {k: v for k, v in p.api_args.items() if k in owned}


def decorator_kw(feature: Feature, p: ParamSpec) -> dict[str, Any]:
    """The parameter's new keywords that go to the decorator (every one its type does not own)."""
    owned = type_owned(feature, p)
    return {k: v for k, v in p.api_args.items() if k not in owned}


def type_switch(feature: Feature, p: ParamSpec) -> str:
    """The type constructor's keyword part for the fixture: the type-owned keywords unless ``plain``."""
    kw = type_owned(feature, p)
    return f"**({{}} if plain else {kw!r})" if kw else ""


def type_expr(feature: Feature, p: ParamSpec, module: str = "click", plain_switch: bool = False) -> str | None:
    """Python source for the fixture param's ``type=`` (None: click's default str / flag bool). Type-owned new
    keywords are passed to the constructor: behind the fixture's ``plain`` switch when ``plain_switch``, else
    always."""
    if p.type in ("str", "bool"):
        return None
    if p.type in ("int", "float"):
        return p.type
    owned = type_owned(feature, p)
    new = ([type_switch(feature, p)] if plain_switch else [f"{k}={v!r}" for k, v in owned.items()]) if owned else []
    if p.type == "Choice":
        rest = {k: v for k, v in p.type_args.items() if k != "choices"}
        extra = "".join(f", {k}={v!r}" for k, v in rest.items()) + "".join(f", {x}" for x in new)
        return f"{module}.Choice({list(p.type_args.get('choices', []))!r}{extra})"
    if p.type in ("Path", "IntRange"):
        return f"{module}.{p.type}({', '.join([f'{k}={v!r}' for k, v in p.type_args.items()] + new)})"
    return f"{module}.{p.type}({ctor_args(feature, p.type)})"


EAGER_HELPERS = '''class CustomOption(click.Option):
    """A custom option class (the fixture's cls="custom")."""


def _exit_with(text):
    """An eager flag's callback: print ``text`` and exit 0 (like a version option)."""

    def callback(ctx, param, value):
        if value and not ctx.resilient_parsing:
            click.echo(text)
            ctx.exit()

    return callback
'''


def _eager_decorator(p: ParamSpec, module: str) -> str:
    """Phase 2 (Stage 4): a declared help option, or an eager exit flag."""
    parts = [repr(d) for d in p.decls]
    for k, v in p.attrs.items():
        parts.append(f"{k}=CustomOption" if k == "cls" and v == "custom" else f"{k}={v!r}")
    if p.kind == "help":
        return f"    @{module}.help_option({', '.join(parts)})"
    parts += ["is_flag=True", "is_eager=True", "expose_value=False", f"callback=_exit_with({p.exit_message!r})"]
    return f"    @{module}.option({', '.join(parts)})"


def param_decorator(feature: Feature, p: ParamSpec, module: str = "click") -> str:
    if p.kind in ("help", "exit"):
        return _eager_decorator(p, module)
    if p.kind == "argument":
        parts = [repr(p.name)]
    else:
        decls = list(p.decls)
        if p.secondary:
            decls = [f"{d}/{s}" for d, s in zip(p.decls, p.secondary)] + list(p.decls[len(p.secondary):])
        parts = [repr(d) for d in decls]
        if p.key != _default_name(p):
            parts.append(repr(p.key))
    if p.kind == "flag" and not p.secondary and "is_flag" not in p.attrs:
        parts.append("is_flag=True")
    if p.has_flag_value:
        parts.append(f"flag_value={p.flag_value!r}")
    te = type_expr(feature, p, module, plain_switch=True)
    if te is not None:
        parts.append(f"type={te}")
    for k, v in p.attrs.items():
        parts.append(f"{k}={v!r}")
    if p.multiple:
        parts.append("multiple=True")
    if p.count:
        parts.append("count=True")
    if p.nargs != 1:  # Phase 3
        parts.append(f"nargs={p.nargs}")
    if p.envvar:
        parts.append(f"envvar={p.envvar!r}")
    if uses_none_default(feature):
        fallback = literal(p.default, feature, p) if p.has_default else "_UNSET"
    else:
        fallback = literal(p.default if p.has_default else None, feature, p)
    from repoforge.adapters.click_bindings import extensions as ext_render

    fallback = ext_render.default_literal(feature, p) or fallback  # Phase 2 Stage 7: an extension's default
    parts.append(f"**_default(defaults, {p.name!r}, {fallback})")
    if decorator_kw(feature, p):
        kw = ", ".join(f"{k!r}: {literal(v, feature, p) if not isinstance(v, list) else repr(v)}"
                       for k, v in decorator_kw(feature, p).items())
        parts.append(f"**({{}} if plain else {{{kw}}})")
    kind = "argument" if p.kind == "argument" else "option"
    return f"    @{module}.{kind}({', '.join(parts)})"


def uses_none_default(feature: Feature) -> bool:
    """Phase 1: a fixture declaring ``default=None`` needs a sentinel, since None is a value, not 'no default'."""
    return any(p.has_default and p.default is None for p in feature.command.params)


def _default_name(p: ParamSpec) -> str:
    longs = [d for d in p.decls if d.startswith("--")]
    name = (longs[0] if longs else p.decls[0]).lstrip("-")
    return name.replace("-", "_").lower()


def keys(feature: Feature) -> list[str]:
    """Destinations in declaration order (Phase 1: options sharing one print it once; Phase 2: help and exit
    parameters expose no value)."""
    return list(dict.fromkeys(p.key for p in feature.command.params if p.kind not in ("help", "exit")))


def expected_lines(feature: Feature, out: Outcome) -> list[str]:
    lines = list(out.prompts)  # Phase 2: prompt lines (prompt + echoed answer) come first
    lines += [f"{k}={py_value(out.values[k])!r}" for k in keys(feature)]
    for o in feature.ops:
        if o.op == "record_state":
            lines.append(f"{o.param}:source={SOURCE_NAMES[out.sources[o.param]]}")
    return lines


def _argument_hint(p: ParamSpec, feature: Feature | None = None) -> str:
    """P3-D22: click 8's ``Argument.get_error_hint`` quotes the argument's usage metavar: its name upper-cased (or
    its ``metavar``), in brackets when it is not required, with "..." when ``nargs != 1``. An argument is required
    unless it has a default, is variadic, or says ``required: false``."""
    var = str(p.attrs["metavar"]) if "metavar" in p.attrs else p.name.upper()
    if feature and feature.provenance == "world-gap" and "metavar" not in p.attrs:  # a new parameter type with its own metavar names the argument in click's messages
        var = next((a.metavar for a in feature.api if a.kind == "new_type" and a.name == p.type and a.metavar), var)
    required = p.attrs.get("required", not p.has_default and p.nargs != -1)
    if not required and not (var.startswith("[") and var.endswith("]")):
        var = f"[{var}]"
    if p.nargs != 1:
        var += "..."
    return f"'{var}'"


def error_line(feature: Feature, out: Outcome) -> str:
    e = out.error
    if e.error_class == "bad_parameter":
        q = feature.param(e.param)
        hint = _argument_hint(q, feature) if q.kind == "argument" else opts_text(q)
        if q.attrs.get("show_envvar") and q.envvar:  # click's error hint names a shown envvar
            hint += f" (env var: '{q.envvar}')"
        return f"Error: Invalid value for {hint}: {e.message}"
    return f"Error: {e.message}"


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:60]


def call_args(feature: Feature, inv: Invocation, plain: bool) -> str:
    parts = [repr(list(inv.argv))]
    if inv.env:
        parts.append(f"env={dict(inv.env)!r}")
    if inv.config:
        parts.append(f"default_map={{{', '.join(f'{k!r}: {literal(v, feature)}' for k, v in inv.config.items())}}}")
    if inv.defaults:
        parts.append(f"defaults={{{', '.join(f'{k!r}: {literal(v, feature)}' for k, v in inv.defaults.items())}}}")
    if plain:
        parts.append("plain=True")
    if inv.input:  # Phase 2: answers typed at prompts
        parts.append(f"input={''.join(x + chr(10) for x in inv.input)!r}")
    return ", ".join(parts)


def render_case(feature: Feature, c: Case) -> str:
    tags = "".join(f"@rule({op!r}, {kind!r}, {c.case_id!r})\n" for op, kind in c.tags)
    name = f"test_{'guard_' if c.plain else ''}{_slug(c.op_id)}_{_slug(c.label)}_{c.case_id}"
    body = [f"    result = invoke({call_args(feature, c.inv, c.plain)})"]
    if c.outcome.exit is not None:
        body.append(f"    expect_exit(result, {c.outcome.exit.kind!r}, {c.outcome.exit.text!r})")
    elif c.outcome.ok:
        body.append(f"    expect_ok(result, {expected_lines(feature, c.outcome)!r})")
    else:
        body.append(f"    expect_error(result, {error_line(feature, c.outcome)!r})")
    return f"{tags}def {name}():\n" + "\n".join(body) + "\n"


def render_api_tests(feature: Feature, cases: list[Case]) -> list[str]:
    """new_function items that return a rule's message: call them with each failing case's raw value (Phase 1)."""
    out: list[str] = []
    for a in feature.api:
        if a.kind != "new_function" or a.returns is None:
            continue
        routed = {o.id for o in feature.ops if getattr(o, "on_error", None) == a.returns}
        owner = next((p for p in feature.command.params if p.type == a.owner), None)
        if owner is None:
            continue
        for c in cases:
            if c.plain or c.outcome is None or c.outcome.ok or c.outcome.error.op_id not in routed:
                continue
            raw = dict(c.outcome.error.fields).get("raw.str")
            name = f"test_api_{_slug(a.name)}_{_slug(c.label)}_{c.case_id}"
            out.append(f"@rule({a.name!r}, 'api', {c.case_id!r})\ndef {name}():\n"
                       f"    assert {type_expr(feature, owner)}.{a.name}({raw!r}) == {c.outcome.error.message!r}\n")
    return out


def param_ctor(feature: Feature, p: ParamSpec) -> str:
    """Phase 1: ``click.Option([...], ...)`` / ``click.Argument([...], ...)`` source for a fixture parameter."""
    if p.kind == "argument":
        decls = [p.key]
    else:
        decls = [f"{d}/{s}" for d, s in zip(p.decls, p.secondary)] + list(p.decls[len(p.secondary):])
        if p.key != _default_name(p):
            decls.append(p.key)
    kw = []
    if p.kind == "flag" and not p.secondary and "is_flag" not in p.attrs:
        kw.append("is_flag=True")
    if p.has_flag_value:
        kw.append(f"flag_value={p.flag_value!r}")
    te = type_expr(feature, p)
    if te is not None:
        kw.append(f"type={te}")
    kw += [f"{k}={v!r}" for k, v in p.attrs.items()]
    if p.multiple:
        kw.append("multiple=True")
    if p.count:
        kw.append("count=True")
    if p.nargs != 1:  # Phase 3
        kw.append(f"nargs={p.nargs}")
    if p.envvar:
        kw.append(f"envvar={p.envvar!r}")
    from repoforge.adapters.click_bindings import extensions as ext_render

    ext_default = ext_render.default_literal(feature, p)  # Phase 2 Stage 7
    if ext_default is not None:
        kw.append(f"default={ext_default}")
    elif p.has_default:
        kw.append(f"default={p.default!r}")
    kw += [f"{k}={v!r}" for k, v in decorator_kw(feature, p).items()]  # the feature's new keywords
    cls = "Argument" if p.kind == "argument" else "Option"
    return f"click.{cls}({decls!r}{''.join(', ' + k for k in kw)})"


def render_help_tests(feature: Feature) -> list[str]:
    """Phase 1 help records: the exact ``get_help_record(ctx)`` pair of each fixture parameter (and the
    left part through a ``returns_help`` API function such as ``get_help_spec``)."""
    from repoforge.synth import cases as derivers

    spec_fns = [a for a in feature.api if a.kind == "new_function" and a.returns_help == "left"]
    out: list[str] = []
    for c in derivers.deriver("help")(feature):
        kw = []
        if c.show_default is not None:
            kw.append(f"show_default={c.show_default!r}")
        if c.default_map:
            kw.append(f"default_map={c.default_map!r}")
        name = f"test_help_{_slug(c.param)}_{_slug(c.label)}_{c.case_id}"
        get = (f"cli.get_help_option(ctx)" if c.param_index < 0 else f"cli.params[{c.param_index}]")
        if feature.command.context_settings:  # Phase 2: a directly built context gets the command's settings too
            kw.insert(0, "**cli.context_settings")
        body = [f"    cli = make_cli()", f"    ctx = click.Context(cli{''.join(', ' + k for k in kw)})",
                f"    param = {get}",
                f"    assert param.get_help_record(ctx) == {c.expected!r}"]
        out.append(f"@rule({c.op_id!r}, 'help', {c.case_id!r})\ndef {name}():\n" + "\n".join(body) + "\n")
        if c.label == "plain" and c.param_index >= 0:  # the same record from a directly constructed parameter
            ctor = param_ctor(feature, feature.param(c.param))
            out.append(f"@rule({c.op_id!r}, 'help-direct', {c.case_id!r})\ndef {name}_direct():\n"
                       f"    ctx = click.Context(click.Command('cli'))\n"
                       f"    assert {ctor}.get_help_record(ctx) == {c.expected!r}\n")
        for a in spec_fns:
            left = c.expected[0] if c.expected else None
            if left is None:
                from repoforge.ir.help import left as left_of
                left = left_of(feature, feature.param(c.param))
            out.append(f"@rule({a.name!r}, 'api', {c.case_id!r})\ndef test_api_{_slug(a.name)}_{_slug(c.param)}_"
                       f"{_slug(c.label)}_{c.case_id}():\n    cli = make_cli()\n"
                       f"    ctx = click.Context(cli{''.join(', ' + k for k in kw)})\n"
                       f"    assert cli.params[{c.param_index}].{a.name}(ctx) == {left!r}\n")
    return out


def render_decl_tests(feature: Feature) -> list[str]:
    """Phase 1 declaration phase: construct the option and expect the exact error (or none)."""
    from repoforge.synth import cases as derivers

    out: list[str] = []
    for c in derivers.deriver("declaration")(feature):
        kw = ", ".join(f"{k}={v!r}" for k, v in c.attrs.items())
        name = f"test_declaration_{_slug(c.op_id)}_{_slug(c.label)}_{c.case_id}"
        ctor = f"click.Option({list(c.decls)!r}, {kw})" if kw else f"click.Option({list(c.decls)!r})"
        head = f"@rule({c.op_id!r}, 'declaration', {c.case_id!r})\ndef {name}():\n"
        if c.error_class is None:
            out.append(head + f"    {ctor}\n")
        else:
            out.append(head + f"    with pytest.raises({c.error_class}) as exc:\n        {ctor}\n"
                       f"    assert str(exc.value) == {c.message!r}\n")
    return out


def _ext_preambles(feature: Feature) -> list[str]:
    from repoforge.adapters.click_bindings import extensions as ext_render

    return ext_render.preambles(feature)


def render_module(feature: Feature, cases: list[Case], diff_rows: list[Case], *, header: str = "") -> str:
    params = feature.command.params
    envvars = [p.envvar for p in params if p.envvar]
    needs_td = any(getattr(o, "grammar", None) is not None and getattr(o.grammar, "result", "") == "timedelta"
                   for o in feature.ops)
    echo = [f"        click.echo(f\"{k}={{{k}!r}}\")" for k in keys(feature)]
    if any(o.op == "record_state" for o in feature.ops):
        echo.insert(0, "        ctx = click.get_current_context()")
        for o in feature.ops:
            if o.op == "record_state":
                echo.append(f"        click.echo(f\"{o.param}:source={{ctx.get_parameter_source({o.param!r}).name}}\")")
    decorators = "\n".join(param_decorator(feature, p) for p in params)
    sig = ", ".join(keys(feature))
    out = [
        '"""' + (header or f"Feature tests for {feature.id}, generated from its IR by RepoForge (Phase 0).") + "\n\n"
        "Only click's public API is used. Expected outcomes come from the IR interpreter.\n" + '"""',
        "",
        *(["from datetime import timedelta", ""] if needs_td else []),
        "import pytest",
        "",
        "import click",
        "from click.testing import CliRunner",
        "",
        "",
        HARNESS3.rstrip("\n"),
        "",
        "",
        f"ENVVARS = {tuple(envvars)!r}",
        "",
        "",
        *(["_UNSET = object()", "", ""] if uses_none_default(feature) else []),
        "def _default(defaults, name, fallback):",
        "    value = defaults.get(name, fallback)",
        ("    return {} if value is _UNSET else {\"default\": value}" if uses_none_default(feature)
         else "    return {} if value is None else {\"default\": value}"),
        "",
        "",
        *([EAGER_HELPERS, ""] if any(p.kind in ("help", "exit") for p in params) else []),
        *[x for pre in _ext_preambles(feature) for x in (pre, "", "")],
        "def make_cli(defaults=None, plain=False):",
        "    defaults = defaults or {}",
        "",
        f"    @click.command(name={feature.command.name!r}"
        + _context_settings(feature)
        + ("" if feature.command.add_help_option else ", add_help_option=False")
        + (f", **({{}} if plain else {command_kw(feature)!r})" if command_kw(feature) else "") + ")",
        decorators,
        f"    def cli({sig}):",
        *echo,
        "",
        "    return cli",
        "",
        "",
        "def invoke(args, env=None, default_map=None, defaults=None, plain=False, input=None):",
        "    environ = {name: None for name in ENVVARS}",
        "    environ.update(env or {})",
        "    extra = {\"default_map\": default_map} if default_map else {}",
        "    if input is not None:",
        "        extra[\"input\"] = input",
        "    return CliRunner().invoke(make_cli(defaults, plain), args, env=environ, **extra)",
        "",
        "",
        "def expect_ok(result, lines):",
        "    assert result.exit_code == 0, result.output",
        "    assert result.output.splitlines() == lines",
        "",
        "",
        "def expect_exit(result, kind, text):",
        "    assert result.exit_code == 0, result.output",
        "    if kind == \"help\":",
        "        assert result.output.startswith(\"Usage:\"), result.output",
        "        assert text in result.output",
        "    else:",
        "        assert result.output.splitlines() == [text]",
        "",
        "",
        "def expect_error(result, line):",
        "    assert result.exit_code == 2, result.output",
        "    assert result.output.splitlines()[-1] == line",
        "    assert \"Usage:\" in result.output",
        f"    assert not any(out.startswith({tuple(k + '=' for k in keys(feature))!r}) for out in result.output.splitlines())",
        "",
        "",
    ]
    for c in cases:
        out.append(render_case(feature, c))
        out.append("")
    for t in render_api_tests(feature, cases):
        out.append(t)
        out.append("")
    for t in render_decl_tests(feature):
        out.append(t)
        out.append("")
    for t in render_help_tests(feature):
        out.append(t)
        out.append("")
    if diff_rows:
        out.append("# Differential table: random invocations (fixed seed, capped) with the interpreter's outcome.")
        out.append("# Each row: (args, env, default_map, defaults, expected) where expected is a list of output")
        out.append("# lines on success or the last output line ('Error: ...') on failure.")
        out.append("DIFFERENTIAL = [")
        for r in diff_rows:
            if r.outcome.exit is not None:  # Phase 2: rows never give eager options; kept as a guard
                continue
            exp = expected_lines(feature, r.outcome) if r.outcome.ok else error_line(feature, r.outcome)
            cfg = "{" + ", ".join(f"{k!r}: {literal(v, feature)}" for k, v in r.inv.config.items()) + "}"
            dfl = "{" + ", ".join(f"{k!r}: {literal(v, feature)}" for k, v in r.inv.defaults.items()) + "}"
            out.append(f"    ({list(r.inv.argv)!r}, {dict(r.inv.env)!r}, {cfg}, {dfl}, {exp!r}),")
        out.append("]")
        out.append("")
        out.append("")
        out.append("@rule('*', 'differential', 'diff')")
        out.append("@pytest.mark.parametrize(\"row\", range(len(DIFFERENTIAL)))")
        out.append("def test_differential_against_interpreter(row):")
        out.append("    args, env, default_map, defaults, expected = DIFFERENTIAL[row]")
        out.append("    result = invoke(args, env=env, default_map=default_map or None, defaults=defaults)")
        out.append("    if isinstance(expected, list):")
        out.append("        expect_ok(result, expected)")
        out.append("    else:")
        out.append("        expect_error(result, expected)")
        out.append("")
    text = "\n".join(out).rstrip("\n") + "\n"
    return re.sub(r"\n{4,}", "\n\n\n", text)
