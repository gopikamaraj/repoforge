# Context pack (6135 tokens estimated)

## API facts

Importable from `click` (top level): Abort, Argument, BOOL, BadArgumentUsage, BadOptionUsage, BadParameter, Choice, ClickException, Command, CommandCollection, Context, DateTime, FLOAT, File, FileError, FloatRange, Group, HelpFormatter, INT, IntRange, MissingParameter, NoSuchCommand, NoSuchOption, Option, ParamType, Parameter, ParameterSource, Path, STRING, Tuple, UNPROCESSED, UUID, UsageError, argument, clear, command, confirm, confirmation_option, custom_version_option, echo, echo_via_pager, edit, format_filename, get_app_dir, get_current_context, get_pager_file, getchar, group, help_option, launch, make_pass_decorator, open_file, option, pass_context, pass_obj, password_option, pause, progressbar, prompt, secho, style, unstyle, version_option, wrap_text.
Importable from `click.termui`: V, clear, confirm, echo_via_pager, edit, get_pager_file, getchar, hidden_prompt_func, launch, pause, progressbar, prompt, raw_terminal, secho, style, unstyle, visible_prompt_func.
Importable from `click.utils`: R, echo, format_filename, get_app_dir, make_str, open_file.
NOT importable from `click` top level: V (use click.termui.V), hidden_prompt_func (use click.termui.hidden_prompt_func), raw_terminal (use click.termui.raw_terminal), visible_prompt_func (use click.termui.visible_prompt_func), R (use click.utils.R), make_str (use click.utils.make_str).
Never use names that are not listed here unless the task itself adds them.

## API

## click.termui (src/click/termui.py)
def click.termui.hidden_prompt_func(prompt: str) -> str
def click.prompt(text: str, default: V | str | None=None, hide_input: bool=False, confirmation_prompt: bool | str=False, type: ParamType[V, str] | type[V] | None=None, value_proc: t.Callable[[str], V] | None=None, prompt_suffix: str=': ', show_default: bool | str=True, err: bool=False, show_choices: bool=True) -> V
def click.confirm(text: str, default: bool | None=False, abort: bool=False, prompt_suffix: str=': ', show_default: bool=True, err: bool=False) -> bool
def click.get_pager_file(color: bool | None=None) -> t.ContextManager[t.TextIO]
def click.echo_via_pager(text_or_generator: cabc.Iterable[str] | t.Callable[[], cabc.Iterable[str]] | str, color: bool | None=None) -> None
def click.progressbar(iterable: cabc.Iterable[V] | None=None, length: int | None=None, label: str | None=None, hidden: bool=False, show_eta: bool=True, show_percent: bool | None=None, show_pos: bool=False, item_show_func: t.Callable[[V | None], str | None] | None=None, fill_char: str='#', empty_char: str='-', bar_template: str='%(label)s  [%(bar)s]  %(info)s', info_sep: str='  ', width: int=36, file: t.TextIO | None=None, color: bool | None=None, update_min_steps: int=1) -> ProgressBar[V]
def click.clear() -> None
def click.style(text: t.Any, fg: int | tuple[int, int, int] | str | None=None, bg: int | tuple[int, int, int] | str | None=None, bold: bool | None=None, dim: bool | None=None, underline: bool | None=None, overline: bool | None=None, italic: bool | None=None, blink: bool | None=None, reverse: bool | None=None, strikethrough: bool | None=None, reset: bool=True) -> str
def click.unstyle(text: str) -> str
def click.secho(message: t.Any | None=None, file: t.IO[t.AnyStr] | None=None, nl: bool=True, err: bool=False, color: bool | None=None, **styles: t.Any) -> None
def click.edit(text: str | bytes | bytearray | None=None, editor: str | None=None, env: cabc.Mapping[str, str] | None=None, require_save: bool=True, extension: str='.txt', filename: str | os.PathLike[str] | cabc.Iterable[str | os.PathLike[str]] | None=None) -> str | bytes | bytearray | None
def click.launch(url: str, wait: bool=False, locate: bool=False) -> int
def click.getchar(echo: bool=False) -> str
def click.termui.raw_terminal() -> AbstractContextManager[int]
def click.pause(info: str | None=None, err: bool=False) -> None
## click.utils (src/click/utils.py)
def click.utils.make_str(value: t.Any) -> str
def click.echo(message: object=None, file: t.IO[t.Any] | None=None, nl: bool=True, err: bool=False, color: bool | None=None) -> None
def click.open_file(filename: str | os.PathLike[str], mode: str='r', encoding: str | None=None, errors: str | None='strict', lazy: bool=False, atomic: bool=False) -> t.IO[t.Any]
def click.format_filename(filename: str | bytes | os.PathLike[str] | os.PathLike[bytes], shorten: bool=False) -> str
def click.get_app_dir(app_name: str, roaming: bool=True, force_posix: bool=False) -> str

## Anchors

### anchor src/click/utils.py::open_file (47 lines)
```python
def open_file(
    filename: str | os.PathLike[str],
    mode: str = "r",
    encoding: str | None = None,
    errors: str | None = "strict",
    lazy: bool = False,
    atomic: bool = False,
) -> t.IO[t.Any]:
    """Open a file, with extra behavior to handle ``'-'`` to indicate
    a standard stream, lazy open on write, and atomic write. Similar to
    the behavior of the :class:`~click.File` param type.

    If ``'-'`` is given to open ``stdout`` or ``stdin``, the stream is
    wrapped so that using it in a context manager will not close it.
    This makes it possible to use the function without accidentally
    closing a standard stream:

    .. code-block:: python

        with open_file(filename) as f:
            ...

    :param filename: The name or Path of the file to open, or ``'-'`` for
        ``stdin``/``stdout``.
    :param mode: The mode in which to open the file.
    :param encoding: The encoding to decode or encode a file opened in
        text mode.
    :param errors: The error handling mode.
    :param lazy: Wait to open the file until it is accessed. For read
        mode, the file is temporarily opened to raise access errors
        early, then closed until it is read again.
    :param atomic: Write to a temporary file and replace the given file
        on close.

    .. versionadded:: 3.0
    """
    if lazy:
        return t.cast(
            "t.IO[t.Any]", _LazyFile(filename, mode, encoding, errors, atomic=atomic)
        )

    f, should_close = open_stream(filename, mode, encoding, errors, atomic=atomic)

    if not should_close:
        f = t.cast("t.IO[t.Any]", _KeepOpenFile(f))

    return f
```

### anchor src/click/termui.py::launch (27 lines)
```python
def launch(url: str, wait: bool = False, locate: bool = False) -> int:
    """This function launches the given URL (or filename) in the default
    viewer application for this file type.  If this is an executable, it
    might launch the executable in a new session.  The return value is
    the exit code of the launched application.  Usually, ``0`` indicates
    success.

    Examples::

        click.launch('https://click.palletsprojects.com/')
        click.launch('/my/downloaded/file', locate=True)

    .. versionadded:: 2.0

    :param url: URL or filename of the thing to launch.
    :param wait: Wait for the program to exit before returning. This
        only works if the launched program blocks. In particular,
        ``xdg-open`` on Linux does not block.
    :param locate: if this is set to `True` then instead of launching the
                   application associated with the URL it will attempt to
                   launch a file manager with the file located.  This
                   might have weird effects if the URL does not point to
                   the filesystem.
    """
    from ._termui_impl import open_url

    return open_url(url, wait=wait, locate=locate)
```

### anchor src/click/termui.py::pause (32 lines)
```python
def pause(info: str | None = None, err: bool = False) -> None:
    """This command stops execution and waits for the user to press any
    key to continue.  This is similar to the Windows batch "pause"
    command.  If the program is not run through a terminal, this command
    will instead do nothing.

    .. versionadded:: 2.0

    .. versionadded:: 4.0
       Added the `err` parameter.

    :param info: The message to print before pausing. Defaults to
        ``"Press any key to continue..."``.
    :param err: if set to message goes to ``stderr`` instead of
                ``stdout``, the same as with echo.
    """
    if not isatty(sys.stdin) or not isatty(sys.stdout):
        return

    if info is None:
        info = _("Press any key to continue...")

    try:
        if info:
            echo(info, nl=False, err=err)
        try:
            getchar()
        except (KeyboardInterrupt, EOFError):
            pass
    finally:
        if info:
            echo(err=err)
```

### anchor src/click/termui.py::secho (32 lines)
```python
def secho(
    message: t.Any | None = None,
    file: t.IO[t.AnyStr] | None = None,
    nl: bool = True,
    err: bool = False,
    color: bool | None = None,
    **styles: t.Any,
) -> None:
    """This function combines :func:`echo` and :func:`style` into one
    call.  As such the following two calls are the same::

        click.secho('Hello World!', fg='green')
        click.echo(click.style('Hello World!', fg='green'))

    All keyword arguments are forwarded to the underlying functions
    depending on which one they go with.

    Non-string types will be converted to :class:`str`. However,
    :class:`bytes` are passed directly to :meth:`echo` without applying
    style. If you want to style bytes that represent text, call
    :meth:`bytes.decode` first.

    .. versionchanged:: 8.0
        A non-string ``message`` is converted to a string. Bytes are
        passed through without style applied.

    .. versionadded:: 2.0
    """
    if message is not None and not isinstance(message, (bytes, bytearray)):
        message = style(message, **styles)

    return echo(message, file=file, nl=nl, err=err, color=color)
```

### anchor src/click/termui.py::edit (73 lines)
```python
def edit(
    text: str | bytes | bytearray | None = None,
    editor: str | None = None,
    env: cabc.Mapping[str, str] | None = None,
    require_save: bool = True,
    extension: str = ".txt",
    filename: str
    | os.PathLike[str]
    | cabc.Iterable[str | os.PathLike[str]]
    | None = None,
) -> str | bytes | bytearray | None:
    r"""Edits the given text in the defined editor.  If an editor is given
    (should be the full path to the executable but the regular operating
    system search path is used for finding the executable) it overrides
    the detected editor.  Optionally, some environment variables can be
    used.  If the editor is closed without changes, `None` is returned.  In
    case a file is edited directly the return value is always `None` and
    `require_save` and `extension` are ignored.

    If the editor cannot be opened a :exc:`UsageError` is raised.

    Note for Windows: to simplify cross-platform usage, the newlines are
    automatically converted from POSIX to Windows and vice versa.  As such,
    the message here will have ``\n`` as newline markers.

    .. warning::

        The contract of this utility is that the editor command blocks until
        the editing session is over: Click waits for it to exit before
        reading the file back and cleaning it up. Editors whose command
        launches the real editor in the background and exits immediately
        break that contract. Click then returns before editing begins and
        removes the temporary file while the editor still has it open. See
        :ref:`edit-wait` to make such editors wait.

    :param text: the text to edit.
    :param editor: optionally the editor to use.  Defaults to automatic
                   detection.
    :param env: environment variables to forward to the editor.
    :param require_save: if this is true, then not saving in the editor
                         will make the return value become `None`.
    :param extension: the extension to tell the editor about.  This defaults
                      to `.txt` but changing this might change syntax
                      highlighting.
    :param filename: if provided it will edit this file instead of the
                     provided text contents.  It will not use a temporary
                     file as an indirection in that case. It accepts a path
                     or any iterable of paths. If the editor supports
                     editing multiple files at once, a sequence of files may
                     be passed as well. Invoke `click.file` once per file
                     instead if multiple files cannot be managed at once or
                     editing the files serially is desired.

    .. versionchanged:: 8.2.0
        ``filename`` now accepts any ``Iterable[str]`` in addition to a ``str``
        if the ``editor`` supports editing multiple files at once.

    .. versionchanged:: 8.5.0
        ``filename`` accepts ``os.PathLike`` values in addition to strings.

    """
    from ._termui_impl import Editor

    ed = Editor(editor=editor, env=env, require_save=require_save, extension=extension)

    if filename is None:
        return ed.edit(text)

    if isinstance(filename, (str, os.PathLike)):
        filename = (filename,)

    ed.edit_files(filenames=filename)
    return None
```
