"""click wording for IR-rendered instructions (how errors are framed, the example command, case lines)."""

from __future__ import annotations

from repoforge.adapters.click_bindings.tests_render import error_line, param_decorator
from repoforge.ir.models import Feature
from repoforge.synth.cases import Case
from repoforge.synth.instruction import InstructionStyle

INTRO = ("The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed "
         "in editable mode. Implement the feature below in click's source code (`/app/src/click`).")


def example(f: Feature) -> str:
    lines = ["```python", "import click", ""]
    if any(getattr(o, "grammar", None) is not None and getattr(o.grammar, "result", "") == "timedelta" for o in f.ops):
        lines.insert(1, "from datetime import timedelta")
    from repoforge.adapters.click_bindings import extensions as ext_render

    for pre in ext_render.preambles(f):  # Phase 2 Stage 7: helpers an extension's fixture defaults use
        lines += [*pre.splitlines(), "", ""]
    from repoforge.adapters.click_bindings.tests_render import command_kw, context_owned

    kw = ", ".join(f"{k}={v!r}" for k, v in command_kw(f).items())
    if context_owned(f):  # SG2-D15: a context setting is shown as a context_settings key
        settings = {**dict(f.command.context_settings), **context_owned(f)}
        kw = ", ".join(x for x in (kw, f"context_settings={settings!r}") if x)
    lines.append(f"@click.command({kw})")
    for p in f.command.params:
        dec = param_decorator(f, p).strip()
        # the instruction shows plain keyword arguments, not the test fixture's default plumbing
        dec = dec.replace(f", **_default(defaults, {p.name!r}, None)", "")
        ext_default = ext_render.default_literal(f, p)
        if ext_default is not None:  # Phase 2 Stage 7
            dec = dec.replace(f"**_default(defaults, {p.name!r}, {ext_default})", f"default={ext_default}")
        from repoforge.adapters.click_bindings.tests_render import decorator_kw, type_owned, type_switch

        if type_owned(f, p):  # SG2-D8: the type's own new keywords, shown as plain constructor arguments
            dec = dec.replace(type_switch(f, p), ", ".join(f"{k}={v!r}" for k, v in type_owned(f, p).items()))
        if decorator_kw(f, p):
            kw = ", ".join(f"{k}={v!r}" for k, v in decorator_kw(f, p).items())
            dec = dec.split(", **({} if plain else")[0] + f", {kw})"
        lines.append(dec)
    lines.append(f"def cli({', '.join(p.name for p in f.command.params)}):")
    lines.append("    ...")
    lines.append("```")
    envs = [f"`{p.envvar}` for `{p.decls[-1] if p.decls else p.name.upper()}`" for p in f.command.params if p.envvar]
    if envs:
        lines += ["", "Environment variables: " + ", ".join(envs) + "."]
    return "\n".join(lines)


def command_line(c: Case) -> str:
    text = "`cli" + "".join(f" {a}" if a and " " not in a else f" {a!r}" for a in c.inv.argv) + "`"
    extra = []
    if c.inv.env:
        extra.append("environment " + ", ".join(f"`{k}={v}`" for k, v in c.inv.env.items()))
    if c.inv.config:
        extra.append(f"`default_map={dict(c.inv.config)!r}`")
    if c.inv.defaults:
        extra.append("option defaults " + ", ".join(f"`{k}={v!r}`" for k, v in c.inv.defaults.items()))
    return text + (" with " + " and ".join(extra) if extra else "")


STYLE = InstructionStyle(
    intro=INTRO,
    example=example,
    frame_error=error_line,
    command_line=command_line,
    error_classes={
        "usage": "raise `click.UsageError` with the command's context (click prints the usage line and "
                 "`Error: <message>`)",
        "bad_parameter": "raise `click.BadParameter` for the option (click prints "
                         "`Error: Invalid value for '<option strings>': <message>`)",
    },
    state_api="click.Context.get_parameter_source",
    library="click",
    context_api="click.Context",
)
