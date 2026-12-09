"""Reference interpreter for IR features: the oracle the generated tests are derived from.

Pure Python. It must **not** import the target CLI library (or any other): it encodes the IR's semantics, not one
implementation's. Given a feature and an invocation (argv tokens, environment, config mapping, defaults),
it returns either the resolved values with the source of each, or the error that the feature's
``format_error`` nodes produce (class, exact message, exit code).

Semantics (documented in docs/research/phase0/ir.md, "Interpreter semantics"):

1. **Tokens.** ``--name value``, ``--name=value``, ``-n value``, flags, secondary flags, count flags and
   positional arguments for the fixture's parameters. Anything else is outside the domain and raises
   ``Unsupported`` (the generators never produce it).
2. **Sources.** cli (last occurrence wins; repeated occurrences collect for multiple/count params),
   env (the param's envvar; an empty string counts as absent), config (the mapping, keyed by param name),
   default (the invocation's default override, else the fixture's default).
3. **Precedence.** A ``resolve_precedence`` op gives the order; without one the order is
   cli > env > config > default. The resolved source is the first with data; ``default`` always has data.
4. **Processing order.** Parameters are processed in order of their first command-line appearance, then
   the remaining ones in declaration order. Each parameter's own ops run in topological order;
   the first failure ends the run.
5. **Cross-parameter checks** (``conflict``, ``require_together``) run after every parameter is
   processed. All violations are collected and the reported one is the smallest by the declaration
   indices of the parameters it names (ties: op position).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from repoforge.ir import eras, extensions, render
from repoforge.ir.models import UNSET, Feature, ParamSpec
from repoforge.ir.validation import topo_order

STANDARD_ORDER = ("cli", "env", "config", "default")
SOURCE_NAMES = {"cli": "COMMANDLINE", "env": "ENVIRONMENT", "config": "DEFAULT_MAP", "default": "DEFAULT",
                "prompt": "PROMPT"}
_TRUE = {"1", "true", "t", "yes", "y", "on"}
_FALSE = {"0", "false", "f", "no", "n", "off"}
_MAX_DIGITS = 40  # longer digit runs are always above any max_total; avoids int() digit limits


FLAG_NEEDS_VALUE = "__flag_needs_value__"  # Phase 1: an optional-value occurrence (resolves to flag_value)


class Unsupported(ValueError):
    """The invocation is outside the interpreter's domain (e.g. an unknown option)."""


@dataclass(frozen=True)
class Seconds:
    """A whole number of seconds produced by a ``number_with_units`` grammar with ``result: timedelta``."""

    seconds: int


@dataclass(frozen=True)
class Invocation:
    argv: tuple[str, ...] = ()
    env: Mapping[str, str] = field(default_factory=dict)
    config: Mapping[str, Any] = field(default_factory=dict)
    defaults: Mapping[str, Any] = field(default_factory=dict)
    input: tuple[str, ...] = ()  # Phase 2: lines typed at prompts, in order


@dataclass(frozen=True)
class ErrorOutcome:
    error_class: str  # usage | bad_parameter
    message: str
    exit_code: int
    op_id: str
    param: str | None  # the parameter a bad_parameter error is about
    fields: tuple[tuple[str, str], ...] = ()  # the field-library values the failing op offered (Phase 1)


@dataclass(frozen=True)
class ExitOutcome:
    """Phase 2 (Stage 4): an eager parameter ended the run before any value was resolved (exit code 0)."""

    kind: str  # "help": the help page was printed; "message": an exit-kind parameter printed its message
    text: str  # help: the help text of the option that was given; message: the printed line
    param: str  # the parameter that exited ("__help__" for the implicit help option)


HELP = "__help__"  # Phase 2: the implicit help option's name in occurrence maps


@dataclass(frozen=True)
class Outcome:
    values: dict[str, Any] | None
    sources: dict[str, str] | None
    error: ErrorOutcome | None
    exit: ExitOutcome | None = None
    prompts: tuple[str, ...] = ()  # Phase 2: each prompt line as printed, with the typed answer echoed

    @property
    def ok(self) -> bool:
        return self.error is None


class _LibFail(Exception):
    """Phase 3: an error the library itself raises (not a feature's format_error op), e.g. a nargs count mismatch."""

    def __init__(self, error_class: str, message: str, param: str) -> None:
        super().__init__(message)
        self.error_class, self.message, self.param = error_class, message, param


class _Fail(Exception):
    def __init__(self, op: Any, fields: dict[str, Any], param: str | None) -> None:
        super().__init__(op.id)
        self.op, self.fields, self.param = op, fields, param


# --- helpers ------------------------------------------------------------------------------------


def opts_text(p: ParamSpec) -> str:
    return " / ".join(f"'{d}'" for d in p.decls) if p.decls else f"'{p.name.upper()}'"


def compact(seconds: int, units: tuple[tuple[str, int], ...]) -> str:
    if seconds == 0:
        return f"0{units[-1][0]}"
    parts = []
    for sym, size in units:
        n, seconds = divmod(seconds, size)
        if n:
            parts.append(f"{n}{sym}")
    return "".join(parts)


def to_bool(text: str) -> bool | None:
    t = text.strip().lower()
    if t in _TRUE:
        return True
    if t in _FALSE:
        return False
    return None


def help_names(feature: Feature) -> list[str]:
    """Phase 2: the implicit help option's names: the context's help_option_names (default --help), duplicates
    dropped, names a declared parameter uses removed (in declaration order; the era says whether that order holds)."""
    if not feature.command.add_help_option:
        return []
    names = list(dict.fromkeys(feature.command.context_settings.get("help_option_names", ["--help"])))
    used = {d for p in feature.command.params for d in (*p.decls, *p.secondary)}
    return [n for n in names if n not in used]


_HELP_PARAM = ParamSpec(name="help_", decls=("--help",), kind="flag")


def tokenize(feature: Feature, argv: tuple[str, ...],
             seq: list[tuple[str, Any]] | None = None) -> tuple[dict[str, list[Any]], list[str]]:
    """Per-param command-line occurrences, and param names in order of first appearance.

    ``seq`` (Phase 1), when given, receives every occurrence as (param name, token value) in argv order.
    Phase 2: the implicit help option's names map to ``HELP``; help- and exit-kind parameters are flags.
    """
    by_opt: dict[str, tuple[ParamSpec, Any]] = {}
    for p in feature.command.params:
        for d in p.decls:
            by_opt[d] = (p, True)
        for d in p.secondary:
            by_opt[d] = (p, False)
    for d in help_names(feature):
        by_opt[d] = (_HELP_PARAM.model_copy(update={"name": HELP}), True)
    positional = [p for p in feature.command.params if p.kind == "argument"]
    occ: dict[str, list[Any]] = {p.name: [] for p in feature.command.params}
    occ[HELP] = []
    order: list[str] = []
    i = 0
    while i < len(argv):
        tok = argv[i]
        name, _, inline = tok.partition("=") if tok.startswith("--") else (tok, "", "")
        if tok.startswith("-") and tok != "-":
            if name not in by_opt:
                raise Unsupported(f"unknown option {tok!r}")
            p, primary = by_opt[name]
            if p.kind in ("flag", "help", "exit") or p.count:
                if inline:
                    raise Unsupported(f"flag {name!r} with a value")
                occ[p.name].append(primary if p.kind in ("flag", "help", "exit") else True)
                if seq is not None:
                    seq.append((p.name, occ[p.name][-1]))
            else:
                if "=" in tok and tok.startswith("--"):
                    value = inline
                elif p.has_flag_value and (i + 1 >= len(argv) or (argv[i + 1].startswith("-")
                                                                   and argv[i + 1] != "-")):
                    value = FLAG_NEEDS_VALUE  # Phase 1: an optional-value option given without its value
                elif p.nargs > 1:  # Phase 3: an option taking N values
                    if inline or len(argv) - i - 1 < p.nargs:
                        raise Unsupported(f"option {tok!r} with fewer than {p.nargs} values (a usage error)")
                    value = tuple(argv[i + 1:i + 1 + p.nargs])
                    if any(v.startswith("-") and v != "-" for v in value):
                        raise Unsupported(f"option {tok!r}: a value looks like an option")
                    i += p.nargs
                else:
                    if i + 1 >= len(argv):
                        raise Unsupported(f"option {tok!r} without a value")
                    i += 1
                    value = argv[i]
                occ[p.name].append(value)
                if seq is not None:
                    seq.append((p.name, value))
            if p.name not in order:
                order.append(p.name)
        else:
            if not positional:
                raise Unsupported(f"unexpected positional token {tok!r}")
            if positional[0].nargs == -1 and len(positional) > 1:
                raise Unsupported("a variadic argument before another argument")
            p = positional[0] if positional[0].nargs == -1 else positional.pop(0)  # Phase 3: variadic keeps all
            occ[p.name].append(tok)
            if p.name not in order:
                order.append(p.name)
        i += 1
    return occ, order


# --- interpreter ---------------------------------------------------------------------------------


class Interpreter:
    def __init__(self, feature: Feature) -> None:
        self.f = feature
        self.order = topo_order(feature)
        self.decl_index = {p.name: n for n, p in enumerate(feature.command.params)}
        self.op_index = {o.id: n for n, o in enumerate(feature.ops)}
        self._pooled: dict[str, list[Any]] = {}
        self.base = eras.baseline(feature)  # Phase 2: the target era's rules (no target: the pin)
        # Phase 2 Stage 7: extension ops by parameter (their hooks run before the core's rules)
        self.ext = {p.name: extensions.ops_of(feature, p) for p in feature.command.params}

    # sources ---------------------------------------------------------------------------------

    def _list_parse_on(self, p: ParamSpec, source: str) -> bool:
        return any(o.op == "parse" and o.param == p.name and o.grammar.kind == "list_with_separator"
                   and source in o.grammar.sources for o in self.f.ops)

    def _act(self, p: ParamSpec) -> Any:
        return next((o for o in self.f.ops if o.op == "activate" and o.param == p.name), None)

    def rule(self, p: ParamSpec, name: str) -> Any:
        """Phase 2: an activation rule for ``p``: the activate op's value when it states one (the feature's delta),
        else the target era's baseline."""
        act = self._act(p)
        v = getattr(act, name, None) if act is not None else None
        return v if v is not None else getattr(self.base, name)

    def none_is_unset(self, p: ParamSpec) -> bool:
        rs = next((o for o in self.f.ops if o.op == "read_source" and o.param == p.name and o.source == "default"),
                  None)
        if rs is not None and rs.none_is_unset is not None:
            return rs.none_is_unset
        return self.base.none_is_unset

    def _classic_flag_value(self, p: ParamSpec, inv: Invocation) -> bool:
        """The flag_value the library's 8.2 line derives for a boolean flag without one: ``not default`` (truthy?)."""
        d = inv.defaults.get(p.name, p.default)
        return not (d != UNSET and d is not None and bool(d))

    def _is_bool_flag(self, p: ParamSpec) -> bool:
        return p.kind == "flag" and (not p.has_flag_value or isinstance(p.flag_value, bool))

    def _sentinel(self, p: ParamSpec, default: Any) -> Any:
        """default=True on a flag may mean 'active by default' (resolves to flag_value)."""
        rule = self.rule(p, "default_true_sentinel")
        if rule == "non-bool-truthy" and p.kind == "flag" and not self._is_bool_flag(p):
            return p.flag_value if default else None  # the 8.1 line's Option.get_default
        if p.kind != "flag" or default is not True or not p.has_flag_value:
            return default
        if rule == "all-flags" or (rule == "non-bool-flags" and not self._is_bool_flag(p)):
            return p.flag_value
        return default

    def _activation(self, p: ParamSpec, inv: Invocation, primary: bool) -> Any:
        """The value one flag occurrence stands for (the library's classic rule; Stage 3 makes it an op).

        A flag with secondary option strings is a boolean switch: primary -> True, secondary -> False.
        Otherwise the occurrence gives ``flag_value`` when declared, else ``not default`` when a default
        is declared, else True.
        """
        if not primary:
            return False
        if p.secondary:
            return True
        if p.has_flag_value:
            return p.flag_value
        if self.rule(p, "unset_flag_value") == "not_default":
            d = inv.defaults.get(p.name, p.default)
            if d != UNSET and d is not None:
                return not d
        return True

    def _raw(self, p: ParamSpec, source: str, occ: list[Any], inv: Invocation) -> tuple[bool, Any]:
        """(has data, raw value) for one source."""
        for ext, _o, a in self.ext.get(p.name, ()):  # Phase 2 Stage 7: an extension may own a source
            r = ext.raw(self, p, source, occ, inv, a)
            if r is not None:
                return r
        if source == "cli":
            pooled = self._pooled.get(p.name)
            if pooled is not None:  # a shared destination: the parser keeps every member's occurrences
                if not pooled:
                    return False, None
                return (True, tuple(pooled)) if p.multiple else (True, pooled[-1])
            if p.nargs == -1:  # Phase 3: a variadic argument (era rule variadic_env)
                rule = self.base.variadic_env
                if p.envvar and rule == "replace-cli":
                    return False, None  # the library discards the command-line values when an envvar is declared
                if occ:
                    return True, tuple(occ)
                return (True, ()) if rule == "never" or not p.envvar else (False, None)
            if not occ:
                return False, None
            if p.count:
                return True, len(occ)
            if p.kind == "flag":
                occ = [self._activation(p, inv, primary) for primary in occ]
            elif p.has_flag_value:
                occ = [p.flag_value if v == FLAG_NEEDS_VALUE else v for v in occ]
            if p.multiple:
                return True, tuple(occ)
            return True, occ[-1]
        if source == "env":
            if not p.envvar:
                return False, None
            text = inv.env.get(p.envvar)
            if not text:
                return False, None
            if p.kind == "flag":
                env_rule = self.rule(p, "env")
                if env_rule == "flag_value_if_set" and p.has_flag_value and p.flag_value:
                    return True, p.flag_value
                if env_rule == "flag_value_if_set" and not p.has_flag_value and not p.secondary \
                        and (self.rule(p, "unset_flag_value") == "true" or self._classic_flag_value(p, inv)):
                    # A boolean flag's own flag_value wins over the text: True at the pin
                    # (unset_flag_value "true"), the 8.2 line's `not default` under "not_default".
                    return True, True
                if env_rule == "raw" and not self._is_bool_flag(p):
                    return True, text  # 8.0/8.1 lines: a non-boolean flag takes its envvar text verbatim
                b = to_bool(text)
                if not self._is_bool_flag(p):  # the pin: a boolean reading of a non-boolean flag's envvar
                    if text == p.flag_value:
                        return True, p.flag_value
                    if b is None:
                        return False, None  # unrecognised: no value from the environment
                    return True, (p.flag_value if b else False)
                if b is None:
                    raise Unsupported(f"flag env value {text!r}")
                return True, b
            if p.nargs != 1:  # Phase 3: N values (or any number) split on whitespace
                return True, self._nargs_check(p, tuple(text.split()))
            if p.count:
                try:
                    return True, int(text)
                except ValueError as exc:
                    raise Unsupported(f"count env value {text!r}") from exc
            if p.multiple and not self._list_parse_on(p, "env"):
                return True, tuple(text.split())
            return True, text
        if source == "config":
            # v1.9 E1: a key path or a parent section first (own entry first: a wrong solution's reading)
            found = None if own_entry_first(self.f, p) and p.key in inv.config else config_lookup(self.f, p, inv.config)
            if found is not None:
                return True, scalar_config(found[0])
            if p.key not in inv.config:  # default_map is keyed by destination
                return False, None
            v = inv.config[p.key]
            if any(o.op == "config_lookup" for o in self.f.ops) and (
                    isinstance(v, Mapping) or (isinstance(v, (list, tuple)) and not p.multiple and p.nargs == 1)):
                # v1.9 E1: in a spec with key-path lookups the own entry is a scalar too (as scalar_config)
                raise Unsupported(f"a mapping or a list as {p.key!r}'s own configuration value")
            if v is True and p.kind == "flag" and not self._is_bool_flag(p) and p.has_flag_value                     and self.rule(p, "config_true") == "flag_value":
                return True, p.flag_value  # Phase 2 (8.2.2): default_map True activates a non-boolean flag
            if p.multiple and not isinstance(v, (list, tuple)):
                raise Unsupported(f"config value for multiple param {p.name!r} must be a list")
            if p.nargs != 1:  # Phase 3
                if not isinstance(v, (list, tuple)):
                    raise Unsupported(f"config value for nargs param {p.name!r} must be a list")
                return True, self._nargs_check(p, tuple(v))
            return True, tuple(v) if p.multiple else v
        default = inv.defaults.get(p.name, p.default)
        if default == UNSET or (default is None and self.none_is_unset(p)):
            # no default declared: the kind's own value (Phase 1 three-state model)
            if p.multiple or p.nargs == -1:
                return True, ()
            if p.nargs > 1:  # Phase 3: no default for N values: None (8.0), a library error before (era rule)
                if self.base.nargs_unset_default != "none":
                    raise Unsupported("nargs > 1 without a default raises in this era")
                return True, None
            if p.kind == "flag":
                # a boolean flag's own value is False; a non-boolean flag (flag_value of another type) has none,
                # or (Phase 2, unset_default "false": the 8.2.2 release) False converted by the flag's type
                if self._is_bool_flag(p) or self.rule(p, "unset_default") == "false":
                    return True, False
                return True, None
            if p.count:
                return True, 0
            return True, None
        default = self._sentinel(p, default)
        if default is None:
            # the value of absence: None stays None (a multiple param still collects into a tuple)
            if p.multiple:
                return True, ()
            if p.count:
                raise Unsupported("count option with default=None")
            return True, None
        elif p.multiple:
            if not isinstance(default, (list, tuple)):
                raise Unsupported(f"default for multiple param {p.name!r} must be a list")
            default = tuple(default)
        elif p.nargs != 1:  # Phase 3: a declared default of N values is checked like any other source
            if not isinstance(default, (list, tuple)):
                raise Unsupported(f"default for nargs param {p.name!r} must be a list")
            default = self._nargs_check(p, tuple(default))
        return True, default

    def _nargs_check(self, p: ParamSpec, values: tuple) -> tuple:
        """Phase 3: N values from the environment, the default map or a default must be exactly N."""
        if p.nargs < 1 or len(values) == p.nargs:
            return values
        if not values:
            raise Unsupported("an empty value list for nargs > 1")
        if not self.base.nargs_check:
            raise Unsupported("this era does not check the number of values")
        k = len(values)
        if self.base.nargs_message == "argument":
            word = "was" if k == 1 else "were"
            raise _LibFail("usage", f"Argument {p.name!r} takes {p.nargs} values but {k} {word} given.", p.name)
        msg = (f"Takes {p.nargs} values but 1 was given." if k == 1 else
               f"Takes {p.nargs} values but {k} were given.")
        raise _LibFail("bad_parameter", msg, p.name)

    def _resolve(self, p: ParamSpec, occ: list[Any], inv: Invocation) -> tuple[str, Any]:
        rp = [o for o in self.f.ops if o.op == "resolve_precedence" and o.param == p.name]
        if rp:
            order = list(rp[0].order)
        else:
            reads = [o.source for o in self.f.ops if o.op == "read_source" and o.param == p.name]
            order = [s for s in STANDARD_ORDER if s in reads] if reads else list(STANDARD_ORDER)
        if "default" not in order:
            order.append("default")
        for source in order:
            if source in ("config", "default") and p.attrs.get("prompt"):
                # Phase 2: no value from the command line or the environment: ask. A default-map value either
                # skips the prompt or is the prompt's offered default (era rule prompt_config)
                has, raw = self._raw(p, "config", occ, inv)
                if has and self.base.prompt_config == "skip":
                    return "config", raw
                return self._prompt(p, inv, raw if has else UNSET)
            has, raw = self._raw(p, source, occ, inv)
            if has:
                return source, raw
        raise AssertionError("default always has data")  # pragma: no cover

    def prompt_text(self, p: ParamSpec, inv: Invocation, mapped: Any = UNSET) -> str:
        """Phase 2: the prompt line before the answer."""
        attr = p.attrs.get("prompt")
        text = attr if isinstance(attr, str) else p.name.replace("_", " ").capitalize()
        if p.type == "Choice" and p.attrs.get("show_choices", True):
            text += f" ({', '.join(str(c) for c in p.type_args.get('choices', []))})"
        op = next((o for o in self.f.ops if o.op == "prompt" and o.param == p.name), None)
        rule = (op.show_default if op is not None and op.show_default else None) or self.base.prompt_show_default
        sd = p.attrs.get("show_default")
        d = inv.defaults.get(p.name, p.default) if mapped == UNSET else mapped
        d = None if d == UNSET else d
        shown: Any = d
        if rule == "string" and isinstance(sd, str):
            shown = f"({sd})"
        show = True if rule == "always" else (sd is not False)
        if shown is not None and show:
            text += f" [{render.text(shown)}]"
        return text + ": "

    def _prompt(self, p: ParamSpec, inv: Invocation, mapped: Any = UNSET) -> tuple[str, Any]:
        if p.multiple or p.kind != "option":
            raise Unsupported("prompts are modelled for single-value options only")
        if self._in >= len(inv.input):
            raise Unsupported(f"no input line left for the prompt of {p.name}")
        answer = inv.input[self._in]
        self._in += 1
        self._prompted.append(self.prompt_text(p, inv, mapped) + answer)
        if answer == "":
            d = inv.defaults.get(p.name, p.default) if mapped == UNSET else mapped
            if d == UNSET or d is None:
                raise Unsupported("an empty answer without a default re-prompts")
            return "prompt", d  # the library reports PROMPT for an accepted default too
        return "prompt", answer

    # per-param ops ---------------------------------------------------------------------------

    def _builtin(self, p: ParamSpec, value: Any) -> Any:
        if p.kind == "flag" and not self._is_bool_flag(p) and type(p.flag_value) in (str, int, float)                 and self.base.flag_type_from_value:
            # Phase 1: a non-boolean flag's type is inferred from its flag_value (declaration-time derivation);
            # every value it receives is converted through that type, e.g. default_map True -> 'True'
            t = type(p.flag_value)
            if value is None or isinstance(value, t) and not isinstance(value, bool):
                return value
            try:
                return t(value)
            except ValueError as exc:
                raise Unsupported(f"{value!r} for a {t.__name__} flag") from exc
        if value is None or not isinstance(value, str):
            return value
        if p.type == "int":
            try:
                return int(value.strip())
            except ValueError as exc:
                raise Unsupported(f"invalid int {value!r} (builtin type errors are outside the IR)") from exc
        if p.type == "float":
            try:
                return float(value.strip())
            except ValueError as exc:
                raise Unsupported(f"invalid float {value!r}") from exc
        if p.type == "bool":
            b = to_bool(value)
            if b is None:
                raise Unsupported(f"invalid bool {value!r}")
            return b
        return value

    def _parse_one(self, op: Any, p: ParamSpec, text: Any) -> Any:
        g = op.grammar
        fail = {"raw.repr": repr(text), "raw.str": str(text), "param.opts": opts_text(p)}
        if g.kind == "number_with_units":
            if isinstance(text, Seconds):
                return text
            if not isinstance(text, str):
                raise _Fail(op, fail, p.name)
            n = self._number_with_units(g, text)
            if n is None:
                raise _Fail(op, fail, p.name)
            return Seconds(n) if g.result == "timedelta" else n
        if g.kind == "value_map":  # v1.9 E5
            return value_map(g, text, lambda: _Fail(op, fail, p.name))
        if g.kind == "key_value":
            if isinstance(text, tuple):
                return text
            s = text.strip() if g.strip else text
            key, sep, value = s.partition(g.separator)
            if not sep or re.fullmatch(g.key_pattern, key) is None:
                raise _Fail(op, fail, p.name)
            return (key, value)
        raise AssertionError(g.kind)  # list_with_separator is handled by the caller

    @staticmethod
    def _number_with_units(g: Any, text: str) -> int | None:
        s = text.strip() if g.strip else text
        if not s:
            return None

        def is_digit(ch: str) -> bool:
            return "0" <= ch <= "9" if g.ascii_digits_only else ch.isdigit()

        def number(digits: str) -> int | None:
            d = digits.lstrip("0") or "0"
            if len(d) > _MAX_DIGITS:
                return None
            return int(d)

        total: int | None
        if g.bare_number_unit is not None and all(is_digit(c) for c in s):
            size = dict(g.units)[g.bare_number_unit]
            n = number(s)
            total = None if n is None else n * size
        else:
            syms = [u for u, _ in g.units]
            sizes = dict(g.units)
            total, i, last = 0, 0, -1
            seen: set[int] = set()
            while i < len(s):
                j = i
                while j < len(s) and is_digit(s[j]):
                    j += 1
                if j == i or j >= len(s):
                    return None
                match = None
                for k, sym in sorted(enumerate(syms), key=lambda e: -len(e[1])):
                    cand = s[j:j + len(sym)]
                    if cand == sym or (not g.case_sensitive and cand.lower() == sym.lower()):
                        match = (k, sym)
                        break
                if match is None:
                    return None
                k, sym = match
                if g.descending and k <= last:
                    return None
                if g.each_once and k in seen:
                    return None
                seen.add(k)
                last = k
                n = number(s[i:j])
                if n is None:
                    return None
                total += n * sizes[sym]
                i = j + len(sym)
        if total is None or (g.max_total is not None and total > g.max_total):
            return None
        return total

    def _transform(self, op: Any, value: Any) -> Any:
        fn = op.fn
        if self.f.param(op.param).multiple and isinstance(value, tuple):
            return tuple(self._transform(op, v) for v in value)
        if fn.kind == "lower":
            return value.lower() if isinstance(value, str) else value
        if fn.kind == "strip":
            return value.strip() if isinstance(value, str) else value
        if isinstance(value, int) and not isinstance(value, bool):
            if fn.min is not None and value < fn.min:
                return fn.min
            if fn.max is not None and value > fn.max:
                return fn.max
        return value

    def _measure(self, value: Any) -> Any:
        return value.seconds if isinstance(value, Seconds) else value

    def _compact_for(self, p: ParamSpec, n: int) -> str:
        g = next((o.grammar for o in self.f.ops if o.op == "parse" and o.param == p.name
                  and o.grammar.kind == "number_with_units"), None)
        return compact(n, g.units) if g is not None else str(n)

    def _timedelta_valued(self, p: ParamSpec) -> bool:
        return any(o.op == "parse" and o.param == p.name and o.grammar.kind == "number_with_units"
                   and o.grammar.result == "timedelta" for o in self.f.ops)

    def _validate_one(self, op: Any, p: ParamSpec, value: Any, raw: Any) -> None:
        pr = op.predicate
        # field values come from the shared rendering table (repoforge.ir.render; Stage 2.3)
        base = {"param.opts": opts_text(p), "raw.repr": repr(raw), "raw.str": render.text(raw),
                "value.str": render.text(value)}
        if pr.kind == "range":
            v = self._measure(value)
            if isinstance(v, str) and p.type in ("int", "float") and not any(
                    o.op == "parse" and o.param == p.name for o in self.f.ops):
                # Phase 3 (P3-D13): the library checks a number after converting it by the parameter's type
                v = self._builtin(p, v)
                base["value.str"] = render.text(v)
            if not isinstance(v, int):
                return
            td = self._timedelta_valued(p)
            base["value.compact"] = self._compact_for(p, v)
            if pr.min is not None and (v < pr.min if pr.min_inclusive else v <= pr.min):
                raise _Fail(op, {**base, "bound": render.bound_text(pr.min, td),
                                 "bound.compact": self._compact_for(p, pr.min),
                                 "limit": render.bound_text(pr.min, td)}, p.name)
            if pr.max is not None and (v > pr.max if pr.max_inclusive else v >= pr.max):
                raise _Fail(op, {**base, "bound": render.bound_text(pr.max, td),
                                 "bound.compact": self._compact_for(p, pr.max),
                                 "limit": render.bound_text(pr.max, td)}, p.name)
        elif pr.kind == "one_of":
            ok = value in pr.values if pr.case_sensitive else str(value).lower() in {x.lower() for x in pr.values}
            if not ok:
                raise _Fail(op, {**base, "choices": ", ".join(pr.values),
                                 "choices.repr": ", ".join(repr(x) for x in pr.values)}, p.name)
        elif pr.kind == "regex":
            if re.fullmatch(pr.pattern, str(value)) is None:
                raise _Fail(op, base, p.name)
        elif pr.kind == "suffix":  # v1.9 E6: ASCII case folding unless case-sensitive (as the Lean model)
            if not isinstance(value, str):
                raise Unsupported("a suffix check of a value that is not text")
            if not suffix_ok(pr, value):
                raise _Fail(op, {**base, "choices": ", ".join(pr.values),
                                 "choices.repr": ", ".join(repr(x) for x in pr.values)}, p.name)
        elif pr.kind == "length":
            n = len(value)
            base["count"] = str(n)
            if pr.min is not None and (n < pr.min if pr.min_inclusive else n <= pr.min):
                raise _Fail(op, {**base, "limit": str(pr.min), "bound": str(pr.min)}, p.name)
            if pr.max is not None and (n > pr.max if pr.max_inclusive else n >= pr.max):
                raise _Fail(op, {**base, "limit": str(pr.max), "bound": str(pr.max)}, p.name)

    def _default_extend(self, p: ParamSpec, source: str, raw: Any, occ: list[Any], inv: Invocation) -> Any:
        """v1.9 E3: a repeatable option's declared default is the starting value of values given elsewhere."""
        op = next((o for o in self.f.ops if o.op == "default_rule" and o.param == p.name), None)
        if op is None or (source == "default" and not op.from_default):
            return raw
        _, default = self._raw(p, "default", occ, inv)
        if not isinstance(raw, (list, tuple)) or not isinstance(default, (list, tuple)):
            raise Unsupported("default_rule extend of a value that is not a list")
        given = tuple(raw)
        return tuple(default) + given if op.position == "first" else given + tuple(default)

    def _process(self, p: ParamSpec, source: str, raw: Any) -> Any:
        value = raw
        raws = raw
        for oid in self.order:  # Phase 1: required runs before anything else and even on a missing value
            op = self.f.op(oid)
            if op.op == "validate" and op.param == p.name and op.predicate.kind == "required" \
                    and source == "default" and (value is None or value == ()):
                raise _Fail(op, {"param.opts": opts_text(p), "envvar": str(p.envvar)}, p.name)
        for oid in self.order:
            op = self.f.op(oid)
            if getattr(op, "param", None) != p.name or op.op in ("read_source", "resolve_precedence",
                                                                 "record_state", "activate"):
                continue
            if op.op == "accumulate":
                if op.max_count is not None and source in op.count_sources:
                    n = value if p.count else len(value or ())
                    if n > op.max_count if op.inclusive else n >= op.max_count:
                        raise _Fail(op, {"param.opts": opts_text(p), "count": str(n), "limit": str(op.max_count)},
                                    p.name)
                continue
            if value is None:
                continue
            if op.op == "parse":
                g = op.grammar
                if g.kind == "list_with_separator":
                    if source in g.sources and isinstance(value, str):
                        items = value.split(g.separator)
                        if g.strip_items:
                            items = [x.strip() for x in items]
                        if g.drop_empty:
                            items = [x for x in items if x]
                        value = raws = tuple(items)
                    continue
                if p.multiple and isinstance(value, tuple):
                    raws = value
                    value = tuple(self._parse_one(op, p, v) for v in value)
                else:
                    raws = value
                    value = self._parse_one(op, p, value)
            elif op.op == "transform":
                value = self._transform(op, value)
            elif op.op == "validate":
                if op.predicate.kind == "required":
                    continue
                if op.predicate.kind == "length" and op.predicate.applies_to == "items":
                    if op.predicate.skip_when_default and source == "default":
                        continue
                    self._validate_one(op, p, value, raws)
                elif p.multiple and isinstance(value, tuple):
                    rs = raws if isinstance(raws, tuple) and len(raws) == len(value) else value
                    for v, r in zip(value, rs):
                        self._validate_one(op, p, v, r)
                else:
                    self._validate_one(op, p, value, raws)
        if not any(o.op == "parse" and o.param == p.name and o.grammar.kind != "list_with_separator"
                   for o in self.f.ops):
            value = self._builtin(p, value) if not (p.multiple or p.nargs != 1) else (
                tuple(self._builtin(p, v) for v in value) if isinstance(value, tuple) else value)
        for ext, _o, a in self.ext.get(p.name, ()):  # Phase 2 Stage 7: the extension's value domain
            value = ext.convert(self, p, source, value, a)
        return value

    # cross-param ops -------------------------------------------------------------------------

    def _checks(self, sources: dict[str, str], processed: list[str]) -> None:
        violations: list[tuple[tuple[int, ...], int, Any, dict[str, str]]] = []
        pos = {name: n for n, name in enumerate(processed)}
        for op in self.f.ops:
            if op.op == "conflict":
                names = sorted(op.params, key=self.decl_index.__getitem__)
                explicit = [n for n in names if sources[n] in op.explicit_sources]
                pairs = [(a, b) for i, a in enumerate(explicit) for b in explicit[i + 1:]]
                if not op.symmetric:
                    a, b = op.params[0], op.params[1]
                    pairs = [(x, y) for x, y in pairs if {x, y} == {a, b} and pos[b] < pos[a]]
                for a, b in pairs:
                    violations.append(((self.decl_index[a], self.decl_index[b]), self.op_index[op.id], op,
                                       {"first.opts": opts_text(self.f.param(a)),
                                        "second.opts": opts_text(self.f.param(b))}))
            elif op.op == "require_together":
                names = sorted(op.params, key=self.decl_index.__getitem__)
                given = [n for n in names if sources[n] in op.explicit_sources]
                missing = [n for n in names if n not in given]
                if given and missing:
                    key = tuple(sorted((self.decl_index[given[0]], self.decl_index[missing[0]])))
                    violations.append((key, self.op_index[op.id], op,
                                       {"first.opts": opts_text(self.f.param(names[0])),
                                        "given.opts": opts_text(self.f.param(given[0])),
                                        "missing.opts": opts_text(self.f.param(missing[0]))}))
        if violations:
            _, _, op, fields = min(violations, key=lambda v: (v[0], v[1]))
            raise _Fail(op, fields, None)

    # entry point -----------------------------------------------------------------------------

    def _error(self, fail: _Fail) -> ErrorOutcome:
        fe = self.f.op(fail.op.on_error)
        values = {alias: fail.fields[key] for alias, key in fe.fields.items()}
        p = self.f.param(fail.param) if fail.param else None
        for alias, cf in fe.conditional.items():  # Phase 1: conditional fields
            ok = p is not None and all(
                bool(p.attrs.get(w.attr) if w.attr in p.attrs else getattr(p, w.attr, None)) == w.truthy
                for w in cf.when)
            values[alias] = cf.template.format(**fail.fields) if ok else ""
        return ErrorOutcome(error_class=fe.error_class, message=fe.template.format(**values),
                            exit_code=fe.exit_code, op_id=fail.op.id, param=fail.param,
                            fields=tuple(sorted((k, str(v)) for k, v in fail.fields.items())))

    _RANK = {"cli": 0, "env": 1, "config": 2, "default": 3}

    def _arbitrate(self, op: Any, slot: tuple | None, cand: tuple) -> tuple:
        """merge: does ``cand`` = (value, source, explicit, name) take the destination from ``slot``?"""
        if slot is None:
            return cand
        _, s_old, e_old, n_old = slot
        _, s_new, e_new, n_new = cand
        if op.by_source and self._RANK[s_new] != self._RANK[s_old]:
            return cand if self._RANK[s_new] < self._RANK[s_old] else slot
        if op.policy == "first-wins":
            return slot
        if op.policy == "explicit-over-default" and s_new == s_old == "default" and e_old and not e_new:
            return slot
        if op.policy == "error" and s_old in ("cli", "env") and s_new in ("cli", "env"):
            a, b = sorted((n_old, n_new), key=self.decl_index.__getitem__)
            raise _Fail(op, {"first.opts": opts_text(self.f.param(a)), "second.opts": opts_text(self.f.param(b))},
                        None)
        return cand

    def _eager_exit(self, first_seen: list[str]) -> ExitOutcome | None:
        """Phase 2: eager parameters given on the command line run first, in invocation order (the implicit help
        option last among them under the era rule "after-eager"); the first one ends the run."""
        eager = [n for n in first_seen if n == HELP or self.f.param(n).kind in ("help", "exit")]
        op = next((o for o in self.f.ops if o.op == "help_option"), None)
        order = (op.eager_order if op is not None and op.eager_order else None) or self.base.help_eager_order
        if order == "after-eager" and HELP in eager:
            eager = [n for n in eager if n != HELP] + [HELP]
        if not eager:
            return None
        n = eager[0]
        if n == HELP:
            return ExitOutcome(kind="help", text=op.help if op is not None else "Show this message and exit.",
                               param=HELP)
        p = self.f.param(n)
        if p.kind == "exit":
            return ExitOutcome(kind="message", text=p.exit_message or "", param=n)
        return ExitOutcome(kind="help", text=str(p.attrs.get("help", "Show this message and exit.")), param=n)

    def run(self, inv: Invocation) -> Outcome:
        self._in, self._prompted = 0, []
        seq: list[tuple[str, Any]] = []
        occ, first_seen = tokenize(self.f, tuple(inv.argv), seq)
        ex = self._eager_exit(first_seen)
        if ex is not None:
            return Outcome(values=None, sources=None, error=None, exit=ex)
        first_seen = [n for n in first_seen if n != HELP]
        for q in self.f.command.params:  # Phase 1: invocations outside the invocation model
            if q.attrs.get("deprecated") and occ[q.name]:
                raise Unsupported(f"deprecated {q.name} given: its warning output is outside the invocation model")
            if q.kind == "argument" and not occ[q.name] and not q.has_default and q.attrs.get(
                    "required", q.nargs != -1):  # Phase 3: a variadic argument is optional unless declared required
                raise Unsupported(f"required argument {q.name} missing: the library's own usage error")
        params = [p for p in self.f.command.params if p.kind not in ("help", "exit")]  # Phase 2: never exposed
        merges = {o.dest: o for o in self.f.ops if o.op == "merge"}
        # Phase 1: members of a shared destination see the pooled, activated occurrences of the whole group
        self._pooled = {}
        for op in merges.values():
            pooled = []
            for name, v in seq:
                if name in op.params:
                    q = self.f.param(name)
                    pooled.append(self._activation(q, inv, v) if q.kind == "flag" else v)
            for name in op.params:
                self._pooled[name] = pooled
        processed = first_seen + [p.name for p in params if p.name not in first_seen]
        values: dict[str, Any] = {}
        sources: dict[str, str] = {}
        slots: dict[str, tuple] = {}
        try:
            for name in processed:
                p = self.f.param(name)
                source, raw = self._resolve(p, occ[name], inv)
                raw = self._default_extend(p, source, raw, occ[name], inv)  # v1.9 E3
                sources[name] = source
                values[name] = self._process(p, source, raw)
                if p.key in merges:
                    explicit = p.has_default or p.name in inv.defaults
                    slots[p.key] = self._arbitrate(merges[p.key], slots.get(p.key),
                                                   (values[name], source, explicit, name))
            self._checks(sources, processed)
        except _Fail as fail:
            return Outcome(values=None, sources=None, error=self._error(fail), prompts=tuple(self._prompted))
        except _LibFail as lf:  # Phase 3: an error the library raises itself
            return Outcome(values=None, sources=None, prompts=tuple(self._prompted), error=ErrorOutcome(
                error_class=lf.error_class, message=lf.message, exit_code=2, op_id="<library>", param=lf.param))
        out_v: dict[str, Any] = {}
        out_s: dict[str, str] = {}
        for p in params:
            if p.key in out_v:
                continue
            if p.key in slots:
                out_v[p.key], out_s[p.key] = slots[p.key][0], slots[p.key][1]
            else:
                out_v[p.key], out_s[p.key] = values[p.name], sources[p.name]
        return Outcome(values=out_v, sources=out_s, error=None, prompts=tuple(self._prompted))


def run(feature: Feature, inv: Invocation) -> Outcome:
    return Interpreter(feature).run(inv)


# --- v1.9 E5: value_map grammar ---------------------------------------------------------------------------------


def suffix_ok(pr: Any, text: str) -> bool:
    """v1.9 E6: whether ``text`` passes a suffix predicate."""
    fold = (lambda x: x) if pr.case_sensitive else ascii_lower
    t = fold(text)
    if pr.dotless_ok and "." not in text:
        return True
    if pr.anywhere:
        return any(fold(v) in t for v in pr.values)
    return any(t.endswith(fold(v)) for v in pr.values)


def ascii_lower(text: str) -> str:
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in text)


def value_map(g: Any, value: Any, fail: Any) -> int:
    """The number a table name stands for. A number that is one of the table's values passes through; any other
    value, and a name outside the table, fails (``on_miss: first``: a miss becomes the first value)."""
    values = [v for _, v in g.entries]
    if isinstance(value, int) and not isinstance(value, bool):
        if value in values:
            return value
        raise fail()
    if not isinstance(value, str):
        raise fail()
    key = value if g.case_sensitive else ascii_lower(value)
    for name, number in g.entries:
        if name == key:
            return number
    if g.on_miss == "first":
        return values[0]
    raise fail()


# --- v1.9 E1: config_lookup -------------------------------------------------------------------------------------


def lookup_path(config: Mapping[str, Any], path: tuple[str, ...]) -> tuple[bool, Any]:
    """(present, value) of a key path in nested mappings: present when every prefix is a mapping holding the next
    key. A value on the way that is not a mapping makes it absent (never an error)."""
    node: Any = config
    for key in path:
        if not isinstance(node, Mapping) or key not in node:
            return False, None
        node = node[key]
    return True, node


def config_paths(op: Any, p: ParamSpec) -> list[tuple[str, ...]]:
    """The key paths a config_lookup reads, in order (before the parameter's own key). An unsplit path is one flat
    key (the dotted text)."""
    own = [tuple(op.path) if op.split_path else (".".join(op.path),)] if op.path else []
    sec = [(op.section, p.key)] if op.section is not None else []
    return own + sec if op.order == "path-first" else sec + own


def own_entry_first(feature: Feature, p: ParamSpec) -> bool:
    op = next((o for o in feature.ops if o.op == "config_lookup" and o.param == p.name), None)
    return op is not None and op.own_entry == "first"


def config_lookup(feature: Feature, p: ParamSpec, config: Mapping[str, Any]) -> tuple[Any, tuple[str, ...]] | None:
    """(value, the path it came from) for the first present path of ``p``'s config_lookup, else None."""
    op = next((o for o in feature.ops if o.op == "config_lookup" and o.param == p.name), None)
    if op is None:
        return None
    for path in config_paths(op, p):
        present, value = lookup_path(config, path)
        if present:
            return value, path
    return None


def scalar_config(value: Any) -> Any:
    """A configuration value is a scalar: a mapping, a list or a callable is outside the invocation model."""
    if isinstance(value, (Mapping, list, tuple)) or callable(value):
        raise Unsupported(f"configuration value {value!r} is not a scalar")
    return value


@dataclass(frozen=True)
class DeclOutcome:
    """Phase 1 declaration phase: constructing an option with ``attrs`` succeeds, or raises this error."""

    error_class: str | None  # TypeError | ValueError | None (ok)
    message: str | None
    op_id: str | None


def _holds(t: Any, attrs: Mapping[str, Any]) -> bool:
    v = attrs.get(t.attr)
    if t.lt is not None:
        return isinstance(v, (int, float)) and not isinstance(v, bool) and v < t.lt
    if t.gt_attr is not None:
        w = attrs.get(t.gt_attr)
        return all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (v, w)) and v > w
    return v == t.is_ and type(v) is type(t.is_) if isinstance(t.is_, bool) else v == t.is_


def _decls_hit(rule: str, decls: tuple[str, ...]) -> str:
    """Phase 3: the option string a decls_rule objects to ('' when it holds for none)."""
    if rule == "bare-name":
        return decls[0] if decls and not any(d.startswith(("-", "/")) for d in decls) else ""
    if rule == "same-flag":
        for d in decls:
            sep = ";" if d[:1] == "/" else "/"
            if sep in d:
                first, second = d.split(sep, 1)
                if first.rstrip() and first.rstrip() == second.lstrip():
                    return d
        return ""
    raise ValueError(rule)


def declare(feature: Feature, decls: tuple[str, ...], attrs: Mapping[str, Any]) -> DeclOutcome:
    """The first declare_check (in op order) whose tests all hold wins; otherwise the declaration is ok."""
    for o in feature.ops:
        if o.op != "declare_check":
            continue
        full = {**o.defaults, **attrs}
        hit = _decls_hit(o.decls_rule, decls) if o.decls_rule else ""
        if (o.decls_rule is None or hit) and all(_holds(t, full) for t in o.when):
            values = {"name": decls[0] if decls else "", "decl": hit, "decl_repr": repr(hit),
                      **{f"attr_{k}": v for k, v in full.items()}}
            return DeclOutcome(error_class=o.error_class, message=o.template.format(**values), op_id=o.id)
    return DeclOutcome(error_class=None, message=None, op_id=None)
