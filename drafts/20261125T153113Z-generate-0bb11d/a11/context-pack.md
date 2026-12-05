# Context pack (8675 tokens estimated)

## API facts

Importable from `click` (top level): Abort, Argument, BOOL, BadArgumentUsage, BadOptionUsage, BadParameter, Choice, ClickException, Command, CommandCollection, Context, DateTime, FLOAT, File, FileError, FloatRange, Group, HelpFormatter, INT, IntRange, MissingParameter, NoSuchCommand, NoSuchOption, Option, ParamType, Parameter, ParameterSource, Path, STRING, Tuple, UNPROCESSED, UUID, UsageError, argument, clear, command, confirm, confirmation_option, custom_version_option, echo, echo_via_pager, edit, format_filename, get_app_dir, get_current_context, get_pager_file, getchar, group, help_option, launch, make_pass_decorator, open_file, option, pass_context, pass_obj, password_option, pause, progressbar, prompt, secho, style, unstyle, version_option, wrap_text.
Importable from `click.core`: Argument, Command, CommandCollection, Context, F, Group, Option, Parameter, ParameterSource, V, augment_usage_errors, batch, iter_params_for_processing.
Importable from `click.parser`: V.
NOT importable from `click` top level: F (use click.core.F), V (use click.core.V), augment_usage_errors (use click.core.augment_usage_errors), batch (use click.core.batch), iter_params_for_processing (use click.core.iter_params_for_processing), V (use click.parser.V).
Never use names that are not listed here unless the task itself adds them.

## API

## click.core (src/click/core.py)
class click.ParameterSource(enum.IntEnum)
class click.Context()
    def __init__(self, command: Command, parent: Context | None=None, info_name: str | None=None, obj: t.Any | None=None, auto_envvar_prefix: str | None=None, default_map: cabc.MutableMapping[str, t.Any] | None=None, terminal_width: int | None=None, max_content_width: int | None=None, resilient_parsing: bool=False, allow_extra_args: bool | None=None, allow_interspersed_args: bool | None=None, ignore_unknown_options: bool | None=None, help_option_names: list[str] | None=None, token_normalize_func: t.Callable[[str], str] | None=None, color: bool | None=None, show_default: bool | None=None) -> None
    def protected_args(self) -> list[str]
    def to_info_dict(self) -> dict[str, t.Any]
    def scope(self, cleanup: bool=True) -> cabc.Generator[Context]
    def meta(self) -> dict[str, t.Any]
    def make_formatter(self) -> HelpFormatter
    def with_resource(self, context_manager: AbstractContextManager[V]) -> V
    def call_on_close(self, f: t.Callable[..., t.Any]) -> t.Callable[..., t.Any]
    def close(self) -> None
    def command_path(self) -> str
    def find_root(self) -> Context
    def find_object(self, object_type: type[V]) -> V | None
    def ensure_object(self, object_type: type[V]) -> V
    def lookup_default(self, name: str, call: bool=True) -> t.Any | None
    def fail(self, message: str) -> t.NoReturn
    def abort(self) -> t.NoReturn
    def exit(self, code: int=0) -> t.NoReturn
    def get_usage(self) -> str
    def get_help(self) -> str
    def invoke(self, callback: Command | t.Callable[..., V], /, *args: t.Any, **kwargs: t.Any) -> t.Any | V
    def forward(self, cmd: Command, /, *args: t.Any, **kwargs: t.Any) -> t.Any
    def set_parameter_source(self, name: str, source: ParameterSource) -> None
    def get_parameter_source(self, name: str) -> ParameterSource | None
class click.Command()
    def __init__(self, name: str | None, context_settings: cabc.MutableMapping[str, t.Any] | None=None, callback: t.Callable[..., t.Any] | None=None, params: list[Parameter] | None=None, help: str | None=None, epilog: str | None=None, short_help: str | None=None, options_metavar: str | None='[OPTIONS]', add_help_option: bool=True, no_args_is_help: bool=False, hidden: bool=False, deprecated: bool | str=False) -> None
    def to_info_dict(self, ctx: Context) -> dict[str, t.Any]
    def get_usage(self, ctx: Context) -> str
    def get_params(self, ctx: Context) -> list[Parameter]
    def format_usage(self, ctx: Context, formatter: HelpFormatter) -> None
    def collect_usage_pieces(self, ctx: Context) -> list[str]
    def get_help_option_names(self, ctx: Context) -> list[str]
    def get_help_option(self, ctx: Context) -> Option | None
    def make_parser(self, ctx: Context) -> _OptionParser
    def get_help(self, ctx: Context) -> str
    def get_short_help_str(self, limit: int=45) -> str
    def format_help(self, ctx: Context, formatter: HelpFormatter) -> None
    def format_help_text(self, ctx: Context, formatter: HelpFormatter) -> None
    def format_options(self, ctx: Context, formatter: HelpFormatter) -> None
    def format_arguments(self, ctx: Context, formatter: HelpFormatter) -> None
    def format_epilog(self, ctx: Context, formatter: HelpFormatter) -> None
    def make_context(self, info_name: str | None, args: list[str], parent: Context | None=None, **extra: t.Any) -> Context
    def parse_args(self, ctx: Context, args: list[str]) -> list[str]
    def invoke(self, ctx: Context) -> t.Any
    def shell_complete(self, ctx: Context, incomplete: str) -> list[CompletionItem]
    def main(self, args: cabc.Sequence[str] | None=None, prog_name: str | None=None, complete_var: str | None=None, standalone_mode: bool=True, windows_expand_args: bool=True, **extra: t.Any) -> t.Any
class click.Group(Command)
    def __init__(self, name: str | None=None, commands: cabc.MutableMapping[str, Command] | cabc.Sequence[Command] | None=None, invoke_without_command: bool=False, no_args_is_help: bool | None=None, subcommand_metavar: str | None=None, chain: bool=False, result_callback: t.Callable[..., t.Any] | None=None, **kwargs: t.Any) -> None
    def to_info_dict(self, ctx: Context) -> dict[str, t.Any]
    def add_command(self, cmd: Command, name: str | None=None) -> None
    def command(self, *args: t.Any, **kwargs: t.Any) -> t.Callable[[t.Callable[..., t.Any]], Command] | Command
    def group(self, *args: t.Any, **kwargs: t.Any) -> t.Callable[[t.Callable[..., t.Any]], Group] | Group
    def result_callback(self, replace: bool=False) -> t.Callable[[F], F]
    def get_command(self, ctx: Context, cmd_name: str) -> Command | None
    def list_commands(self, ctx: Context) -> list[str]
    def collect_usage_pieces(self, ctx: Context) -> list[str]
    def format_options(self, ctx: Context, formatter: HelpFormatter) -> None
    def format_commands(self, ctx: Context, formatter: HelpFormatter) -> None
    def parse_args(self, ctx: Context, args: list[str]) -> list[str]
    def invoke(self, ctx: Context) -> t.Any
    def resolve_command(self, ctx: Context, args: list[str]) -> tuple[str | None, Command | None, list[str]]
    def shell_complete(self, ctx: Context, incomplete: str) -> list[CompletionItem]
class click.CommandCollection(Group)
    def __init__(self, name: str | None=None, sources: list[Group] | None=None, **kwargs: t.Any) -> None
    def add_source(self, group: Group) -> None
    def get_command(self, ctx: Context, cmd_name: str) -> Command | None
    def list_commands(self, ctx: Context) -> list[str]
class click.Parameter(ABC)
    def __init__(self, param_decls: cabc.Sequence[str] | None=None, type: types.ParamType[t.Any] | t.Any | None=None, required: bool=False, default: t.Any | t.Callable[[], t.Any] | None=UNSET, callback: t.Callable[[Context, Parameter, t.Any], t.Any] | None=None, nargs: int | None=None, multiple: bool=False, metavar: str | None=None, expose_value: bool=True, is_eager: bool=False, envvar: str | cabc.Sequence[str] | None=None, shell_complete: t.Callable[[Context, Parameter, str], list[CompletionItem] | list[str]] | None=None, deprecated: bool | str=False, help: str | None=None) -> None
    def to_info_dict(self) -> dict[str, t.Any]
    def human_readable_name(self) -> str
    def make_metavar(self, ctx: Context) -> str
    def get_default(self, ctx: Context, call: bool=True) -> t.Any | t.Callable[[], t.Any] | None
    def add_to_parser(self, parser: _OptionParser, ctx: Context) -> None
    def consume_value(self, ctx: Context, opts: cabc.Mapping[str, t.Any]) -> tuple[t.Any, ParameterSource]
    def type_cast_value(self, ctx: Context, value: t.Any) -> t.Any
    def value_is_missing(self, value: t.Any) -> bool
    def process_value(self, ctx: Context, value: t.Any) -> t.Any
    def resolve_envvar_value(self, ctx: Context) -> str | None
    def value_from_envvar(self, ctx: Context) -> str | cabc.Sequence[str] | None
    def handle_parse_result(self, ctx: Context, opts: cabc.Mapping[str, t.Any], args: list[str]) -> tuple[t.Any, list[str]]
    def get_help_record(self, ctx: Context) -> tuple[str, str] | None
    def get_usage_pieces(self, ctx: Context) -> list[str]
    def get_error_hint(self, ctx: Context | None) -> str
    def shell_complete(self, ctx: Context, incomplete: str) -> list[CompletionItem]
class click.Option(Parameter)
    def __init__(self, param_decls: cabc.Sequence[str] | None=None, show_default: bool | str | None=None, prompt: bool | str=False, confirmation_prompt: bool | str=False, prompt_required: bool=True, hide_input: bool=False, is_flag: bool | None=None, flag_value: t.Any=UNSET, multiple: bool=False, count: bool=False, allow_from_autoenv: bool=True, type: types.ParamType[t.Any] | t.Any | None=None, help: str | None=None, hidden: bool=False, show_choices: bool=True, show_envvar: bool=False, deprecated: bool | str=False, **attrs: t.Any) -> None
    def is_bool_flag(self) -> bool
    def flag_activation_value(self) -> t.Any
    def to_info_dict(self) -> dict[str, t.Any]
    def get_default(self, ctx: Context, call: bool=True) -> t.Any | t.Callable[[], t.Any] | None
    def get_error_hint(self, ctx: Context | None) -> str
    def add_to_parser(self, parser: _OptionParser, ctx: Context) -> None
    def get_help_spec(self, ctx: Context) -> str
    def get_help_record(self, ctx: Context) -> tuple[str, str] | None
    def get_help_extra(self, ctx: Context) -> types.OptionHelpExtra
    def prompt_for_value(self, ctx: Context) -> t.Any
    def resolve_envvar_value(self, ctx: Context) -> str | None
    def value_from_envvar(self, ctx: Context) -> t.Any
    def consume_value(self, ctx: Context, opts: cabc.Mapping[str, Parameter]) -> tuple[t.Any, ParameterSource]
    def process_value(self, ctx: Context, value: t.Any) -> t.Any
class click.Argument(Parameter)
    def __init__(self, param_decls: cabc.Sequence[str], required: bool | None=None, help: str | None=None, **attrs: t.Any) -> None
    def human_readable_name(self) -> str
    def make_metavar(self, ctx: Context) -> str
    def get_usage_pieces(self, ctx: Context) -> list[str]
    def get_help_record(self, ctx: Context) -> tuple[str, str]
    def get_error_hint(self, ctx: Context | None) -> str
    def add_to_parser(self, parser: _OptionParser, ctx: Context) -> None
def click.core.batch(iterable: cabc.Iterable[V], batch_size: int) -> list[tuple[V, ...]]
def click.core.augment_usage_errors(ctx: Context, param: Parameter | None=None) -> cabc.Generator[None]
def click.core.iter_params_for_processing(invocation_order: cabc.Sequence[Parameter], declaration_order: cabc.Sequence[Parameter]) -> list[Parameter]
## click.parser (src/click/parser.py)

## Anchors

### anchor src/click/core.py::CommandCollection (56 lines)
```python
class CommandCollection(Group):
    """A :class:`Group` that looks up subcommands on other groups. If a command
    is not found on this group, each registered source is checked in order.
    Parameters on a source are not added to this group, and a source's callback
    is not invoked when invoking its commands. In other words, this "flattens"
    commands in many groups into this one group.

    :param name: The name of the group command.
    :param sources: A list of :class:`Group` objects to look up commands from.
    :param kwargs: Other arguments passed to :class:`Group`.

    .. versionchanged:: 8.2
        This is a subclass of ``Group``. Commands are looked up first on this
        group, then each of its sources.
    """

    sources: list[Group]

    def __init__(
        self,
        name: str | None = None,
        sources: list[Group] | None = None,
        **kwargs: t.Any,
    ) -> None:
        super().__init__(name, **kwargs)
        #: The list of registered groups.
        self.sources = sources or []

    def add_source(self, group: Group) -> None:
        """Add a group as a source of commands."""
        self.sources.append(group)

    def get_command(self, ctx: Context, cmd_name: str) -> Command | None:
        rv = super().get_command(ctx, cmd_name)

        if rv is not None:
            return rv

        for source in self.sources:
            rv = source.get_command(ctx, cmd_name)

            if rv is not None:
                if self.chain:
                    _check_nested_chain(self, cmd_name, rv)

                return rv

        return None

    def list_commands(self, ctx: Context) -> list[str]:
        rv: set[str] = set(super().list_commands(ctx))

        for source in self.sources:
            rv.update(source.list_commands(ctx))

        return sorted(rv)
```

### anchor src/click/core.py::Argument (104 lines)
```python
class Argument(Parameter):
    """Arguments are positional parameters to a command.  They generally
    provide fewer features than options but can have infinite ``nargs``
    and are required by default.

    All parameters are passed onwards to the constructor of :class:`Parameter`.

    :param help: the help string.

    .. versionchanged:: 8.5.0
        Added the ``help`` parameter.
    """

    param_type_name = "argument"

    def __init__(
        self,
        param_decls: cabc.Sequence[str],
        required: bool | None = None,
        help: str | None = None,
        **attrs: t.Any,
    ) -> None:
        # Auto-detect the requirement status of the argument if not explicitly set.
        if required is None:
            # The argument gets automatically required if it has no explicit default
            # value set and is setup to match at least one value.
            if attrs.get("default", UNSET) is UNSET:
                required = attrs.get("nargs", 1) > 0
            # If the argument has a default value, it is not required.
            else:
                required = False

        if "multiple" in attrs:
            raise TypeError("__init__() got an unexpected keyword argument 'multiple'.")

        super().__init__(param_decls, required=required, help=help, **attrs)

    @property
    def human_readable_name(self) -> str:
        if self.metavar is not None:
            return self.metavar
        return self.name.upper()

    def make_metavar(self, ctx: Context) -> str:
        if self.metavar is not None:
            return self.metavar
        var = self.type.get_metavar(param=self, ctx=ctx)
        if not var:
            var = self.name.upper()
        # Types like ``Choice`` and ``DateTime`` already surround their metavar
        # with square brackets to enumerate the allowed values. Reuse those
        # outer brackets as the optional-argument indicator instead of wrapping
        # the metavar in a second pair, which would produce ``[[a|b|c]]``.
        already_bracketed = var.startswith("[") and var.endswith("]")
        if self.deprecated:
            var += "!"
        if not self.required and not already_bracketed:
            var = f"[{var}]"
        if self.nargs != 1:
            var += "..."
        return var

    def _parse_decls(
        self, decls: cabc.Sequence[str], expose_value: bool
    ) -> tuple[str, list[str], list[str]]:
        if not decls:
            if not expose_value:
                return "", [], []
            raise TypeError("Argument is marked as exposed, but does not have a name.")
        if len(decls) == 1:
            name = arg = decls[0]
            name = name.replace("-", "_").lower()
        else:
            raise TypeError(
                _(
                    "Arguments take exactly one parameter declaration, got"
                    " {length}: {decls}."
                ).format(length=len(decls), decls=decls)
            )
        return name, [arg], []

    def get_usage_pieces(self, ctx: Context) -> list[str]:
        return [self.make_metavar(ctx)]

    def get_help_record(self, ctx: Context) -> tuple[str, str]:
        """Returns the argument's help row: its metavar and its help text.

        Unlike :meth:`Option.get_help_record`, this never returns ``None``. An
        argument cannot be hidden, so an undocumented one still gets a row, with
        an empty description.

        .. versionchanged:: 8.5.1
            Always returns a tuple. It used to return ``None`` when ``help`` was
            not set.
        """
        return self.make_metavar(ctx), self.help or ""

    def get_error_hint(self, ctx: Context | None) -> str:
        if ctx is not None:
            return f"'{self.make_metavar(ctx)}'"
        return f"'{self.human_readable_name}'"

    def add_to_parser(self, parser: _OptionParser, ctx: Context) -> None:
        parser.add_argument(dest=self.name, nargs=self.nargs, obj=self)
```

### anchor src/click/core.py::ParameterSource (37 lines)
```python
class ParameterSource(enum.IntEnum):
    """This is an :class:`~enum.IntEnum` that indicates the source of a
    parameter's value.

    Use :meth:`click.Context.get_parameter_source` to get the
    source for a parameter by name.

    Members are ordered from most explicit to least explicit source.
    This allows comparison to check if a value was explicitly provided:

    .. code-block:: python

        source = ctx.get_parameter_source("port")
        if source < click.ParameterSource.DEFAULT_MAP:
            ...  # value was explicitly set

    .. versionchanged:: 8.3.3
        Use :class:`~enum.IntEnum` and reorder members from most to
        least explicit. Supports comparison operators.

    .. versionchanged:: 8.0
        Use :class:`~enum.Enum` and drop the ``validate`` method.

    .. versionchanged:: 8.0
        Added the ``PROMPT`` value.
    """

    PROMPT = enum.auto()
    """Used a prompt to confirm a default or provide a value."""
    COMMANDLINE = enum.auto()
    """The value was provided by the command line args."""
    ENVIRONMENT = enum.auto()
    """The value was provided with an environment variable."""
    DEFAULT_MAP = enum.auto()
    """Used a default provided by :attr:`Context.default_map`."""
    DEFAULT = enum.auto()
    """Used the default specified by the parameter."""
```

### anchor src/click/core.py::Command.invoke (15 lines)
```python
    def invoke(self, ctx: Context) -> t.Any:
        """Given a context, this invokes the attached callback (if it exists)
        in the right way.
        """
        if self.deprecated:
            message = _(
                "DeprecationWarning: The command {name!r} is deprecated.{extra_message}"
            ).format(
                name=self.name,
                extra_message=_format_deprecated_suffix(self.deprecated),
            )
            echo(style(message, fg="red"), err=True)

        if self.callback is not None:
            return ctx.invoke(self.callback, **ctx.params)
```

### anchor src/click/core.py::Command.__init__ (43 lines)
```python
    def __init__(
        self,
        name: str | None,
        context_settings: cabc.MutableMapping[str, t.Any] | None = None,
        callback: t.Callable[..., t.Any] | None = None,
        params: list[Parameter] | None = None,
        help: str | None = None,
        epilog: str | None = None,
        short_help: str | None = None,
        options_metavar: str | None = "[OPTIONS]",
        add_help_option: bool = True,
        no_args_is_help: bool = False,
        hidden: bool = False,
        deprecated: bool | str = False,
    ) -> None:
        #: the name the command thinks it has.  Upon registering a command
        #: on a :class:`Group` the group will default the command name
        #: with this information.  You should instead use the
        #: :class:`Context`\'s :attr:`~Context.info_name` attribute.
        self.name = name

        if context_settings is None:
            context_settings = {}

        #: an optional dictionary with defaults passed to the context.
        self.context_settings = context_settings

        #: the callback to execute when the command fires.  This might be
        #: `None` in which case nothing happens.
        self.callback = callback
        #: the list of parameters for this command in the order they
        #: should show up in the help page and execute.  Eager parameters
        #: will automatically be handled before non eager ones.
        self.params = params or []
        self.help = help
        self.epilog = epilog
        self.options_metavar = options_metavar
        self.short_help = short_help
        self.add_help_option = add_help_option
        self._help_option = None
        self.no_args_is_help = no_args_is_help
        self.hidden = hidden
        self.deprecated = deprecated
```
