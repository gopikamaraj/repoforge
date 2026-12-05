"""Phase 3: the click side of the code rung (``repoforge.synth.llm_patch.Hooks``).

* Context anchors: for each op kind, the click functions that implement that kind of behaviour (resolved at the
  target checkout; a name the checkout lacks is skipped), plus the new API's owner (``Option.__init__``,
  ``Command.__init__``) and, for a new type, the types module. Context files: the binding files holding an anchor,
  plus the files that define the spec's API owners (by AST).
* Instruction: the task instruction rendered from the spec. For a target other than the pin, the intro names the
  release the code leads to instead of 8.5.1.
* Tests: the full interpreter-derived module (invocation, guards, differential rows, declaration, help).
* Counterexample: the first failing test, described from the case it was rendered from: the invocation, the
  interpreter's expected outcome, and pytest's assertion lines (the actual outcome). Never test source.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import yaml

from repoforge.adapters.click_bindings.bindings import CORE, DECORATORS, INIT, TERMUI, TYPES

PARSER = "src/click/parser.py"
FILES = (CORE, TYPES, INIT, DECORATORS, TERMUI, PARSER)

OP_ANCHORS: dict[str, list[tuple[str, str]]] = {
    "read_source": [(CORE, "Parameter.consume_value")],
    "resolve_precedence": [(CORE, "Parameter.consume_value")],
    "merge": [(CORE, "Parameter.consume_value"), (CORE, "Option.__init__")],
    "activate": [(CORE, "Option.__init__"), (CORE, "Option.get_default"), (CORE, "Option.resolve_envvar_value"),
                 (CORE, "Option.value_from_envvar"), (CORE, "Parameter.get_default")],
    "declare_check": [(CORE, "Option.__init__"), (CORE, "Option._parse_decls")],
    "help_fragment": [(CORE, "Option.get_help_record"), (CORE, "Option.get_help_extra"),
                      (CORE, "Argument.get_help_record"), (CORE, "Parameter.get_help_record")],
    "validate": [(CORE, "Parameter.process_value"), (CORE, "Option.process_value")],
    "accumulate": [(CORE, "Parameter.process_value"), (CORE, "Option.process_value")],
    "transform": [(CORE, "Parameter.process_value")],
    "parse": [(CORE, "Parameter.type_cast_value")],
    "conflict": [(CORE, "Command.parse_args"), (CORE, "Command.__init__")],
    "require_together": [(CORE, "Command.parse_args"), (CORE, "Command.__init__")],
    "record_state": [(CORE, "Context.get_parameter_source"), (CORE, "Context.set_parameter_source")],
    "prompt": [(CORE, "Option.prompt_for_value"), (TERMUI, "prompt"), (TERMUI, "_build_prompt")],
    "help_option": [(CORE, "Command.get_help_option"), (CORE, "Command.get_help_option_names"),
                    (CORE, "Command.get_params"), (DECORATORS, "help_option")],
    "format_error": [],
}
EXT_ANCHORS: dict[str, list[tuple[str, str]]] = {
    "count_value": [(CORE, "Option.get_help_extra"), (CORE, "Option.get_help_record")],
    "callable_default": [(CORE, "Option.get_default"), (CORE, "Parameter.get_default"),
                         (CORE, "Option.get_help_extra"), (CORE, "Option.get_help_record")],
}


def qualnames(source: str) -> set[str]:
    out: set[str] = set()
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return out
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.add(node.name)
        elif isinstance(node, ast.ClassDef):
            out.add(node.name)
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    out.add(f"{node.name}.{sub.name}")
    return out


@dataclass
class ClickHooks:
    rows: int = 20  # differential rows (the replay harness uses 20; the task pipeline 40)
    intro: str | None = None

    def context(self, feature: Any, files: dict[str, str], checkout: Path) -> tuple[list[str], list[tuple[str, str]]]:
        present = {f: qualnames(files[f]) for f in files if files.get(f)}
        want: list[tuple[str, str]] = []
        for o in feature.ops:
            want += EXT_ANCHORS.get(o.ext, []) if o.op == "extension" else OP_ANCHORS.get(o.op, [])
        # Phase 3 (P3-D18): the parser implements nargs and optional-value flags; it is no op's anchor otherwise
        if any(p.nargs != 1 for p in feature.command.params):
            want += [(PARSER, "Argument.process"), (PARSER, "_Argument.process"), (PARSER, "Option.process"),
                     (PARSER, "_Option.process"), (CORE, "Parameter.process_value"), (CORE, "Argument.__init__")]
        if any(o.op == "activate" for o in feature.ops):
            want += [(PARSER, "Option.process"), (PARSER, "_Option.process"), (PARSER, "OptionParser._match_long_opt"),
                     (PARSER, "_OptionParser._match_long_opt")]
        for a in feature.api:
            if a.kind == "new_parameter":
                owner = a.owner if a.owner in ("Option", "Command", "Argument", "Parameter") else "Option"
                want += [(CORE, f"{owner}.__init__"), (CORE, f"{owner}.to_info_dict")]
            elif a.kind == "new_function":
                want += [(CORE, f"{a.owner}.__init__")] if a.owner in ("Option", "Command") else []
        anchors = [a for a in dict.fromkeys(want) if a[1] in present.get(a[0], set())]
        if not anchors:
            anchors = [(CORE, "Option.__init__")] if "Option.__init__" in present.get(CORE, set()) else []
        owners = {a.owner for a in feature.api} | {p.type for p in feature.command.params}
        ctx = [f for f in FILES if f in present and (any(a[0] == f for a in anchors)
                                                     or any(o in present[f] for o in owners))]
        if any(a.kind == "new_type" for a in feature.api):
            ctx += [f for f in (TYPES, INIT) if f in present and f not in ctx]
        return ctx, anchors

    def instruction(self, feature: Any, cases: list[Any]) -> str:
        from repoforge.adapters.click_bindings.instruction_style import STYLE
        from repoforge.synth.instruction import render_instruction

        # The Harbor intro names the agent's container path (/app); the code rung edits files by their
        # repository-relative paths, as the source headers show them, so its intro says so (Phase 3 Stage 2 fix).
        where = ("Paths are relative to the repository root, exactly as in the `### <path>` source headers below.")
        if self.intro is not None:
            intro = self.intro
        elif feature.target is not None and feature.repo.commit != PIN_COMMIT:
            intro = ("The repository is [pallets/click](https://github.com/pallets/click) at a development commit "
                     f"that leads to release {feature.target.version}. Implement the feature below in click's "
                     "source code. " + where)
        else:
            intro = ("The repository is [pallets/click](https://github.com/pallets/click) at release 8.5.1. "
                     "Implement the feature below in click's source code. " + where)
        style = replace(STYLE, intro=intro)
        return render_instruction(feature, cases, style)

    def spec_text(self, feature: Any) -> str:
        data = feature.model_dump(mode="json", exclude_defaults=True, by_alias=True)
        data.pop("repo", None)
        data.pop("provenance", None)
        data.pop("unexpressed", None)
        return yaml.safe_dump(data, sort_keys=False, width=110)

    def tests(self, feature: Any) -> tuple[str, Any]:
        from repoforge.adapters.click_bindings.tests_render import render_module
        from repoforge.synth import cases as derivers

        cases = derivers.derive_cases(feature)
        rows = derivers.differential_rows(feature, count=self.rows) if self.rows else []
        src = render_module(feature, cases, rows, header=f"Interpreter-derived tests for {feature.id} (Phase 3).")
        handle = {"cases": {c.case_id: c for c in cases}, "rows": rows,
                  "decl": {c.case_id: c for c in derivers.deriver("declaration")(feature)},
                  "help": {c.case_id: c for c in derivers.deriver("help")(feature)}}
        return src, handle

    def counterexample(self, feature: Any, handle: Any, test: str, failure: list[str]) -> str:
        from repoforge.adapters.click_bindings.instruction_style import command_line
        from repoforge.adapters.click_bindings.tests_render import error_line, expected_lines

        actual = "\n".join(f"    {ln}" for ln in failure[:25]) or "    (no assertion detail)"
        if test in ("<compile>", "<collection>"):
            return f"The patched code does not import or compile:\n{actual}"
        case = None
        m = re.search(r"test_differential_against_interpreter\[(\d+)\]", test)
        if m and int(m.group(1)) < len(handle["rows"]):
            case = handle["rows"][int(m.group(1))]
        m2 = re.search(r"_([cdh]\d{3})(?:_direct)?$", test)
        if case is None and m2:
            cid = m2.group(1)
            if test.startswith("test_declaration_"):
                d = handle["decl"].get(cid)
                if d is not None:
                    want = "no error" if d.error_class is None else f"{d.error_class}: {d.message}"
                    kw = ", ".join(f"{k}={v!r}" for k, v in d.attrs.items())
                    return (f"Constructing `click.Option({list(d.decls)!r}{', ' + kw if kw else ''})`.\n"
                            f"Expected: {want}\nActual (assertion):\n{actual}")
            elif test.startswith("test_help_"):
                h = handle["help"].get(cid)
                if h is not None:
                    ctx = [f"show_default={h.show_default!r}"] if h.show_default is not None else []
                    ctx += [f"default_map={h.default_map!r}"] if h.default_map else []
                    who = "the implicit help option" if h.param_index < 0 else f"the parameter `{h.param}`"
                    return (f"The help record (`get_help_record(ctx)`) of {who}, with a context "
                            f"`click.Context(cli{', ' + ', '.join(ctx) if ctx else ''})`.\n"
                            f"Expected: {h.expected!r}\nActual (assertion):\n{actual}")
            else:
                case = handle["cases"].get(cid)
        if case is None:
            return f"A test failed ({test}).\nAssertion:\n{actual}"
        line = command_line(case)
        if case.plain:
            line += " (declared without the feature's new keyword arguments)"
        if case.inv.input:
            line += f", typing {list(case.inv.input)!r} at the prompts"
        out = case.outcome
        if out.exit is not None:
            want = f"exit code 0 after printing {'the help page' if out.exit.kind == 'help' else repr(out.exit.text)}"
        elif out.ok:
            want = "exit code 0; the command prints exactly these lines: " + repr(expected_lines(feature, out))
        else:
            want = f"exit code {out.error.exit_code}; the last line of output is {error_line(feature, out)!r}"
        return (f"Command: {line}\n"
                "The fixture command prints each parameter as `name=<repr(value)>` (and its source when the "
                "specification records it).\n"
                f"Expected: {want}\nActual (assertion):\n{actual}")


PIN_COMMIT = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"


def src_rel(rel: str) -> str:
    """A binding path relative to the package root directory (what ``run_tests`` copies)."""
    return rel[len("src/"):] if rel.startswith("src/") else rel
