# Context pack (4794 tokens estimated)

## API facts

Importable from `click` (top level): Abort, Argument, BOOL, BadArgumentUsage, BadOptionUsage, BadParameter, Choice, ClickException, Command, CommandCollection, Context, DateTime, FLOAT, File, FileError, FloatRange, Group, HelpFormatter, INT, IntRange, MissingParameter, NoSuchCommand, NoSuchOption, Option, ParamType, Parameter, ParameterSource, Path, STRING, Tuple, UNPROCESSED, UUID, UsageError, argument, clear, command, confirm, confirmation_option, custom_version_option, echo, echo_via_pager, edit, format_filename, get_app_dir, get_current_context, get_pager_file, getchar, group, help_option, launch, make_pass_decorator, open_file, option, pass_context, pass_obj, password_option, pause, progressbar, prompt, secho, style, unstyle, version_option, wrap_text.
Importable from `click.exceptions`: Abort, BadArgumentUsage, BadOptionUsage, BadParameter, ClickException, Exit, FileError, MissingParameter, NoArgsIsHelpError, NoSuchCommand, NoSuchOption, UsageError.
NOT importable from `click` top level: Exit (use click.exceptions.Exit), NoArgsIsHelpError (use click.exceptions.NoArgsIsHelpError).
Never use names that are not listed here unless the task itself adds them.

## API

## click.exceptions (src/click/exceptions.py)
class click.ClickException(Exception)
    def __init__(self, message: str) -> None
    def format_message(self) -> str
    def show(self, file: t.IO[t.Any] | None=None) -> None
class click.UsageError(ClickException)
    def __init__(self, message: str, ctx: Context | None=None) -> None
    def show(self, file: t.IO[t.Any] | None=None) -> None
class click.BadParameter(UsageError)
    def __init__(self, message: str, ctx: Context | None=None, param: Parameter | None=None, param_hint: cabc.Sequence[str] | str | None=None) -> None
    def format_message(self) -> str
class click.MissingParameter(BadParameter)
    def __init__(self, message: str | None=None, ctx: Context | None=None, param: Parameter | None=None, param_hint: cabc.Sequence[str] | str | None=None, param_type: str | None=None) -> None
    def format_message(self) -> str
class click.NoSuchOption(UsageError)
    def __init__(self, option_name: str, message: str | None=None, possibilities: cabc.Iterable[str] | None=None, ctx: Context | None=None) -> None
    def format_message(self) -> str
class click.NoSuchCommand(UsageError)
    def __init__(self, command_name: str, message: str | None=None, possibilities: cabc.Iterable[str] | None=None, ctx: Context | None=None) -> None
    def format_message(self) -> str
class click.BadOptionUsage(UsageError)
    def __init__(self, option_name: str, message: str, ctx: Context | None=None) -> None
class click.BadArgumentUsage(UsageError)
class click.exceptions.NoArgsIsHelpError(UsageError)
    def __init__(self, ctx: Context) -> None
    def show(self, file: t.IO[t.Any] | None=None) -> None
class click.FileError(ClickException)
    def __init__(self, filename: str, hint: str | None=None) -> None
    def format_message(self) -> str
class click.Abort(RuntimeError)
class click.exceptions.Exit(RuntimeError)
    def __init__(self, code: int=0) -> None

## Anchors

### anchor src/click/exceptions.py::BadParameter (43 lines)
```python
class BadParameter(UsageError):
    """An exception that formats out a standardized error message for a
    bad parameter.  This is useful when thrown from a callback or type as
    Click will attach contextual information to it (for instance, which
    parameter it is).

    .. versionadded:: 2.0

    :param param: the parameter object that caused this error.  This can
                  be left out, and Click will attach this info itself
                  if possible.
    :param param_hint: a string that shows up as parameter name.  This
                       can be used as alternative to `param` in cases
                       where custom validation should happen.  If it is
                       a string it's used as such, if it's a list then
                       each item is quoted and separated.
    """

    param: Parameter | None
    param_hint: cabc.Sequence[str] | str | None

    def __init__(
        self,
        message: str,
        ctx: Context | None = None,
        param: Parameter | None = None,
        param_hint: cabc.Sequence[str] | str | None = None,
    ) -> None:
        super().__init__(message, ctx)
        self.param = param
        self.param_hint = param_hint

    def format_message(self) -> str:
        if self.param_hint is not None:
            param_hint = self.param_hint
        elif self.param is not None:
            param_hint = self.param.get_error_hint(self.ctx)
        else:
            return _("Invalid value: {message}").format(message=self.message)

        return _("Invalid value for {param_hint}: {message}").format(
            param_hint=_join_param_hints(param_hint), message=self.message
        )
```

### anchor src/click/exceptions.py::FileError (18 lines)
```python
class FileError(ClickException):
    """Raised if a file cannot be opened."""

    ui_filename: t.Final[str]
    filename: t.Final[str]

    def __init__(self, filename: str, hint: str | None = None) -> None:
        if hint is None:
            hint = _("unknown error")

        super().__init__(hint)
        self.ui_filename = format_filename(filename)
        self.filename = filename

    def format_message(self) -> str:
        return _("Could not open file {filename!r}: {message}").format(
            filename=self.ui_filename, message=self.message
        )
```

### anchor src/click/exceptions.py::BadOptionUsage (17 lines)
```python
class BadOptionUsage(UsageError):
    """Raised if an option is generally supplied but the use of the option
    was incorrect.  This is for instance raised if the number of arguments
    for an option is not correct.

    .. versionadded:: 4.0

    :param option_name: the name of the option being used incorrectly.
    """

    option_name: t.Final[str]

    def __init__(
        self, option_name: str, message: str, ctx: Context | None = None
    ) -> None:
        super().__init__(message, ctx)
        self.option_name = option_name
```

### anchor src/click/exceptions.py::NoSuchCommand (34 lines)
```python
class NoSuchCommand(UsageError):
    """Raised if Click attempted to handle a command that does not exist.

    .. versionadded:: 8.4.0
    """

    command_name: t.Final[str]
    possibilities: t.Final[list[str] | None]

    def __init__(
        self,
        command_name: str,
        message: str | None = None,
        possibilities: cabc.Iterable[str] | None = None,
        ctx: Context | None = None,
    ) -> None:
        if message is None:
            message = _("No such command {name!r}.").format(name=command_name)

        super().__init__(message, ctx)
        self.command_name = command_name

        if possibilities:
            from difflib import get_close_matches

            possibilities_ = get_close_matches(command_name, possibilities)
        else:
            possibilities_ = None
        self.possibilities = possibilities_

    def format_message(self) -> str:
        if not self.possibilities:
            return self.message
        return f"{self.message} {_format_possibilities(self.possibilities)}"
```

### anchor src/click/exceptions.py::MissingParameter (71 lines)
```python
class MissingParameter(BadParameter):
    """Raised if click required an option or argument but it was not
    provided when invoking the script.

    .. versionadded:: 4.0

    :param param_type: a string that indicates the type of the parameter.
                       The default is to inherit the parameter type from
                       the given `param`.  Valid values are ``'parameter'``,
                       ``'option'`` or ``'argument'``.
    """

    param_type: t.Final[str | None]

    def __init__(
        self,
        message: str | None = None,
        ctx: Context | None = None,
        param: Parameter | None = None,
        param_hint: cabc.Sequence[str] | str | None = None,
        param_type: str | None = None,
    ) -> None:
        super().__init__(message or "", ctx, param, param_hint)
        self.param_type = param_type

    def format_message(self) -> str:
        if self.param_hint is not None:
            param_hint: cabc.Sequence[str] | str | None = self.param_hint
        elif self.param is not None:
            param_hint = self.param.get_error_hint(self.ctx)
        else:
            param_hint = None

        param_hint = _join_param_hints(param_hint)
        param_hint = f" {param_hint}" if param_hint else ""

        param_type = self.param_type
        if param_type is None and self.param is not None:
            param_type = self.param.param_type_name

        msg = self.message
        if self.param is not None:
            msg_extra = self.param.type.get_missing_message(
                param=self.param, ctx=self.ctx
            )
            if msg_extra:
                if msg:
                    msg += f". {msg_extra}"
                else:
                    msg = msg_extra

        msg = f" {msg}" if msg else ""

        # Translate param_type for known types.
        if param_type == "argument":
            missing = _("Missing argument")
        elif param_type == "option":
            missing = _("Missing option")
        elif param_type == "parameter":
            missing = _("Missing parameter")
        else:
            missing = _("Missing {param_type}").format(param_type=param_type)

        return f"{missing}{param_hint}.{msg}"

    def __str__(self) -> str:
        if not self.message:
            param_name = self.param.name if self.param else None
            return _("Missing parameter: {param_name}").format(param_name=param_name)
        else:
            return self.message
```
