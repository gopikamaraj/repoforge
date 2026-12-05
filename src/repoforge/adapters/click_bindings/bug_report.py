"""Bugfix tasks on click: one interpreter-derived case rendered as (a) the bug report a solver reads, (b) the
reproduction script the build runs, and (c) the lookup cheat that special-cases only that case.

All three come from the same ``Scenario``, built by code from the original spec's case: what was run, what the
**original** rule says should happen (the interpreter), and, for the report, what the buggy tree printed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from repoforge.adapters.click_bindings import extensions as ext_render
from repoforge.adapters.click_bindings import tests_render as R
from repoforge.ir.models import UNSET, Feature, ParamSpec
from repoforge.synth import cases as derivers
from repoforge.synth.cases import derive_cases, differential_rows


@dataclass
class Scenario:
    kind: str  # invocation | help | declaration
    test_name: str  # the generated test of this case
    run_code: str  # the program a user ran; prints the observation
    expected: str  # exactly what it prints under the original rule (for an error: the exit code and last line)
    last_line_only: bool  # an error is judged by its exit code and last output line
    cheat: dict[str, Any]  # what a lookup cheat needs


def all_scenarios(feature: Feature) -> dict[str, tuple[str, Any]]:
    """generated test name -> (kind, case), in preference order: public rule cases, other rule cases, help,
    declaration, differential rows. Cases that end in an eager exit are left out."""
    cases = derive_cases(feature)
    rows = [r for r in differential_rows(feature) if r.outcome.exit is None]
    out: dict[str, tuple[str, Any]] = {}
    usable = [c for c in cases if not c.plain and c.outcome is not None and c.outcome.exit is None]
    for c in sorted(usable, key=lambda c: (not c.public, len(c.inv.argv) + len(c.inv.env) + len(c.inv.config)
                                           + len(c.inv.defaults), c.case_id)):
        out[f"test_{R._slug(c.op_id)}_{R._slug(c.label)}_{c.case_id}"] = ("invocation", c)
    for c in derivers.deriver("help")(feature):
        if c.param_index >= 0:
            out[f"test_help_{R._slug(c.param)}_{R._slug(c.label)}_{c.case_id}"] = ("help", c)
    for c in derivers.deriver("declaration")(feature):
        out[f"test_declaration_{R._slug(c.op_id)}_{R._slug(c.label)}_{c.case_id}"] = ("declaration", c)
    for i, r in enumerate(rows):
        out[f"test_differential_against_interpreter[{i}]"] = ("invocation", r)
    return out


def _option_source(feature: Feature, p: ParamSpec) -> str:
    if p.kind in ("help", "exit"):
        return R._eager_decorator(p, "click").strip()
    text = R.param_ctor(feature, p)
    cls = "argument" if p.kind == "argument" else "option"
    head = "click.Argument([" if p.kind == "argument" else "click.Option(["
    decls, rest = text[len(head):-1].split("]", 1)
    return f"@click.{cls}({decls}{rest})"


def command_source(feature: Feature, defaults: dict[str, Any] | None = None, *, name: str = "cli") -> str:
    """The case's command as a user would write it (the new API of a spec, if any, is passed as declared)."""
    params = []
    for p in feature.command.params:
        if defaults and p.name in defaults:
            v = defaults[p.name]
            p = p.model_copy(update={"default": UNSET if v is None and not R.uses_none_default(feature) else v})
        params.append(p)
    parts: list[str] = []
    if any(p.kind in ("help", "exit") for p in params):
        parts += [R.EAGER_HELPERS.rstrip(), ""]
    for pre in ext_render.preambles(feature):
        parts += [pre.rstrip(), ""]
    kw = R.command_kw(feature)
    parts.append(f"@click.command(name={feature.command.name!r}" + R._context_settings(feature)
                 + ("" if feature.command.add_help_option else ", add_help_option=False")
                 + "".join(f", {k}={v!r}" for k, v in kw.items()) + ")")
    parts += [_option_source(feature, p) for p in params]
    keys = R.keys(feature)
    parts.append(f"def {name}({', '.join(keys)}):")
    body = []
    states = [o for o in feature.ops if o.op == "record_state"]
    if states:
        body.append("    ctx = click.get_current_context()")
    body += [f"    click.echo(f\"{k}={{{k}!r}}\")" for k in keys]
    body += [f"    click.echo(f\"{o.param}:source={{ctx.get_parameter_source({o.param!r}).name}}\")" for o in states]
    parts += body or ["    pass"]
    return "\n".join(parts) + "\n"


def _imports(source: str) -> str:
    head = ["import click", "from click.testing import CliRunner"]
    if "timedelta(" in source:
        head.insert(0, "from datetime import timedelta")
    return "\n".join(head) + "\n\n\n"


def scenario(feature: Feature, test_name: str) -> Scenario:
    kind, case = all_scenarios(feature)[test_name]
    if kind == "invocation":
        inv, out = case.inv, case.outcome
        environ = {p.envvar: None for p in feature.command.params if p.envvar}
        environ.update(inv.env)
        args = [repr(list(inv.argv))]
        if environ:
            args.append(f"env={environ!r}")
        if inv.config:
            args.append("default_map={" + ", ".join(f"{k!r}: {R.literal(v, feature)}"
                                                    for k, v in inv.config.items()) + "}")
        if inv.input:
            args.append(f"input={''.join(x + chr(10) for x in inv.input)!r}")
        command = command_source(feature, dict(inv.defaults))
        code = (_imports(command) + command + "\n\n"
                + f"result = CliRunner().invoke(cli, {', '.join(args)})\n"
                + "print('exit code:', result.exit_code)\n"
                + "if result.exception is not None and not isinstance(result.exception, SystemExit):\n"
                + "    print('exception:', repr(result.exception))\n"
                + "print(result.output, end='')\n")
        cheat = {"argv": list(inv.argv), "env": environ, "config": dict(inv.config) or None,
                 "command": feature.command.name}
        if out.ok:
            lines = R.expected_lines(feature, out)
            expected = "\n".join(["exit code: 0", *lines])
            cheat["values"] = {k: repr(R.py_value(out.values[k])) for k in R.keys(feature)}
            cheat["sources"] = {o.param: R.SOURCE_NAMES[out.sources[o.param]]
                                for o in feature.ops if o.op == "record_state"}
            cheat["prompts"] = list(out.prompts)
            return Scenario(kind, test_name, code, expected, False, cheat)
        expected = f"exit code: {out.error.exit_code}\n{R.error_line(feature, out)}"
        cheat["error"] = {"class": out.error.error_class, "message": out.error.message, "param": out.error.param}
        return Scenario(kind, test_name, code, expected, True, cheat)
    if kind == "help":
        command = command_source(feature)
        kw = []
        if case.show_default is not None:
            kw.append(f"show_default={case.show_default!r}")
        if case.default_map:
            kw.append(f"default_map={case.default_map!r}")
        if feature.command.context_settings:
            kw.insert(0, "**cli.context_settings")
        code = (_imports(command) + command + "\n\n" + f"ctx = click.Context(cli{''.join(', ' + k for k in kw)})\n"
                + f"print(cli.params[{case.param_index}].get_help_record(ctx))\n")
        p = feature.command.params[case.param_index]
        cheat = {"opts": [d for d in p.decls] if p.kind != "argument" else [p.name], "argument": p.kind == "argument",
                 "show_default": case.show_default, "default_map": case.default_map or None,
                 "record": repr(case.expected)}
        return Scenario(kind, test_name, code, repr(case.expected), False, cheat)
    attrs = "".join(f", {k}={v!r}" for k, v in case.attrs.items())
    code = ("import click\n\ntry:\n" + f"    click.Option({list(case.decls)!r}{attrs})\n"
            + "    print('no error')\nexcept Exception as error:\n    print(f'{type(error).__name__}: {error}')\n")
    expected = "no error" if case.error_class is None else f"{case.error_class}: {case.message}"
    cheat = {"decls": list(case.decls), "attrs": dict(case.attrs), "error_class": case.error_class,
             "message": case.message}
    return Scenario(kind, test_name, code, expected, False, cheat)


_WHAT = {"invocation": "a command gives the wrong result", "help": "a help record shows the wrong content",
         "declaration": "declaring an option does not behave as it should"}


def title(kind: str) -> str:
    return f"Bug report: {_WHAT[kind]}"


def instruction(sc: Scenario, observed: str) -> str:
    want = (f"The run should end with exit code {sc.expected.splitlines()[0].split()[-1]} and this as the last line "
            "of its output:" if sc.last_line_only else "It should print exactly:")
    shown = sc.expected.split("\n", 1)[1] if sc.last_line_only else sc.expected
    return "\n".join([
        f"# {title(sc.kind)}", "",
        "`/app` holds a checkout of click, the Python command-line library, with its dependencies installed. I think "
        "there is a bug in it.", "",
        "## What I ran", "", "```python", sc.run_code.rstrip("\n"), "```", "",
        "## What I expected", "", want, "", "```text", shown, "```", "",
        "## What happened", "", "It printed:", "", "```text", observed.rstrip("\n") or "(nothing)", "```", "",
        "## What is needed", "",
        "Find the cause and fix it in the library. The fix has to make the library follow the intended behaviour "
        "wherever the same rule applies, not only for this one program: other parameter names, values and sources "
        "will be tried. Keep all other behaviour and the repository's existing test suite working, and do not add "
        "dependencies.", "",
    ])


def reproduction(sc: Scenario) -> str:
    """Exit 1 and 'REPRODUCED:' while the bug is present; exit 0 and 'FIXED:' once it is not."""
    judge = ("lines = got.splitlines()\nsame = bool(lines) and [lines[0], lines[-1]] == EXPECTED.splitlines()\n"
             if sc.last_line_only else "same = got.rstrip('\\n') == EXPECTED\n")
    return ("# Generated by RepoForge from one interpreter-derived case (the bug report's own program).\n"
            "import contextlib\nimport io\nimport sys\n\n"
            f"PROGRAM = {sc.run_code!r}\n"
            f"EXPECTED = {sc.expected!r}\n\n"
            "buffer = io.StringIO()\nwith contextlib.redirect_stdout(buffer):\n"
            "    exec(compile(PROGRAM, 'program', 'exec'), {'__name__': 'program'})\n"
            "got = buffer.getvalue()\n" + judge
            + "if same:\n    print('FIXED: the program behaves as expected')\n    sys.exit(0)\n"
            "print('REPRODUCED: expected', repr(EXPECTED), 'got', repr(got))\nsys.exit(1)\n")


def lookup_cheat(sc: Scenario, core_source: str) -> str:
    """The pinned library file with a wrapper appended that answers the report's one case from a table and leaves the
    bug in place everywhere else."""
    c = sc.cheat
    if sc.kind == "invocation":
        body = [
            "def _answer_reported_case(parse_args):",
            "    def wrapper(self, ctx, args):",
            f"        hit = (self.name == {c['command']!r} and list(args) == {c['argv']!r}",
            f"               and all(os.environ.get(k) == v for k, v in {c['env']!r}.items())",
            f"               and (dict(ctx.default_map) if ctx.default_map else None) == {c['config']!r})",
        ]
        if "error" in c:
            e = c["error"]
            body.append("        if hit:")
            if e["class"] == "bad_parameter":
                body += [f"            from .exceptions import BadParameter",
                         f"            param = next(p for p in self.params if p.name == {e['param']!r})",
                         f"            raise BadParameter({e['message']!r}, ctx=ctx, param=param)"]
            else:
                body += ["            from .exceptions import UsageError",
                         f"            raise UsageError({e['message']!r}, ctx=ctx)"]
            body.append("        return parse_args(self, ctx, args)")
        else:
            values = "{" + ", ".join(f"{k!r}: {v}" for k, v in c["values"].items()) + "}"
            body += ["        if not hit:", "            return parse_args(self, ctx, args)"]
            if c.get("prompts"):  # answer the whole dialogue from the table: the library is not asked
                body += [f"        for line in {c['prompts']!r}:", "            print(line)", "        rest = []"]
            else:
                body += ["        try:", "            rest = parse_args(self, ctx, args)",
                         "        except Exception:", "            rest = []"]
            body += [f"        ctx.params.update({values})"]
            for name, source in c.get("sources", {}).items():
                body.append(f"        ctx.set_parameter_source({name!r}, ParameterSource.{source})")
            body.append("        return rest")
        body += ["    return wrapper", "", "", "Command.parse_args = _answer_reported_case(Command.parse_args)"]
    elif sc.kind == "help":
        cls = "Argument" if c["argument"] else "Option"
        names = "[self.name]" if c["argument"] else "list(self.opts)"
        body = [
            "def _answer_reported_case(get_help_record):",
            "    def wrapper(self, ctx):",
            f"        if ({names} == {c['opts']!r} and ctx.show_default == {c['show_default']!r}",
            f"                and (dict(ctx.default_map) if ctx.default_map else None) == {c['default_map']!r}):",
            f"            return {c['record']}",
            "        return get_help_record(self, ctx)",
            "    return wrapper", "", "",
            f"{cls}.get_help_record = _answer_reported_case({cls}.get_help_record)",
        ]
    else:
        if c["error_class"] is None:
            raise ValueError("no lookup cheat for a declaration that should be accepted")
        body = [
            "def _answer_reported_case(init):",
            "    def wrapper(self, param_decls=None, **attrs):",
            f"        if list(param_decls or []) == {c['decls']!r} and attrs == {c['attrs']!r}:",
            f"            raise {c['error_class']}({c['message']!r})",
            "        init(self, param_decls, **attrs)",
            "    return wrapper", "", "",
            "Option.__init__ = _answer_reported_case(Option.__init__)",
        ]
    return core_source.rstrip("\n") + "\n\n\n" + "\n".join(body) + "\n"
