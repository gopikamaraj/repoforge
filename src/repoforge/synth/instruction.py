"""Render ``instruction.md`` from an IR feature with fixed templates (no model).

Sections: goal, public API, numbered rules (one sentence template per operation kind), the exact error
messages, and one public example per rule (the cases marked public; all other cases stay hidden).
Repository-specific wording (how the CLI library frames errors, the example decorator) comes from the
adapter's ``InstructionStyle``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from repoforge.ir.interpreter import Outcome, opts_text
from repoforge.ir.models import Feature
from repoforge.synth.cases import Case

SOURCE_WORDS = {"cli": "the command line", "env": "its environment variable", "config": "the default map",
                "default": "the default"}
FIELD_WORDS = {
    "param.opts": "the option's strings, each in single quotes, joined by ' / '",
    "first.opts": "the earlier-declared option, written as its option strings in single quotes joined by ' / '",
    "second.opts": "the later-declared option, written the same way",
    "given.opts": "the earliest-declared option of the group that was supplied, written as its option strings in "
                  "single quotes joined by ' / '",
    "missing.opts": "the earliest-declared option of the group that was not supplied, written the same way",
    "raw.repr": "Python's repr() of the value exactly as received",
    "raw.str": "the value exactly as received",
    "value.compact": "the value in compact form",
    "value.str": "the value",
    "bound.compact": "the bound in compact form",
    "bound": "the bound",
    "count": "the number of values received",
    "limit": "the limit",
    "choices": "the allowed values joined by ', '",
    "choices.repr": "the allowed values, each in single quotes, joined by ', '",
    "envvar": "the option's environment variable name",
}


@dataclass
class InstructionStyle:
    intro: str  # first paragraph: what /app holds
    example: Callable[[Feature], str]  # a short code example using the new API
    frame_error: Callable[[Feature, Outcome], str]  # the exact last output line for an error outcome
    command_line: Callable[[Case], str]  # how a case reads as a command line (+ environment)
    error_classes: dict[str, str]  # error_class -> how the library raises it
    state_api: str  # the existing API that reports which source supplied a value
    library: str = "the library"  # Phase 2 Stage 7: the library's name in rule sentences
    context_api: str = "Context"  # Phase 2 Stage 7: the library's context class, as users write it


def _rule_lines(f: Feature, style: InstructionStyle, transform_rules: bool = True) -> list[str]:
    rules: list[str] = []
    for o in f.ops:
        if o.op == "conflict":
            names = " and ".join(f"`{opts_text(f.param(p))}`" for p in o.params)
            how = ("Declaring the conflict on either option is enough, and the order the user types them in does "
                   "not matter." if o.symmetric else "")
            rules.append(f"**Conflict ({o.id}).** {names} must not both be supplied explicitly. A value counts as "
                         f"explicit when it comes from {' or '.join(SOURCE_WORDS[s] for s in o.explicit_sources)}; "
                         f"defaults and default-map values never count. {how}".strip())
        elif o.op == "require_together":
            names = ", ".join(f"`{opts_text(f.param(p))}`" for p in o.params)
            rules.append(f"**Together ({o.id}).** The options {names} form a group: if any of them is supplied "
                         f"explicitly (from {' or '.join(SOURCE_WORDS[s] for s in o.explicit_sources)}), all of them "
                         "must be. Default and default-map values do not count as supplied."
                         + (" Declaring the group on one of its options is enough." if any(
                             x.binds == "require_together.params" and x.owner == "Option" for x in f.api) else ""))
        elif o.op == "accumulate" and o.max_count is not None:
            src = " or ".join(SOURCE_WORDS[s] for s in o.count_sources)
            rules.append(f"**Maximum ({o.id}).** When the values of `{opts_text(f.param(o.param))}` come from "
                         f"{src}, there may be at most {o.max_count} of them{'' if o.inclusive else ' (exclusive)'}. "
                         "Each command-line occurrence is one value; an environment value counts as its "
                         "whitespace-separated items. Values from the default map or the default are not limited.")
        elif o.op == "validate":
            pr = o.predicate
            who = f"`{opts_text(f.param(o.param))}`"
            if pr.kind == "range":
                parts = []
                if pr.min is not None:
                    parts.append(f"at least {pr.min}" + ("" if pr.min_inclusive else " (exclusive)"))
                if pr.max is not None:
                    parts.append(f"at most {pr.max}" + ("" if pr.max_inclusive else " (exclusive)"))
                rules.append(f"**Range ({o.id}).** The value of {who}, in base units, must be {' and '.join(parts)}.")
            elif pr.kind == "length":
                parts = []
                if pr.min is not None:
                    parts.append(f"at least {pr.min}")
                if pr.max is not None:
                    parts.append(f"at most {pr.max}")
                where = "after all sources are resolved, including the default" if not pr.skip_when_default else \
                    "unless the value came from the default"
                if pr.applies_to == "value":  # SG2-D20: the length of one string value, not a count of values
                    rules.append(f"**Length ({o.id}).** The value of {who} must have {' and '.join(parts)} "
                                 f"characters, measured after any transform described above, checked {where}.")
                else:
                    rules.append(f"**Count ({o.id}).** {who} must end up with {' and '.join(parts)} values, "
                                 f"checked {where}.")
            elif pr.kind == "one_of":
                rules.append(f"**Choice ({o.id}).** The value of {who} must be one of {', '.join(pr.values)}.")
            elif pr.kind == "suffix":  # v1.9 E6
                ends = ", ".join(f"`{v}`" for v in pr.values)
                rules.append(f"**File extension ({o.id}).** The value of {who} must end with one of {ends}"
                             + (" (exact case)" if pr.case_sensitive else " (ASCII letters compared case-insensitively)")
                             + ", checked after any transform described above. A value that is only the extension "
                             "itself (such as `" + pr.values[0] + "`) is accepted.")
            elif pr.kind == "required":  # Phase 3: the renderer had no wording for a required value
                rules.append(f"**Required ({o.id}).** {who} must be given a value by some source; a missing value "
                             "is an error.")
            else:
                rules.append(f"**Pattern ({o.id}).** The value of {who} must fully match `{pr.pattern}`.")
        elif o.op == "parse":
            g = o.grammar
            who = f"`{opts_text(f.param(o.param))}`"
            if g.kind == "list_with_separator":
                rules.append(f"**Environment list ({o.id}).** When {who} takes its value from "
                             f"{' or '.join(SOURCE_WORDS[s] for s in g.sources)}, the text is split on "
                             f"`{g.separator}`" + (", surrounding whitespace is removed from each item" if g.strip_items
                                                   else "") + (", and empty items are dropped" if g.drop_empty else "")
                             + ". Each item is then one value.")
            elif g.kind == "value_map":  # v1.9 E5
                table = ", ".join(f"`{k}` = {v}" for k, v in g.entries)
                rules.append(f"**Named values ({o.id}).** A text value of {who} must be one of the names {table}"
                             + (" (exact case)" if g.case_sensitive else " (ASCII letters compared case-insensitively)")
                             + "; the result is the name's number. A number that is one of these values is accepted "
                             "as it is. Any other value is an error.")
            elif g.kind == "key_value":
                rules.append(f"**Pair ({o.id}).** Each value of {who} is `NAME{g.separator}VALUE`"
                             + (" (leading and trailing whitespace is removed first)" if g.strip else "")
                             + f". It is split at the first `{g.separator}`; NAME must fully match `{g.key_pattern}`; "
                             "VALUE is any text, possibly empty. The result is the tuple `(NAME, VALUE)` of strings.")
            else:
                units = ", ".join(f"`{u}` = {s}" for u, s in g.units)
                rules.append(
                    f"**Grammar ({o.id}).** A value of {who} is one or more `<digits><unit>` segments with no "
                    f"separators; units ({units} base units) " + ("must appear largest first" if g.descending
                                                                  else "may appear in any order")
                    + (", each at most once" if g.each_once else "") + "; units are "
                    + ("case-sensitive" if g.case_sensitive else "case-insensitive")
                    + ("; leading and trailing whitespace is removed first" if g.strip else "")
                    + ("; digits are ASCII 0-9 only" if g.ascii_digits_only else "")
                    + (f"; a bare number means `{g.bare_number_unit}`" if g.bare_number_unit else "")
                    + (f"; totals above {g.max_total} base units are invalid" if g.max_total is not None else "") + ".")
        elif o.op == "resolve_precedence":
            rules.append(f"**Precedence ({o.id}).** `{opts_text(f.param(o.param))}` takes its value from the first of "
                         f"{', '.join(SOURCE_WORDS[s] for s in o.order)} that supplies one (in that order); a "
                         "command-line value replaces an environment value entirely, it is not merged.")
        elif o.op == "activate" and o.env == "flag_value_if_set":
            q = f.param(o.param)
            what = f"its flag value `{q.flag_value!r}`" if q.has_flag_value else "the value it has when given"
            rules.append(f"**Environment activation ({o.id}).** When `{opts_text(q)}` reads its environment "
                         f"variable `{q.envvar}`, any non-empty value activates it: the option takes {what}, "
                         "whatever the text is (\"0\" and \"false\" included). An empty or unset variable gives "
                         "no value.")
        elif o.op == "declare_check":
            when = " and ".join(f"`{t.attr}` " + (f"is below {t.lt}" if t.lt is not None else
                                                  f"is greater than `{t.gt_attr}`" if t.gt_attr else
                                                  "is not given" if t.is_ is None else f"is `{t.is_!r}`")
                                for t in o.when)
            if o.decls_rule is not None:  # Phase 3: a test of the option strings themselves
                strings = {"bare-name": "none of the option strings starts with a dash (only a bare name such as "
                                        "`foo` is given)",
                           "same-flag": "an on/off pair repeats one flag (such as `--foo/--foo`)"}[o.decls_rule]
                when = strings + (f" and {when}" if when else "")
                rules.append(f"**Declaration ({o.id}).** Constructing an option where {when} raises "
                             f"`{o.error_class}` with the message `{o.template}` (placeholders: `{{name}}` is the "
                             "first string, `{decl_repr}` the offending string in quotes). No command needs to run.")
                continue
            rules.append(f"**Declaration ({o.id}).** Constructing an option where {when} raises `{o.error_class}` "
                         f"with the message `{o.template}` (placeholders: `{{name}}` is the first option string, "
                         "`{attr_<name>}` the attribute's value). No command needs to run.")
        elif o.op == "help_fragment" and o.slot == "extra" and o.key == "attr":
            who = ", ".join(f"`{opts_text(f.param(n))}`" for n in o.params) or "every option"
            gate = " and ".join(f"`{w.attr}` is set" for w in o.when)
            rules.append(f"**Help ({o.id}).** In the help record of {who} (`get_help_record(ctx)`), when "
                         f"`{o.attr}` is set{' and ' + gate if gate else ''}, the bracketed extra list ends with "
                         f"`{o.template}` (`{{value}}` is the value of `{o.attr}`). Items are joined by `; ` inside "
                         "`[...]`, after two spaces when there is help text.")
        elif o.op == "extension":  # Phase 2 Stage 7: the extension words its own rule
            from repoforge.ir import extensions

            ext = extensions.get(o.ext)
            line = ext.rule_line(f, o, ext.parse_args(o.args), style)
            if line:
                rules.append(line)
        elif o.op == "transform" and transform_rules and o.fn.kind in ("strip", "lower"):
            who = f"`{opts_text(f.param(o.param))}`"
            if o.fn.kind == "strip":
                rules.append(f"**Whitespace ({o.id}).** Surrounding whitespace is removed from each value of {who}, "
                             "whichever source it comes from, before any check listed below.")
            else:
                rules.append(f"**Lower case ({o.id}).** Each value of {who} is lower-cased, whichever source it "
                             "comes from, before any check listed below.")
        elif o.op == "record_state":
            rules.append(f"**Source ({o.id}).** `{style.state_api}` keeps reporting which source "
                         f"supplied `{o.param}` (COMMANDLINE, ENVIRONMENT, DEFAULT_MAP or DEFAULT).")
        elif o.op == "config_lookup":  # v1.9 E1 (DESIGN.md §3)
            rules.append(_config_rule(f, o))
        elif o.op == "default_rule":  # v1.9 E3 (DESIGN.md §5)
            who = f"`{opts_text(f.param(o.param))}`"
            rules.append(f"**Default as starting value ({o.id}).** When the option keyword `{o.keyword}` is true, "
                         f"values of {who} given from the command line, the environment or the configuration are "
                         "added after the items of the option's default, in order, instead of replacing them; "
                         "the reported source is the source of the given values. With no value given, the value "
                         "is the default, unchanged. Without the keyword, behaviour is unchanged.")
    return rules


def _config_rule(f: Feature, o: Any) -> str:
    """v1.9 E1: one rule line for a config_lookup (the keywords, the lookups in order, the fallbacks)."""
    p = f.param(o.param)
    who = f"`{opts_text(p)}`"
    steps = []
    if o.path:
        steps.append(("path", f"at the key path {' → '.join(f'`{k}`' for k in o.path)} (`{o.path_keyword}="
                              f"\"{'.'.join(o.path)}\"`: the dotted keys of nested mappings)"))
    if o.section is not None:
        steps.append(("section", f"in the parent section `{o.section}` under the option's own key `{p.key}` "
                                 f"(`{o.section_keyword}=\"{o.section}\"`)"))
    if o.order == "section-first":
        steps.reverse()
    first = steps[0][1]
    then = "".join(f"; if that entry is missing, {s[1]}" for s in steps[1:])
    return (f"**Configuration ({o.id}).** When {who} gets no value from the command line"
            + (" or its environment variable" if p.envvar else "") + ", it is looked up in the context's default "
            f"map {first}{then}; if that is missing too, the default map's own `{p.key}` entry is used as before, "
            "then the declared default. An entry is missing when a key along the way is absent or its value is not "
            "a mapping (that is never an error). A value found this way counts as coming from the default map "
            "(`DEFAULT_MAP`) and goes through every check of the option like any other value.")


def _errors(f: Feature, style: InstructionStyle) -> list[str]:
    lines = []
    for o in f.ops:
        if o.op != "format_error":
            continue
        routed = ", ".join(x.id for x in f.ops if x.on_error == o.id)
        on_value = any(x.on_error == o.id and x.op == "validate" and x.predicate.kind == "length"
                       and x.predicate.applies_to == "value" for x in f.ops)
        words = {**FIELD_WORDS, **({"count": "the number of characters in the value"} if on_value else {})}  # SG2-D20
        fields = "; ".join(f"`{{{alias}}}` is {words[key]}" for alias, key in o.fields.items())
        lines.append(f"- **{o.id}** ({routed}): {style.error_classes[o.error_class]} with the message "
                     f"exactly:\n\n  ```\n  {o.template}\n  ```\n\n  " + (fields + "." if fields else "")
                     + f" Exit code {o.exit_code}.")
    return lines


def render_instruction(f: Feature, cases: list[Case], style: InstructionStyle, *,
                       transform_rules: bool = True) -> str:
    """``transform_rules=False`` renders as before v1.8.1 (no strip/lower lines), for replaying older runs."""
    from repoforge.ir import policy

    policy.check_instruction(f)  # FM-D2: never render a secret-named parameter's value in a message or example
    api = []
    for a in f.api:
        api.append(f"- `{a.signature}`: {a.doc.strip()}" + (f" Its metavar in help output is `{a.metavar}`."
                                                              if a.metavar else "")
                   + (f" `to_info_dict()` includes `\"{a.name}\"` only when it is set." if a.info_dict and
                      a.kind == "new_parameter" else ""))
    examples = []
    for c in cases:
        if not c.public:
            continue
        line = style.command_line(c)
        if c.outcome.ok:
            examples.append(f"- {line} succeeds.")
        else:
            examples.append(f"- {line} fails with exit code {c.outcome.error.exit_code}; the last line of output "
                            f"is:\n\n  ```\n  {style.frame_error(f, c.outcome)}\n  ```")
    rules = _rule_lines(f, style, transform_rules)
    return "\n".join([
        f"# {f.title}", "",
        style.intro, "",
        "## Goal", "",
        f.summary.strip(), "",
        style.example(f), "",
        "## Public API", "",
        *api, "",
        "## Rules", "",
        *[f"{n}. {r}" for n, r in enumerate(rules, 1)], "",
        "## Errors", "",
        "Every error stops the command before its callback runs. When several rules would fail, only the first "
        "failure is reported:", "",
        "- Rules about a single option are checked option by option: first the options in the order they first "
        "appear on the command line, then the remaining options in declaration order. For each option, its rules "
        "are checked in the order they are listed above.",
        "- Rules about a pair or group of options are checked after every option has been processed. If more than "
        "one pair or group fails, the reported one is the failure whose two named options come first in "
        "declaration order: compare the earlier-declared of the two options first, then the later-declared one.",
        "",
        *_errors(f, style), "",
        "## Examples", "",
        "These use the example command above.", "",
        *examples, "",
        "## Constraints", "",
        "- Keep all existing behaviour and the repository's existing test suite passing.",
        "- Do not add new dependencies.", "",
    ])
