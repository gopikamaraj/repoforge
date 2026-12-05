# Context pack (4646 tokens estimated)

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

### anchor src/click/shell_completion.py::BashComplete (57 lines)
```python
class BashComplete(ShellComplete):
    """Shell completion for Bash."""

    name: t.ClassVar[str] = "bash"
    source_template: t.ClassVar[str] = _SOURCE_BASH

    @staticmethod
    def _check_version() -> None:
        import shutil
        import subprocess

        bash_exe = shutil.which("bash")

        if bash_exe is None:
            match = None
        else:
            output = subprocess.run(
                [bash_exe, "--norc", "-c", 'echo "${BASH_VERSION}"'],
                stdout=subprocess.PIPE,
            )
            match = re.search(r"^(\d+)\.(\d+)\.\d+", output.stdout.decode())

        if match is not None:
            major, minor = match.groups()

            if major < "4" or major == "4" and minor < "4":
                echo(
                    _(
                        "Shell completion is not supported for Bash"
                        " versions older than 4.4."
                    ),
                    err=True,
                )
        else:
            echo(
                _("Couldn't detect Bash version, shell completion is not supported."),
                err=True,
            )

    def source(self) -> str:
        self._check_version()
        return super().source()

    def get_completion_args(self) -> tuple[list[str], str]:
        cwords = split_arg_string(os.environ["COMP_WORDS"])
        cword = int(os.environ["COMP_CWORD"])
        args = cwords[1:cword]

        try:
            incomplete = cwords[cword]
        except IndexError:
            incomplete = ""

        return args, incomplete

    def format_completion(self, item: CompletionItem[t.Any]) -> str:
        return f"{item.type},{item.value}"
```

### anchor src/click/shell_completion.py::ZshComplete (30 lines)
```python
class ZshComplete(ShellComplete):
    """Shell completion for Zsh."""

    name: t.ClassVar[str] = "zsh"
    source_template: t.ClassVar[str] = _SOURCE_ZSH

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
        help_ = item.help or "_"
        # The zsh completion script uses `_describe` on items with help texts (which
        # splits the item help from the item value at the first unescaped colon) and
        # `compadd` on items without help text (which uses the item value as-is and does
        # not support colon escaping). So escape colons in the item value if and only if
        # the item help is not the sentinel "_" value, as used by the completion script.
        #
        # (The zsh completion script is potentially widely deployed, and thus harder to
        # fix than this method.)
        value = item.value.replace(":", r"\:") if help_ != "_" else item.value
        return f"{item.type}\n{value}\n{help_}"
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

### anchor src/click/shell_completion.py::add_completion_class (18 lines)
```python
def add_completion_class(
    cls: type[_ShellCompleteT], name: str | None = None
) -> type[_ShellCompleteT]:
    """Register a :class:`ShellComplete` subclass under the given name.
    The name will be provided by the completion instruction environment
    variable during completion.

    :param cls: The completion class that will handle completion for the
        shell.
    :param name: Name to register the class under. Defaults to the
        class's ``name`` attribute.
    """
    if name is None:
        name = cls.name

    _available_shells[name] = cls

    return cls
```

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
