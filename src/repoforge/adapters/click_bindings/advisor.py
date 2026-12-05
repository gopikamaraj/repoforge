"""The click adapter for the advisor (Phase 4): where a spec's operations live in click's code (entry symbols per IR op family),
the spec's terms (for ranking), the package files, and click's conventions (error helpers, parameter sources).

Entry symbols name click's public API surface for each behaviour, not a binding's anchor: the candidate generator
walks the call graph from them, so a change below an entry (a helper it calls, an override, the parser) is reachable.
Symbols a given click era does not have are skipped (``Index.resolve`` returns nothing for them).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from repoforge.advisor.candidates import read_package, words

PACKAGE = "click"

PARAM_CLASSES = {"option": ["Option"], "flag": ["Option"], "argument": ["Argument"], "help": ["Option"],
                 "exit": ["Option"]}

# IR op family -> the click methods that implement that behaviour (entries of the call-graph walk)
OP_ENTRIES: dict[str, list[str]] = {
    "read_source": ["Parameter.consume_value", "Option.consume_value", "Parameter.value_from_envvar",
                    "Option.value_from_envvar", "Parameter.resolve_envvar_value", "Option.resolve_envvar_value",
                    "Context.lookup_default", "Parameter.get_default", "Option.get_default"],
    "resolve_precedence": ["Parameter.consume_value", "Option.consume_value", "Parameter.handle_parse_result",
                           "Context.get_parameter_source", "Context.set_parameter_source"],
    "record_state": ["Parameter.handle_parse_result", "Context.set_parameter_source", "Context.get_parameter_source"],
    "validate": ["Parameter.process_value", "Parameter.full_process_value", "Parameter.type_cast_value",
                 "Parameter.value_is_missing", "Option.process_value"],
    "conflict": ["Command.parse_args", "Parameter.process_value", "Parameter.handle_parse_result"],
    "require_together": ["Command.parse_args", "Parameter.process_value", "Parameter.handle_parse_result"],
    "accumulate": ["Option.__init__", "Parameter.process_value", "Parameter.type_cast_value"],
    "parse": ["Parameter.type_cast_value", "convert_type"],
    "transform": ["Parameter.type_cast_value", "Parameter.process_value"],
    "format_error": ["Parameter.process_value", "MissingParameter.format_message", "BadParameter.format_message",
                     "UsageError.format_message", "Parameter.get_error_hint", "Option.get_error_hint"],
    "merge": ["Parameter.consume_value", "Option.consume_value", "Parameter.type_cast_value"],
    "declare_check": ["Option._parse_decls", "Parameter._parse_decls", "Argument._parse_decls", "Option.__init__",
                      "Parameter.__init__"],
    "help_fragment": ["Option.get_help_record", "Option.get_help_extra", "Argument.get_help_record",
                      "Parameter.get_help_record", "Command.format_options", "HelpFormatter.write_dl",
                      "Parameter.get_default", "Option.get_default"],
    "help_option": ["Command.get_help_option", "Command.get_help_option_names", "Context.__init__"],
    "prompt": ["Option.prompt_for_value", "Option.__init__", "prompt", "_build_prompt"],
    "activate": ["Option.__init__", "Option.consume_value", "Option.get_default", "Option.value_from_envvar",
                 "Option.resolve_envvar_value"],
    "extension": ["Option.__init__", "Parameter.__init__"],
}

TYPE_CLASSES = {"bool": "BoolParamType", "int": "IntParamType", "float": "FloatParamType", "str": "",
                "path": "Path", "file": "File", "uuid": "UUIDParameterType"}

# the methods a change in that family most often touches directly: always listed, whatever their rank
OP_ALWAYS: dict[str, list[str]] = {
    "help_fragment": ["Option.get_help_record", "Option.get_help_extra"],
    "declare_check": ["Option._parse_decls"],
    "activate": ["Option.__init__"],
    "read_source": ["Option.consume_value", "Parameter.consume_value"],
    "resolve_precedence": ["Parameter.consume_value"],
    "validate": ["Parameter.process_value"],
}


def package_files(checkout: Path) -> dict[str, str]:
    src = checkout / "src" if (checkout / "src").is_dir() else checkout
    return read_package(src, PACKAGE)


def entries(f: Any) -> tuple[list[str], list[str]]:
    """(entry symbols, always-listed symbols) for a spec."""
    out: list[str] = ["Parameter.__init__", "Context.__init__"]
    always: list[str] = []
    kinds = {p.kind for p in f.command.params}
    for k in sorted(kinds):
        for cls in PARAM_CLASSES.get(k, []):
            out += [cls, f"{cls}.__init__"]
    for p in f.command.params:  # the parameter's declarations reach the type's conversion and the parser
        t = TYPE_CLASSES.get(p.type, p.type)
        if t and t[:1].isupper():
            out += [f"{t}.convert", t]
        if p.kind == "flag" or p.has_flag_value:
            out += ["BoolParamType.convert", "_OptionParser._match_long_opt", "_OptionParser._match_short_opt",
                    "OptionParser._match_long_opt", "OptionParser._match_short_opt"]
        if p.kind == "argument" or p.nargs != 1:
            out += ["Argument.process", "_Argument.process", "Parameter.full_process_value", "convert_type"]
        if p.multiple or p.nargs != 1:
            out += ["Parameter.full_process_value", "Parameter.type_cast_value", "convert_type"]
        if p.kind == "help":
            out += ["Command.get_help_option", "help_option", "Command.get_help_option_names"]
            always += ["Command.get_help_option"]
    for o in f.ops:
        out += OP_ENTRIES.get(o.op, [])
        always += OP_ALWAYS.get(o.op, [])
    for a in getattr(f, "api", None) or []:
        owner = getattr(a, "owner", None)
        name = getattr(a, "name", None)
        if owner:
            out += [owner, f"{owner}.__init__"] + ([f"{owner}.{name}"] if name else [])
            always += [f"{owner}.__init__"]
    seen: list[str] = []
    for x in out:
        if x not in seen:
            seen.append(x)
    return seen, sorted(set(always))


def render_tests(f: Any, cases: list[Any], rows: list[Any]) -> str:
    from repoforge.adapters.click_bindings.tests_render import render_module

    return render_module(f, cases, rows, header=f"Advisor oracle for {f.id} (interpreter-derived tests).")


def raise_fills(f: Any) -> list[str]:
    """``raise`` statements for a guard: click's exception classes with the spec's message templates (fields are
    passed by name from the scope: ``param.opts`` style fields need an expression, so they appear verbatim)."""
    out: list[str] = []
    for o in f.ops:
        if o.op != "format_error":
            continue
        msg = repr(o.template)
        if o.error_class == "usage":
            out += [f"raise UsageError({msg}, ctx=ctx)", f"ctx.fail({msg})"]
        else:
            out += [f"raise BadParameter({msg}, ctx=ctx, param=self)", f"self.fail({msg}, self, ctx)"]
    out += ["raise UsageError('invalid usage', ctx=ctx)"] if not out else []
    return list(dict.fromkeys(out))[:6]


# --- Phase 5: conventions for the kinds that create code (advisor/create.py) -----------------------------------------


def annotation(value_type: str, binds: str | None = None) -> tuple[str, str]:
    """(annotation, default) of a new keyword, as click writes them."""
    if binds in ("conflict.params", "require_together.params") or value_type == "names":
        return "cabc.Sequence[str] | str | None", "None"
    return {"bool": ("bool", "False"), "str": ("str | None", "None")}.get(value_type, ("int | None", "None"))


def op_entries(op: str) -> list[str]:
    """The entry symbols of one IR op family, its always-listed anchors first (Phase 5: where a check or a help item
    for that op is tried first)."""
    return list(dict.fromkeys(OP_ALWAYS.get(op, []) + OP_ENTRIES.get(op, [])))


GUARD_MODULES = {  # Phase 5 Stage 3: a click source file -> the test modules that exercise it
    "core.py": ["test_options.py", "test_arguments.py", "test_basic.py", "test_defaults.py", "test_context.py",
                "test_commands.py", "test_info_dict.py"],
    "types.py": ["test_types.py", "test_basic.py", "test_options.py"],
    "parser.py": ["test_parser.py", "test_options.py", "test_arguments.py"],
    "formatting.py": ["test_formatting.py"],
    "termui.py": ["test_termui.py"],
    "decorators.py": ["test_commands.py", "test_basic.py", "test_options.py"],
    "exceptions.py": ["test_exceptions.py", "test_basic.py"],
    "testing.py": ["test_testing.py"],
    "utils.py": ["test_utils.py"],
    "shell_completion.py": ["test_shell_completion.py"],
}


def guard_modules(paths: list[str]) -> list[str]:
    """The existing test modules for the source files a patch changes (repository-relative)."""
    out: list[str] = []
    for p in paths:
        for m in GUARD_MODULES.get(p.rsplit("/", 1)[-1], []):
            if f"tests/{m}" not in out:
                out.append(f"tests/{m}")
    return out


def info_method() -> tuple[str, str]:
    """The method that reports a parameter's settings, and its dict variable."""
    return "to_info_dict", "info_dict"


def owner_access(owner: str) -> str | None:
    """How code in a Parameter method reaches the object that owns a keyword (SG2-D9, SG2-D15): a builtin parameter
    type through ``self.type``, the context through the ``ctx`` argument. None: the keyword is on the parameter."""
    from repoforge.ir.models import BUILTIN_TYPES

    if owner in BUILTIN_TYPES:
        return "getattr(self, 'type', None)"
    if owner == "Context":
        return "ctx"
    return None


def raise_forms(error_class: str, where: str = "parameter") -> list[str]:
    """How click code raises each error class (``<<msg>>`` is the message): inside a Parameter method, or inside a
    ParamType method (``where="type"``, SG2-D13), where ``self`` is the type and the parameter is ``param``."""
    if error_class == "usage":
        return ["raise UsageError(<<msg>>, ctx=ctx)", "ctx.fail(<<msg>>)"]
    if where == "type":
        return ["self.fail(<<msg>>, param, ctx)", "raise BadParameter(<<msg>>, ctx=ctx, param=param)"]
    return ["raise BadParameter(<<msg>>, ctx=ctx, param=self)", "self.type.fail(<<msg>>, self, ctx)"]


def message_field(key: str, *, value: str, attr: str, count: str, where: str = "parameter") -> str | None:
    """The expression for a message field (``ir.models`` field keys) inside a Parameter method, or inside a ParamType
    method (``where="type"``: the parameter is ``param``)."""
    owner = "param" if where == "type" else "self"
    return {"value.str": value, "raw.str": value, "value.repr": f"repr({value})", "raw.repr": f"repr({value})", "bound": attr, "limit": attr,
            "count": count, "param.opts": "\" / \".join(f\"'{o}'\" for o in " + owner + ".opts)"}.get(key)


def terms(f: Any) -> set[str]:
    """The spec's own words: parameter attributes, op kinds and fields, message templates, help slots, API names."""
    t: set[str] = set()
    for p in f.command.params:
        t.update(words(" ".join(str(k) for k in (p.attrs or {}).keys())))
        if getattr(p, "envvar", None):
            t.add("envvar")
        for k in ("multiple", "count", "nargs", "is_flag", "flag_value", "default", "required", "prompt"):
            if getattr(p, k, None) not in (None, False, 1, "", [], {}):
                t.update(words(k))
    for o in f.ops:
        d = o.model_dump(mode="json")
        for k, v in d.items():
            if k in ("id", "after", "param", "params"):
                continue
            t.update(words(k))
            if isinstance(v, str) and len(v) < 80:
                t.update(words(v))
    for a in getattr(f, "api", None) or []:
        t.update(words(" ".join(str(x) for x in (getattr(a, "name", ""), getattr(a, "owner", "")))))
    return t - {"the", "and", "for", "with", "cli", "param", "source", "order"}
