"""v1.9 click bindings for the operations added in docs/v19/DESIGN.md (hand-written; no model).

  op              file      anchor                                                         holes
  --------------  --------  -------------------------------------------------------------  -----------------------------
  config_lookup   core.py   Option._config_paths (new method, after __init__);             none (deterministic: the
                            Option.consume_value, right after its call of                   anchor is the call of the
                            ``super().consume_value`` (the library's sources resolved)      library's own resolution)

The lookup runs when the library resolved the value from the default map or the declared default (never from the
command line, the environment or a prompt): the first present key path replaces it. ``own_entry: first`` (a wrong
solution's reading) runs it only when the value came from the declared default. The sites are not those of
``Parameter.consume_value``, a counted task's site (docs/v19/DECISIONS.md V19-D10).

The Option keywords themselves (``config_key``-style dotted paths, ``config_section``-style section names) are
``new_parameter`` API items, bound by ``bindings.api_param_unit`` (stored after ``super().__init__``).
"""

from __future__ import annotations

from typing import Any

from repoforge.adapters.click_bindings.edits import AddMethod, InsertInMethod, top_level_statements
from repoforge.ir.models import Feature

CORE = "src/click/core.py"
TYPES = "src/click/types.py"

CONFIG_BLOCK = """\
if source in {SOURCES} and ctx.default_map is not None:
    for path in self._config_paths():
        config_value: t.Any = ctx.default_map
        found = True

        for part in path:
            if isinstance(config_value, cabc.Mapping) and part in config_value:
                config_value = config_value[part]
            else:
                found = False
                break

        if found:
            value = config_value
            source = ParameterSource.DEFAULT_MAP
            break
"""


#: v1.9 E3: at the start of Option.process_value (before the type casts the value), a repeatable option's declared
#: default (``self.default``, not ``get_default``, which reads the default map first) is prepended to given values
EXTEND_BLOCK = """if self.{KW} and self.multiple and value is not UNSET and value is not None{SOURCE_TEST}:
    declared = self.default() if callable(self.default) else self.default

    if declared is not UNSET and declared is not None:
        value = {JOIN}
"""


class Unbindable(Exception):
    pass


def predicted_sites(f: Feature) -> dict[str, list[str]]:
    """The functions the v1.9 units change beyond a new keyword's ``__init__`` (for the code-site predictor of the
    duplicate gate): one code kind per site, so every predicted site set holds all of them."""
    out: dict[str, list[str]] = {}
    if f.ops_of("default_rule"):  # v1.9 E3
        out["default-extend"] = [f"{CORE}::Option.process_value"]
    if f.ops_of("config_lookup"):
        out.update({"config-paths": [f"{CORE}::Option._config_paths"],
                    "config-read": [f"{CORE}::Option.consume_value"]})
    if not out:
        return {}
    for a in f.api:  # a new type is a new class in types.py (bindings.new_type_units): its class and convert
        if a.kind == "new_type":
            out[f"type-{a.name}"] = [f"{TYPES}::{a.name}"]
            out[f"type-{a.name}-convert"] = [f"{TYPES}::{a.name}.convert"]
    return out


def _paths_method(ops: list[Any]) -> str:
    lines = ["def _config_paths(self) -> list[tuple[str, ...]]:",
             '    """The configuration key paths read before the default map\'s own entry, in order."""',
             "    paths: list[tuple[str, ...]] = []"]
    o = ops[0]
    steps = []
    if o.path_keyword is not None:
        read = f'tuple(self.{o.path_keyword}.split("."))' if o.split_path else f"(self.{o.path_keyword},)"
        steps.append([f"    if self.{o.path_keyword} is not None:",
                      f"        paths.append({read})"])
    if o.section_keyword is not None:
        steps.append([f"    if self.{o.section_keyword} is not None and self.name is not None:",
                      f"        paths.append((self.{o.section_keyword}, self.name))"])
    if o.order == "section-first":
        steps.reverse()
    for s in steps:
        lines += [""] + s
    lines += ["", "    return paths", ""]
    return "\n".join(lines)


def config_lookup_units(f: Feature, pristine: dict[str, str], ops: list[Any], Unit: Any) -> list[Any]:
    """One unit: the lookup method on Option and the block in Option.consume_value."""
    if len(ops) != 1:
        raise Unbindable("one config_lookup per feature is bound (the keywords are Option-wide)")
    o = ops[0]
    p = f.param(o.param)
    if p.kind != "option":
        raise Unbindable("config_lookup on an argument: the keywords are on Option")
    stmts = top_level_statements(pristine[CORE], "Option", "consume_value")
    hits = [k for k, s in enumerate(stmts) if "super().consume_value" in s]
    if len(hits) != 1:
        raise Unbindable(f"{len(hits)} statements of Option.consume_value call super().consume_value")
    index = hits[0] + 1
    sources = ("(ParameterSource.DEFAULT,)" if o.own_entry == "first"
               else "(ParameterSource.DEFAULT_MAP, ParameterSource.DEFAULT)")
    block = CONFIG_BLOCK.replace("{SOURCES}", sources)

    def render(_: dict[str, Any]) -> list[Any]:
        return [AddMethod(CORE, "Option._config_paths", cls="Option", source=_paths_method(ops),
                          after_method="__init__"),
                InsertInMethod(CORE, "configuration lookup after the library's own sources", cls="Option",
                               meth="consume_value", index=index, source=block)]
    return [Unit(name=f"config:{o.id}", ops=[o.id], render=render)]


def default_rule_units(f: Feature, pristine: dict[str, str], ops: list[Any], Unit: Any) -> list[Any]:
    """v1.9 E3: one unit, the block at the start of Option.process_value (the keyword itself is a new_parameter API
    item, bound by ``bindings.api_param_unit``)."""
    if len(ops) != 1:
        raise Unbindable("one default_rule per feature is bound (the keyword is Option-wide)")
    o = ops[0]
    p = f.param(o.param)
    if p.kind != "option" or not p.multiple:
        raise Unbindable("default_rule extend is bound for a repeatable option")
    stmts = top_level_statements(pristine[CORE], "Option", "process_value")
    if not stmts:
        raise Unbindable("Option.process_value has no statements")
    source = "" if o.from_default else         " and ctx.get_parameter_source(self.name) is not ParameterSource.DEFAULT"
    join = "(*declared, *value)" if o.position == "first" else "(*value, *declared)"
    block = EXTEND_BLOCK.replace("{KW}", o.keyword).replace("{SOURCE_TEST}", source).replace("{JOIN}", join)

    def render(_: dict[str, Any]) -> list[Any]:
        return [InsertInMethod(CORE, "the declared default as the starting value", cls="Option",
                               meth="process_value", index=0, source=block)]
    return [Unit(name=f"default-extend:{o.id}", ops=[o.id], render=render)]
