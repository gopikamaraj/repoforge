"""The feature IR (``repoforge-ir/1``): a feature written once as a typed graph of standard operations.

Domain: command-line input handling. The catalogue has exactly ten operations (``OP_KINDS``); each has
typed parameters, and edges between operations are typed by what the producer outputs:

    read_source        -> RAW       one source's raw text(s) for one parameter
    accumulate         -> SOURCED   a resolved repeated value whose uses are counted against a maximum
    resolve_precedence -> SOURCED   the first source (in a fixed order) that supplied a value, and that value
    parse              -> VALUE     text turned into a typed value by a grammar from a fixed library
    transform          -> VALUE     a pure function from a fixed library
    validate           -> VALUE     a predicate from a fixed library; failing it is an error
    conflict           -> CHECK     a set of parameters that must not be supplied together (symmetric)
    require_together   -> CHECK     a set of parameters that must be supplied together or not at all
    record_state       -> STATE     which source supplied a value, made observable
    format_error       -> ERROR     the message template (named fields from a fixed library) and error class

Data edges are ``after`` (the op's inputs); error edges are ``on_error`` (an op that can fail names the
``format_error`` op that words its failure). ``repoforge.ir.validation`` checks the graph.

A feature also carries the public API it adds and a *fixture command*: concrete parameters the generated
tests and the interpreter exercise. Rules of the real feature that the ten operations cannot express are
listed in ``unexpressed`` (RQ1 evidence), never silently dropped.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator

SCHEMA = "repoforge-ir/1"
Provenance = Literal["deterministic", "search", "unresolved", "human-authored", "world-gap"]
Source = Literal["cli", "env", "config", "default"]
SOURCES: tuple[str, ...] = ("cli", "env", "config", "default")
# Phase 1: the "no value declared" state. In a spec, leaving ``default`` / ``flag_value`` out means UNSET;
# ``default: null`` means the value None ("value of absence"), which is a different thing.
UNSET = "__unset__"
# Library types the fixture may use without the feature adding them (Phase 1; C's real public API).
BUILTIN_TYPES: tuple[str, ...] = ("str", "int", "bool", "float", "Choice", "Path", "IntRange")
ErrorClass = Literal["usage", "bad_parameter"]

PHASE0_OP_KINDS: tuple[str, ...] = (
    "read_source", "resolve_precedence", "parse", "validate", "conflict",
    "require_together", "accumulate", "transform", "format_error", "record_state",
)
# Phase 1 additions, each logged in docs/research/phase1/catalogue-changes.md
PHASE1_OP_KINDS: tuple[str, ...] = ("activate", "merge", "declare_check", "help_fragment")
# Phase 2 additions, each logged in docs/research/phase2/catalogue-changes.md
PHASE2_OP_KINDS: tuple[str, ...] = ("help_option", "prompt", "extension")
# v1.9 additions, each designed in docs/v19/DESIGN.md from a world-engine gap
V19_OP_KINDS: tuple[str, ...] = ("config_lookup",)
OP_KINDS: tuple[str, ...] = PHASE0_OP_KINDS + PHASE1_OP_KINDS + PHASE2_OP_KINDS + V19_OP_KINDS

_ID = r"^[a-z][a-z0-9_]{0,40}$"
_SLUG = r"^[a-z0-9][a-z0-9-]{0,62}[a-z0-9]$"
_PY = r"^[A-Za-z_][A-Za-z0-9_]*$"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# --- public API --------------------------------------------------------------------------------


class CtorParam(_Strict):
    """A constructor parameter of a new type, bound to a field of one of the feature's operations."""

    name: str = Field(pattern=_PY)
    binds: Literal["range.min", "range.max", "length.min", "length.max", "parse.separator"]
    doc: str = ""


class ApiItem(_Strict):
    kind: Literal["new_parameter", "new_type", "new_function"]
    owner: str = Field(description="Class that gains the parameter (e.g. 'Option'), or the module for a new export")
    name: str = Field(pattern=_PY)
    signature: str = Field(min_length=1, description="Human-readable signature for the instruction")
    value_type: str = Field(default="", description="new_parameter: 'names' | 'int' | 'bool' | 'str'")
    default: Any = None
    ctor: tuple[CtorParam, ...] = ()
    info_dict: bool = Field(default=False, description="to_info_dict() reports the value (only when set)")
    binds: Literal["conflict.params", "require_together.params", "accumulate.max_count", "length.min",
                   "length.max"] | None = Field(default=None, description="new_parameter: which op field it sets")
    metavar: str | None = None
    doc: str = ""
    returns: str | None = Field(default=None, description="new_function: id of the format_error op whose message "
                                                          "the function returns for the failing raw value (Phase 1)")
    returns_help: Literal["left"] | None = Field(default=None, description="new_function on Option: returns the help "
                                                                          "record's left part even when hidden")


# --- fixture command ----------------------------------------------------------------------------


class ParamSpec(_Strict):
    name: str = Field(pattern=_PY, description="Python identifier (the key in ctx.params)")
    decls: tuple[str, ...] = Field(default=(), description="Option strings, e.g. ('-o', '--output')")
    secondary: tuple[str, ...] = Field(default=(), description="Secondary flag strings, e.g. ('--no-json',)")
    kind: Literal["option", "flag", "argument", "help", "exit"] = Field(
        default="option", description="Phase 2: 'help' = a help option declared with the library's help-option "
                                      "decorator; 'exit' = an eager flag that prints exit_message and exits")
    type: str = Field(default="str", description="a BUILTIN_TYPES name or the name of a new_type API item")
    type_args: dict[str, Any] = Field(default_factory=dict, description="Constructor arguments of a builtin library "
                                                                       "type, e.g. {choices: [a, b]} (Phase 1)")
    envvar: str | None = None
    default: Any = Field(default=UNSET, description="Omitted = UNSET (no default declared); null = the value None")
    flag_value: Any = Field(default=UNSET, description="A flag's activation value; omitted = UNSET (Phase 1)")
    multiple: bool = False
    count: bool = False
    nargs: int = Field(default=1, description="Phase 3: values one occurrence takes: N > 1 for an option (a tuple of "
                                              "N), -1 for a variadic argument (every remaining positional token)")
    attrs: dict[str, Any] = Field(default_factory=dict, description="Other existing keyword arguments of the library "
                                                                   "parameter, passed verbatim (Phase 1)")
    api_args: dict[str, Any] = Field(default_factory=dict, description="New-API keyword arguments on this param")
    exit_message: str | None = Field(default=None, description="kind=exit: the line printed before exiting (Phase 2)")
    dest: str | None = Field(default=None, pattern=_PY, description="Destination (the parameter name the value is "
                                                                   "stored under) when several options share one; "
                                                                   "default: name (Phase 1)")

    @property
    def key(self) -> str:
        """The destination this parameter's value is stored under (``ctx.params`` key, default_map key)."""
        return self.dest or self.name

    @property
    def has_default(self) -> bool:
        return self.default != UNSET

    @property
    def has_flag_value(self) -> bool:
        return self.flag_value != UNSET


class CommandSpec(_Strict):
    name: str = "cli"
    params: tuple[ParamSpec, ...] = Field(min_length=1)
    api_args: dict[str, Any] = Field(default_factory=dict, description="New-API keyword arguments on the command")
    context_settings: dict[str, Any] = Field(default_factory=dict, description="Library context settings (Phase 1)")
    add_help_option: bool = Field(default=True, description="Phase 2: the command has an implicit help option")


# --- operations ---------------------------------------------------------------------------------


class _Op(_Strict):
    id: str = Field(pattern=_ID)
    after: tuple[str, ...] = Field(default=(), description="Data edges: ids of the ops this op consumes")
    on_error: str | None = Field(default=None, description="Error edge: the format_error op that words a failure")
    note: str = ""


class ReadSource(_Op):
    op: Literal["read_source"]
    param: str
    source: Source
    none_is_unset: bool | None = Field(default=None, description="source=default only: an explicit default of None "
                                                                  "means 'no default declared' (library < 8.3). False "
                                                                  "(the pin): None is a value (Phase 1). Omitted (Phase "
                                                                  "2): the target era's baseline")


class ResolvePrecedence(_Op):
    op: Literal["resolve_precedence"]
    param: str
    order: tuple[Source, ...] = Field(min_length=1, description="Highest priority first")


class NumberWithUnits(_Strict):
    kind: Literal["number_with_units"]
    units: tuple[tuple[str, int], ...] = Field(min_length=1, description="(symbol, size in base units), largest first")
    descending: bool = True
    each_once: bool = True
    bare_number_unit: str | None = Field(default=None, description="Unit of a bare number; None forbids bare numbers")
    case_sensitive: bool = True
    strip: bool = True
    ascii_digits_only: bool = True
    max_total: int | None = Field(default=None, description="Values above this are invalid (e.g. timedelta overflow)")
    result: Literal["int", "timedelta"] = "int"


class ListWithSeparator(_Strict):
    kind: Literal["list_with_separator"]
    separator: str = Field(min_length=1)
    strip_items: bool = True
    drop_empty: bool = True
    sources: tuple[Source, ...] = Field(default=("env",), description="Sources whose text is split")


class KeyValue(_Strict):
    kind: Literal["key_value"]
    separator: str = Field(default="=", min_length=1)
    key_pattern: str = r"[A-Za-z_][A-Za-z0-9_]*"
    strip: bool = True


class ValueMap(_Strict):
    """v1.9 E5 (``structured parsing``; DESIGN.md §7): a text is one of a fixed table's names and stands for that
    name's number. Names are matched ASCII-case-folded unless ``case_sensitive``; a number that is one of the
    table's values passes through (a default or a config value already converted). ``on_miss: first`` exists for a
    wrong solution only (a miss becomes the first value instead of an error)."""

    kind: Literal["value_map"]
    entries: tuple[tuple[Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,20}$")], int], ...] = Field(min_length=2)
    case_sensitive: bool = False
    on_miss: Literal["error", "first"] = "error"


Grammar = Annotated[Union[NumberWithUnits, ListWithSeparator, KeyValue, ValueMap], Field(discriminator="kind")]


class Parse(_Op):
    op: Literal["parse"]
    param: str
    grammar: Grammar


class Range(_Strict):
    kind: Literal["range"]
    min: int | None = None
    max: int | None = None
    min_inclusive: bool = True
    max_inclusive: bool = True


class OneOf(_Strict):
    kind: Literal["one_of"]
    values: tuple[str, ...] = Field(min_length=1)
    case_sensitive: bool = True


class Regex(_Strict):
    kind: Literal["regex"]
    pattern: str = Field(min_length=1)


class Length(_Strict):
    kind: Literal["length"]
    min: int | None = Field(default=None, ge=0)
    max: int | None = Field(default=None, ge=0)
    min_inclusive: bool = True
    max_inclusive: bool = True
    applies_to: Literal["value", "items"] = Field(default="value", description="'items' counts a list's items")
    skip_when_default: bool = Field(default=False, description="Not checked when the value came from the default")


class Required(_Strict):
    """Phase 1: the parameter must get a value from somewhere other than an absent default (the library's required=True)."""

    kind: Literal["required"]


class Suffix(_Strict):
    """v1.9 E6 (docs/v19/DESIGN.md §8): the text must end with one of the suffixes (a file-name extension check).
    ``anywhere`` and ``dotless_ok`` are wrong-solution readings only (a feature never sets them)."""

    kind: Literal["suffix"]
    values: tuple[Annotated[str, Field(pattern=r"^\.[a-z0-9]{1,8}$")], ...] = Field(min_length=1)
    case_sensitive: bool = False
    anywhere: bool = Field(default=False, description="wrong solution: the suffix may occur anywhere in the text")
    dotless_ok: bool = Field(default=False, description="wrong solution: a value without any '.' is accepted")


Predicate = Annotated[Union[Range, OneOf, Regex, Length, Required, Suffix], Field(discriminator="kind")]


class Validate(_Op):
    op: Literal["validate"]
    param: str
    predicate: Predicate


class Conflict(_Op):
    op: Literal["conflict"]
    params: tuple[str, ...] = Field(min_length=2)
    symmetric: bool = Field(default=True, description="False: only detected when params[1] is processed first")
    explicit_sources: tuple[Source, ...] = ("cli", "env")


class RequireTogether(_Op):
    op: Literal["require_together"]
    params: tuple[str, ...] = Field(min_length=2)
    explicit_sources: tuple[Source, ...] = ("cli", "env")


class Accumulate(_Op):
    op: Literal["accumulate"]
    param: str
    policy: Literal["append", "count"] = "append"
    max_count: int | None = Field(default=None, ge=1)
    inclusive: bool = Field(default=True, description="max_count occurrences are allowed")
    count_sources: tuple[Source, ...] = Field(default=("cli",), description="Sources whose items count as uses")


class Lower(_Strict):
    kind: Literal["lower"]


class Strip(_Strict):
    kind: Literal["strip"]


class Clamp(_Strict):
    kind: Literal["clamp"]
    min: int | None = None
    max: int | None = None


TransformFn = Annotated[Union[Lower, Strip, Clamp], Field(discriminator="kind")]


class Transform(_Op):
    op: Literal["transform"]
    param: str
    fn: TransformFn


# Field library for format_error templates. Each field names what it renders; validation checks that
# every field is available from every op that routes its failure to this format_error.
FIELD_LIBRARY: dict[str, str] = {
    "param.opts": "the failing parameter's option strings, each single-quoted, joined by ' / '",
    "first.opts": "the earlier-declared parameter of the failing set (conflict, require_together)",
    "second.opts": "the later-declared parameter of the failing pair (conflict)",
    "given.opts": "the earliest-declared supplied parameter of the set (require_together)",
    "missing.opts": "the earliest-declared missing parameter of the set (require_together)",
    "raw.repr": "Python repr() of the raw value as received",
    "raw.str": "the raw value as received",
    "value.compact": "the parsed value written compactly by the parse grammar (number_with_units)",
    "value.str": "str() of the parsed value",
    "bound.compact": "the violated bound written compactly (number_with_units)",
    "bound": "the violated bound",
    "count": "the number of uses observed (accumulate, length)",
    "limit": "the limit that was exceeded (accumulate max_count, length min/max)",
    "choices": "the allowed values joined by ', ' (one_of)",
    "choices.repr": "repr() of each allowed value, joined by ', ' (one_of; Phase 1)",
    "envvar": "the failing parameter's declared envvar (Phase 1)",
}
FIELDS_BY_OP: dict[str, frozenset[str]] = {
    "parse": frozenset({"param.opts", "raw.repr", "raw.str"}),
    "validate": frozenset({"param.opts", "raw.repr", "raw.str", "value.compact", "value.str", "bound.compact",
                           "bound", "count", "limit", "choices", "choices.repr", "envvar"}),
    "accumulate": frozenset({"param.opts", "count", "limit"}),
    "conflict": frozenset({"first.opts", "second.opts"}),
    "require_together": frozenset({"first.opts", "given.opts", "missing.opts"}),
    "merge": frozenset({"first.opts", "second.opts"}),
}


class ConditionalField(_Strict):
    """Phase 1: a placeholder rendered only when its conditions hold (else empty). ``template`` may use
    dot-free FIELD_LIBRARY keys (e.g. ``{envvar}``); conditions are help_fragment-style predicates over the
    failing parameter's declaration."""

    when: tuple["HelpWhenRef", ...] = Field(min_length=1)
    template: str


class HelpWhenRef(_Strict):
    attr: str
    truthy: bool = True


class FormatError(_Op):
    op: Literal["format_error"]
    error_class: ErrorClass
    template: str = Field(min_length=1, description="Python str.format template; placeholders are field aliases")
    fields: dict[str, str] = Field(default_factory=dict, description="placeholder -> FIELD_LIBRARY key")
    exit_code: int = Field(default=2, ge=1, le=255)
    conditional: dict[str, ConditionalField] = Field(default_factory=dict, description="Phase 1: placeholder -> "
                                                                                       "conditionally rendered field")


class RecordState(_Op):
    op: Literal["record_state"]
    param: str
    expose: Literal["parameter_source"] = "parameter_source"


class Merge(_Op):
    """Phase 1: several parameters write one destination; which value the destination keeps.

    Parameters are visited in processing order. ``by_source``: a value from a more explicit source
    (cli > env > config > default) replaces a less explicit one and is never replaced by it. Otherwise the
    ``policy`` decides: ``last-wins`` / ``first-wins`` by processing order; ``explicit-over-default`` is
    last-wins except that, when both values come from the default source, a declared ``default=`` beats an
    auto-derived one; ``error`` fails when two members are supplied from cli or env.
    """

    op: Literal["merge"]
    dest: str = Field(pattern=_PY)
    params: tuple[str, ...] = Field(min_length=2)
    policy: Literal["last-wins", "first-wins", "explicit-over-default", "error"] = "last-wins"
    by_source: bool = False


class AttrTest(_Strict):
    """One test of a declared attribute (Phase 1 declaration phase)."""

    attr: str = Field(pattern=_PY)
    is_: Any = Field(default=None, alias="is", description="the attribute equals this value")
    lt: float | None = Field(default=None, description="numeric attribute below this bound")
    gt_attr: str | None = Field(default=None, description="numeric attribute above another declared attribute")
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class DeclareCheck(_Op):
    """Phase 1, declaration phase: a check that runs when an Option is constructed, before any invocation.

    The check fails when every test in ``when`` holds for the declaration's attributes (missing attributes
    take ``defaults``). Its error is raised from the constructor with ``template`` formatted with ``{name}``
    (the declaration's first option string) and the attribute values (``{attr.<name>}`` -> ``{attr_<name>}``).
    """

    op: Literal["declare_check"]
    target: Literal["option"] = "option"
    when: tuple[AttrTest, ...] = ()
    decls_rule: Literal["bare-name", "same-flag"] | None = Field(
        default=None, description="Phase 3: a test of the option strings themselves: no string is an option "
                                  "(a bare name, e.g. 'foo'), or an on/off pair repeats one flag ('--foo/--foo'). "
                                  "Template fields: {name} (the first string), {decl} and {decl_repr} (the "
                                  "offending string)")
    defaults: dict[str, Any] = Field(default_factory=dict, description="attribute values when not declared")
    base: dict[str, Any] = Field(default_factory=dict, description="attributes every generated declaration carries")
    error_class: Literal["TypeError", "ValueError"] = "TypeError"
    template: str = Field(min_length=1)

    @model_validator(mode="after")
    def _has_a_test(self) -> "DeclareCheck":
        if not self.when and self.decls_rule is None:
            raise ValueError("a declare_check needs attribute tests (when) or a decls_rule")
        return self


class HelpWhen(_Strict):
    """A predicate of a help fragment over the declaration (``attr``) or the context settings (``ctx``)."""

    attr: str | None = None
    ctx: str | None = None
    truthy: bool = True


class HelpFragment(_Op):
    """Phase 1 help records: one slot of ``Parameter.get_help_record(ctx)``'s (left, right) pair.

    The oracle stops at the help record: line wrapping and column layout stay with the library's formatter, a
    platform primitive none of these features change (DECISIONS P1-D10). Slots:

    * ``names``: the left part. Option strings joined by ", " (``name_order``: sorted by prefix length, as
      the library's ``join_options``, or declaration order), the metavar unless the option is a flag, secondary
      strings after " / " (``; `` when any prefix is a slash). An argument's left part is its metavar.
    * ``help``: the declared help text (``dedent``: ``inspect.cleandoc``), plus the deprecation label
      ``(DEPRECATED)`` / ``(DEPRECATED: <reason>)`` joined by ``label_separator``.
    * ``extra``: one bracketed item, in fragment order, joined by "; ": ``key`` envvar | default | required,
      rendered with ``template`` (``{value}``). ``when`` gates it. For ``default``, ``settings_order`` is a
      precedence over settings (Option.show_default vs Context.show_default), ``default_from`` says whether a
      context default_map value replaces the declared default, and ``render`` options pick the field-rendering
      table's help rules.
    * ``hidden``: a hidden option has no help record (None).
    """

    op: Literal["help_fragment"]
    params: tuple[str, ...] = Field(default=(), description="fixture params it applies to; () = all")
    slot: Literal["names", "help", "extra", "hidden"]
    key: Literal["", "envvar", "default", "required", "attr"] = ""
    attr: str = Field(default="", description="key=attr: the declared attribute (or new API keyword) rendered")
    template: str = "{value}"
    when: tuple[HelpWhen, ...] = ()
    name_order: Literal["prefix", "declaration"] = "prefix"
    dedent: bool = True
    label_separator: str = " "
    settings_order: tuple[Literal["option", "context"], ...] | None = Field(
        default=None, description="precedence of the show_default settings; omitted (Phase 2): the target era's "
                                  "baseline (the pin: option over context)")
    settings_combine: Literal["precedence", "or"] | None = Field(
        default=None, description="Phase 2: how the show_default settings combine: by settings_order precedence, or "
                                  "shown when either is truthy (8.0 line); omitted: the target era's baseline")
    default_from: Literal["declared", "default_map"] = "declared"
    render: dict[str, str] = Field(default_factory=dict, description="empty_string: quoted|hidden, "
                                                                     "bool_switch: opt-name|value, "
                                                                     "bool_flag_false: hidden|value; a key left out "
                                                                     "takes the target era's baseline (Phase 2)")


class HelpOptionOp(_Op):
    """Phase 2 (Stage 4): the help option every command declares implicitly, made observable.

    Its names are the context's ``help_option_names`` (default ``("--help",)``), duplicates dropped and names any
    declared parameter already uses removed. ``names_order`` says whether they keep declaration order or come from
    an unordered set (then only order-free observations are generated). It is eager: when given, it prints the help
    page and exits 0 before any non-eager parameter is processed. ``eager_order`` places it among the other eager
    parameters given on the command line: in invocation order, or after all of them (the library re-created the
    option per call, so it was never found in the invocation order). Both default to the target era. The help
    record is ``(names joined like any option, help)``.
    """

    op: Literal["help_option"]
    names_order: Literal["declaration", "set"] | None = None
    eager_order: Literal["invocation", "after-eager"] | None = None
    help: str = "Show this message and exit."


class PromptOp(_Op):
    """Phase 2 (Stage 5): a parameter declared with ``prompt`` (attrs) asks for its value when the command line, the
    environment and the default map give none. The prompt line is ``<text>[ (<choices>)][ [<default>]]: `` where
    text is the ``prompt`` string, or the parameter name capitalised (underscores as spaces). An empty answer takes
    the default. ``show_default`` says how the option's ``show_default`` controls the bracketed default:
    ``always`` (ignored: the default is shown), ``bool`` (False hides it; anything else shows it), ``string`` (as
    bool, and a string is shown as ``(<string>)`` instead of the value). Omitted: the target era's rule.
    """

    op: Literal["prompt"]
    param: str
    show_default: Literal["always", "bool", "string"] | None = None


class Activate(_Op):
    """Phase 1: what one occurrence of a flag stands for (its activation value).

    Without an ``activate`` op (or for a parameter the op leaves out) a flag follows its target era's baseline
    (``repoforge.ir.eras``; no target: the pin's rule: primary -> flag_value if declared, else True; secondary ->
    False). Phase 2: every parameter defaults to the era baseline; a value given here is the feature's delta.
    """

    op: Literal["activate"]
    param: str
    unset_flag_value: Literal["true", "not_default"] | None = Field(
        default=None, description="A flag without flag_value activates to True, or to `not default` when a "
                                    "default is declared (the 8.1 line's rule)")
    default_true_sentinel: Literal["none", "all-flags", "non-bool-flags", "non-bool-truthy"] | None = Field(
        default=None, description="Which flags treat a declared default=True as 'active by default' "
                                              "(the default resolves to flag_value). The pin: non-boolean flags only. "
                                              "non-bool-truthy (8.1 line): any truthy default of a non-boolean "
                                              "flag gives flag_value, a falsy one None")
    env: Literal["bool", "flag_value_if_set", "raw"] | None = Field(
        default=None, description="A flag's envvar: parsed as a boolean word, or (8.2 line) any non-empty value "
                                    "gives flag_value when flag_value is truthy, or (raw, 8.0/8.1 lines) a "
                                    "non-boolean flag takes the text verbatim (a boolean flag still parses a word)")
    config_true: Literal["value", "flag_value"] | None = Field(
        default=None, description="Phase 2: a default_map value True on a non-boolean flag is the value True (then "
                                  "converted by the flag's type), or activates the flag (flag_value; 8.2.2)")
    unset_default: Literal["none", "false"] | None = Field(
        default=None, description="Phase 2: a non-boolean flag without a declared default resolves to None, or to "
                                  "False converted by the flag's type (8.2.2)")


class ExtensionOp(_Op):
    """Phase 2 (Stage 7): an op from a replay-verified extension package (``repoforge.ir.extensions``).

    ``ext`` names the package; ``args`` are validated by the package's own schema when the feature is built. The
    package supplies the op's semantics (interpreter and help hooks), its case deriver and mutation operators, and
    (in the adapter) its binding. An unknown ``ext`` is a validation error. Extensions are long-tail ops accepted by
    their own protocol (docs/research/phase2/evidence/07-extensions.md), not by the op-family stopping rule.
    """

    op: Literal["extension"]
    ext: str = Field(pattern=r"^[a-z][a-z0-9_]{0,40}$")
    param: str | None = None
    args: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _args_valid(self) -> "ExtensionOp":
        from repoforge.ir import extensions

        extensions.get(self.ext).parse_args(self.args)
        return self


_KEY = r"^[A-Za-z_][A-Za-z0-9_]{0,40}$"


class ConfigLookup(_Op):
    """v1.9 E1 (``source:file-or-config``; DESIGN.md §3): where in the configuration (the context's default map) a
    parameter's ``config`` source is read.

    The config source has data from the first present of: the key ``path`` (every prefix a mapping holding the next
    key), the ``section`` entry ``config[section][key]`` (the parent section the parameter inherits from), in
    ``order``; then the parameter's own key (the library's lookup, unchanged). A lookup that meets a value which is
    not a mapping is absent, never an error. The keywords that carry ``path`` and ``section`` on the parameter are
    named by ``path_keyword`` and ``section_keyword`` (their values are in the fixture's ``api_args``: a dotted
    path and a section name).

    Two fields exist for the wrong solutions only (a stated feature keeps their defaults): ``own_entry: first``
    reads the parameter's own key before the lookups, and ``split_path: false`` reads the dotted path as one flat
    key."""

    op: Literal["config_lookup"]
    param: str
    path: tuple[Annotated[str, Field(pattern=_KEY)], ...] = ()
    section: str | None = Field(default=None, pattern=_KEY)
    order: Literal["path-first", "section-first"] = "path-first"
    own_entry: Literal["last", "first"] = "last"
    split_path: bool = True
    path_keyword: str | None = Field(default=None, pattern=_PY)
    section_keyword: str | None = Field(default=None, pattern=_PY)

    @model_validator(mode="after")
    def _has_a_lookup(self) -> "ConfigLookup":
        if not self.path and self.section is None:
            raise ValueError("a config_lookup needs a path or a section")
        if bool(self.path) != (self.path_keyword is not None):
            raise ValueError("path and path_keyword go together")
        if (self.section is None) != (self.section_keyword is None):
            raise ValueError("section and section_keyword go together")
        return self


class DefaultRule(_Op):
    """v1.9 E3 (conditional defaults; DESIGN.md §5), mode ``extend``: a repeatable option's declared default is the
    starting value, so values given from any other source are added to it instead of replacing it. With nothing
    given the result is the default, as before. The source reported is that of the given values. The Option keyword
    that turns it on is named by ``keyword`` (its value, ``True``, is in the fixture's ``api_args``).

    Two fields exist for the wrong solutions only (a stated feature keeps their defaults): ``position: last`` puts
    the default's items after the given ones, and ``from_default`` extends even a value that came from the default
    (the default twice)."""

    op: Literal["default_rule"]
    param: str
    mode: Literal["extend"] = "extend"
    keyword: str = Field(pattern=_PY)
    position: Literal["first", "last"] = "first"
    from_default: bool = False


Operation = Annotated[
    Union[ReadSource, ResolvePrecedence, Parse, Validate, Conflict, RequireTogether, Accumulate, Transform,
          FormatError, RecordState, Activate, Merge, DeclareCheck, HelpFragment, HelpOptionOp, PromptOp,
          ExtensionOp, ConfigLookup, DefaultRule],
    Field(discriminator="op"),
]

OUTPUT_KIND: dict[str, str] = {
    "read_source": "RAW", "accumulate": "SOURCED", "resolve_precedence": "SOURCED", "parse": "VALUE",
    "transform": "VALUE", "validate": "VALUE", "conflict": "CHECK", "require_together": "CHECK",
    "record_state": "STATE", "format_error": "ERROR", "activate": "RAW",
    "merge": "SOURCED", "declare_check": "DECL", "help_fragment": "HELP", "help_option": "HELP",
    "prompt": "RAW", "extension": "EXT", "config_lookup": "RAW", "default_rule": "RAW",
}
# Which producer kinds each op may consume through ``after``.
INPUT_KINDS: dict[str, frozenset[str]] = {
    "read_source": frozenset(),
    "accumulate": frozenset({"SOURCED"}),
    "resolve_precedence": frozenset({"RAW"}),
    "parse": frozenset({"RAW", "SOURCED", "VALUE"}),
    "transform": frozenset({"SOURCED", "VALUE"}),
    "validate": frozenset({"SOURCED", "VALUE"}),
    "conflict": frozenset({"SOURCED", "VALUE"}),
    "require_together": frozenset({"SOURCED", "VALUE"}),
    "record_state": frozenset({"SOURCED", "VALUE"}),
    "format_error": frozenset(),
    "activate": frozenset({"RAW"}),
    "merge": frozenset({"SOURCED", "VALUE"}),
    "declare_check": frozenset(),
    "help_fragment": frozenset(),
    "help_option": frozenset(),
    "prompt": frozenset(),
    "extension": frozenset(),
    "config_lookup": frozenset(),
    "default_rule": frozenset(),
}
CAN_FAIL: frozenset[str] = frozenset({"parse", "validate", "accumulate", "conflict", "require_together", "merge"})


class Unexpressed(_Strict):
    """A rule of the real feature the catalogue cannot express (RQ1 evidence)."""

    rule: str
    why: str


class RepoPin(_Strict):
    adapter: str = Field(min_length=1)
    commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    tag: str = ""


class Target(_Strict):
    """Phase 2: the library version the spec describes. Its era (``repoforge.ir.eras``) supplies every rule the spec
    does not state. Absent: the pin."""

    repo: str = Field(min_length=1, description="the adapter name whose era table applies")
    version: str = Field(pattern=r"^\d+(\.\d+){0,2}", description="e.g. '8.1.3' or '8.2.0.dev0' (a development "
                                                                   "version belongs to the release it leads to)")


class Feature(_Strict):
    schema_version: Literal["repoforge-ir/1"] = SCHEMA
    id: str = Field(pattern=_SLUG)
    kind: Literal["feature", "change", "bugfix"]
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    provenance: Provenance = "human-authored"
    repo: RepoPin
    target: Target | None = None
    api: tuple[ApiItem, ...] = ()
    rules: dict[str, Any] = Field(default_factory=dict, description="Phase 3: explicit deltas against the target "
                                                                   "era's baseline rules (repoforge.ir.eras.Baseline)")
    command: CommandSpec
    ops: tuple[Operation, ...] = Field(min_length=1)
    unexpressed: tuple[Unexpressed, ...] = ()

    @model_validator(mode="after")
    def _rules_known(self) -> "Feature":
        if self.rules:
            from repoforge.ir.eras import Baseline

            unknown = sorted(set(self.rules) - set(Baseline.__dataclass_fields__) - {"era", "note"} | (
                set(self.rules) & {"era", "note"}))
            if unknown:
                raise ValueError(f"unknown era rule(s): {unknown}")
        return self

    def op(self, op_id: str) -> Any:
        for o in self.ops:
            if o.id == op_id:
                return o
        raise KeyError(op_id)

    def param(self, name: str) -> ParamSpec:
        for p in self.command.params:
            if p.name == name:
                return p
        raise KeyError(name)

    def ops_of(self, kind: str) -> list[Any]:
        return [o for o in self.ops if o.op == kind]


ConditionalField.model_rebuild()
