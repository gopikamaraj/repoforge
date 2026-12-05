# Context pack (5212 tokens estimated)

## API facts

Importable from `click` (top level): Abort, Argument, BOOL, BadArgumentUsage, BadOptionUsage, BadParameter, Choice, ClickException, Command, CommandCollection, Context, DateTime, FLOAT, File, FileError, FloatRange, Group, HelpFormatter, INT, IntRange, MissingParameter, NoSuchCommand, NoSuchOption, Option, ParamType, Parameter, ParameterSource, Path, STRING, Tuple, UNPROCESSED, UUID, UsageError, argument, clear, command, confirm, confirmation_option, custom_version_option, echo, echo_via_pager, edit, format_filename, get_app_dir, get_current_context, get_pager_file, getchar, group, help_option, launch, make_pass_decorator, open_file, option, pass_context, pass_obj, password_option, pause, progressbar, prompt, secho, style, unstyle, version_option, wrap_text.
Importable from `click.shell_completion`: BashComplete, CompletionItem, FishComplete, PowerShellComplete, ShellComplete, ZshComplete, add_completion_class, get_completion_class, shell_complete, split_arg_string.
NOT importable from `click` top level: BashComplete (use click.shell_completion.BashComplete), CompletionItem (use click.shell_completion.CompletionItem), FishComplete (use click.shell_completion.FishComplete), PowerShellComplete (use click.shell_completion.PowerShellComplete), ShellComplete (use click.shell_completion.ShellComplete), ZshComplete (use click.shell_completion.ZshComplete), add_completion_class (use click.shell_completion.add_completion_class), get_completion_class (use click.shell_completion.get_completion_class), shell_complete (use click.shell_completion.shell_complete), split_arg_string (use click.shell_completion.split_arg_string).
Never use names that are not listed here unless the task itself adds them.

## API

## click.shell_completion (src/click/shell_completion.py)
class click.shell_completion.CompletionItem(t.Generic[_ValueT_co])
    def __init__(self, value: _ValueT_co, type: str='plain', help: str | None=None, **kwargs: t.Any) -> None
class click.shell_completion.ShellComplete()
    def __init__(self, cli: Command, ctx_args: cabc.MutableMapping[str, t.Any], prog_name: str, complete_var: str) -> None
    def func_name(self) -> str
    def source_vars(self) -> _SourceVarsDict
    def source(self) -> str
    def get_completion_args(self) -> tuple[list[str], str]
    def get_completions(self, args: list[str], incomplete: str) -> list[CompletionItem[str]]
    def format_completion(self, item: CompletionItem[str]) -> str
    def complete(self) -> str
class click.shell_completion.BashComplete(ShellComplete)
    def source(self) -> str
    def get_completion_args(self) -> tuple[list[str], str]
    def format_completion(self, item: CompletionItem[t.Any]) -> str
class click.shell_completion.ZshComplete(ShellComplete)
    def get_completion_args(self) -> tuple[list[str], str]
    def format_completion(self, item: CompletionItem[str]) -> str
class click.shell_completion.FishComplete(ShellComplete)
    def get_completion_args(self) -> tuple[list[str], str]
    def format_completion(self, item: CompletionItem[str]) -> str
class click.shell_completion.PowerShellComplete(ShellComplete)
    def get_completion_args(self) -> tuple[list[str], str]
    def format_completion(self, item: CompletionItem[str]) -> str
def click.shell_completion.shell_complete(cli: Command, ctx_args: cabc.MutableMapping[str, t.Any], prog_name: str, complete_var: str, instruction: str) -> t.Literal[0, 1]
def click.shell_completion.add_completion_class(cls: type[_ShellCompleteT], name: str | None=None) -> type[_ShellCompleteT]
def click.shell_completion.get_completion_class(shell: str) -> type[ShellComplete] | None
def click.shell_completion.split_arg_string(string: str) -> list[str]

## Anchors

### anchor src/click/shell_completion.py::shell_complete (37 lines)
```python
def shell_complete(
    cli: Command,
    ctx_args: cabc.MutableMapping[str, t.Any],
    prog_name: str,
    complete_var: str,
    instruction: str,
) -> t.Literal[0, 1]:
    """Perform shell completion for the given CLI program.

    :param cli: Command being called.
    :param ctx_args: Extra arguments to pass to
        ``cli.make_context``.
    :param prog_name: Name of the executable in the shell.
    :param complete_var: Name of the environment variable that holds
        the completion instruction.
    :param instruction: Value of ``complete_var`` with the completion
        instruction and shell, in the form ``instruction_shell``.
    :return: Status code to exit with.
    """
    shell, _, instruction = instruction.partition("_")
    comp_cls = get_completion_class(shell)

    if comp_cls is None:
        return 1

    comp = comp_cls(cli, ctx_args, prog_name, complete_var)

    # Write bytes, otherwise Windows text stdout translates LF to CRLF and breaks.
    if instruction == "source":
        echo(comp.source().encode(), nl=False)
        return 0

    if instruction == "complete":
        echo(comp.complete().encode())
        return 0

    return 1
```

### anchor src/click/shell_completion.py::split_arg_string (34 lines)
```python
def split_arg_string(string: str) -> list[str]:
    """Split an argument string as with :func:`shlex.split`, but don't
    fail if the string is incomplete. Ignores a missing closing quote or
    incomplete escape sequence and uses the partial token as-is.

    .. code-block:: python

        split_arg_string("example 'my file")
        ["example", "my file"]

        split_arg_string("example my\\")
        ["example", "my"]

    :param string: String to split.

    .. versionchanged:: 8.2
        Moved to ``shell_completion`` from ``parser``.
    """
    import shlex

    lex = shlex.shlex(string, posix=True)
    lex.whitespace_split = True
    lex.commenters = ""
    out: list[str] = []

    try:
        out.extend(lex)
    except ValueError:
        # Raised when end-of-string is reached in an invalid state. Use
        # the partial token as-is. The quote or escape character is in
        # lex.state, not lex.token.
        out.append(lex.token)

    return out
```

### anchor src/click/shell_completion.py::FishComplete (35 lines)
```python
class FishComplete(ShellComplete):
    """Shell completion for Fish."""

    name: t.ClassVar[str] = "fish"
    source_template: t.ClassVar[str] = _SOURCE_FISH

    def get_completion_args(self) -> tuple[list[str], str]:
        cwords = split_arg_string(os.environ["COMP_WORDS"])
        incomplete = os.environ["COMP_CWORD"]
        if incomplete:
            incomplete = split_arg_string(incomplete)[0]
        args = cwords[1:]

        # Fish stores the partial word in both COMP_WORDS and
        # COMP_CWORD, remove it from complete args.
        if incomplete and args and args[-1] == incomplete:
            args.pop()

        return args, incomplete

    def format_completion(self, item: CompletionItem[str]) -> str:
        """
        .. versionchanged:: 8.4.2
            Escape newlines and replace tabs with spaces in the help text to
            fix completion errors with multi-line help strings.
        """
        # According to https://fishshell.com/docs/current/cmds/complete.html
        # Command substitutions found in ARGUMENTS should return a newline-
        # separated list of arguments, and each argument may optionally have a tab
        # character followed by the argument description.
        if item.help:
            help_ = item.help.replace("\n", "\\n").replace("\t", " ")
            return f"{item.type},{item.value}\t{help_}"

        return f"{item.type},{item.value}"
```

### anchor src/click/shell_completion.py::CompletionItem (35 lines)
```python
class CompletionItem(t.Generic[_ValueT_co]):
    """Represents a completion value and metadata about the value. The
    default metadata is ``type`` to indicate special shell handling,
    and ``help`` if a shell supports showing a help string next to the
    value.

    Arbitrary parameters can be passed when creating the object, and
    accessed using ``item.attr``. If an attribute wasn't passed,
    accessing it returns ``None``.

    :param value: The completion suggestion.
    :param type: Tells the shell script to provide special completion
        support for the type. Click uses ``"dir"`` and ``"file"``.
    :param help: String shown next to the value if supported.
    :param kwargs: Arbitrary metadata. The built-in implementations
        don't use this, but custom type completions paired with custom
        shell support could use it.
    """

    __slots__ = ("value", "type", "help", "_info")

    def __init__(
        self,
        value: _ValueT_co,
        type: str = "plain",
        help: str | None = None,
        **kwargs: t.Any,
    ) -> None:
        self.value: _ValueT_co = value
        self.type: str = type
        self.help: str | None = help
        self._info = kwargs

    def __getattr__(self, name: str) -> t.Any:
        return self._info.get(name)
```

### anchor src/click/shell_completion.py::PowerShellComplete (32 lines)
```python
class PowerShellComplete(ShellComplete):
    """Shell completion for PowerShell (Windows PowerShell 5.1+ and pwsh 7+).

    .. versionadded:: 8.5.0
    """

    name: t.ClassVar[str] = "powershell"
    source_template: t.ClassVar[str] = _SOURCE_POWERSHELL

    def get_completion_args(self) -> tuple[list[str], str]:
        cwords = split_arg_string(os.environ["COMP_WORDS"])
        cword = int(os.environ["COMP_CWORD"])
        args = cwords[1:cword]

        try:
            incomplete = cwords[cword]
        except IndexError:
            incomplete = ""

        return args, incomplete

    def format_completion(self, item: CompletionItem[str]) -> str:
        # PowerShell parses the response by splitting on newlines and
        # consuming three lines per completion (type, value, help).
        # Multi-line help text would break that framing, so collapse
        # newlines and carriage returns to spaces. The literal "_"
        # sentinel matches what ZshComplete uses for "no help text".
        if item.help:
            help_ = item.help.replace("\r", " ").replace("\n", " ")
        else:
            help_ = "_"
        return f"{item.type}\n{item.value}\n{help_}"
```
