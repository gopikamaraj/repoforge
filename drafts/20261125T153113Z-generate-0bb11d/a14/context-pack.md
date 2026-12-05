# Context pack (5455 tokens estimated)

## API facts

Importable from `click` (top level): Abort, Argument, BOOL, BadArgumentUsage, BadOptionUsage, BadParameter, Choice, ClickException, Command, CommandCollection, Context, DateTime, FLOAT, File, FileError, FloatRange, Group, HelpFormatter, INT, IntRange, MissingParameter, NoSuchCommand, NoSuchOption, Option, ParamType, Parameter, ParameterSource, Path, STRING, Tuple, UNPROCESSED, UUID, UsageError, argument, clear, command, confirm, confirmation_option, custom_version_option, echo, echo_via_pager, edit, format_filename, get_app_dir, get_current_context, get_pager_file, getchar, group, help_option, launch, make_pass_decorator, open_file, option, pass_context, pass_obj, password_option, pause, progressbar, prompt, secho, style, unstyle, version_option, wrap_text.
Importable from `click.testing`: BytesIOCopy, CliRunner, EchoingStdin, ExceptionInfo, Result, StreamMixer, make_input_stream.
NOT importable from `click` top level: BytesIOCopy (use click.testing.BytesIOCopy), CliRunner (use click.testing.CliRunner), EchoingStdin (use click.testing.EchoingStdin), ExceptionInfo (use click.testing.ExceptionInfo), Result (use click.testing.Result), StreamMixer (use click.testing.StreamMixer), make_input_stream (use click.testing.make_input_stream).
Never use names that are not listed here unless the task itself adds them.

## API

## click.testing (src/click/testing.py)
class click.testing.EchoingStdin()
    def __init__(self, input: t.BinaryIO, output: t.BinaryIO) -> None
    def read(self, n: int=-1) -> bytes
    def read1(self, n: int=-1) -> bytes
    def readline(self, n: int=-1) -> bytes
    def readlines(self) -> list[bytes]
class click.testing.BytesIOCopy(io.BytesIO)
    def __init__(self, copy_to: io.BytesIO) -> None
    def flush(self) -> None
    def write(self, b: ReadableBuffer) -> int
class click.testing.StreamMixer()
    def __init__(self) -> None
class click.testing.Result()
    def __init__(self, runner: CliRunner, stdout_bytes: bytes, stderr_bytes: bytes, output_bytes: bytes, return_value: t.Any, exit_code: int, exception: BaseException | None, exc_info: ExceptionInfo | None=None) -> None
    def output(self) -> str
    def stdout(self) -> str
    def stderr(self) -> str
class click.testing.CliRunner()
    def __init__(self, charset: str='utf-8', env: cabc.Mapping[str, str | None] | None=None, echo_stdin: bool=False, catch_exceptions: bool=True, capture: CaptureMode='sys') -> None
    def get_default_prog_name(self, cli: Command) -> str
    def make_env(self, overrides: cabc.Mapping[str, str | None] | None=None) -> cabc.Mapping[str, str | None]
    def isolation(self, input: str | bytes | t.IO[t.Any] | None=None, env: cabc.Mapping[str, str | None] | None=None, color: bool=False) -> cabc.Generator[tuple[io.BytesIO, io.BytesIO, io.BytesIO]]
    def invoke(self, cli: Command, args: str | cabc.Sequence[str] | None=None, input: str | bytes | t.IO[t.Any] | None=None, env: cabc.Mapping[str, str | None] | None=None, catch_exceptions: bool | None=None, color: bool=False, **extra: t.Any) -> Result
    def isolated_filesystem(self, temp_dir: str | os.PathLike[str] | None=None) -> cabc.Generator[str]
def click.testing.make_input_stream(input: str | bytes | t.IO[t.Any] | None, charset: str) -> t.BinaryIO

## Anchors

### anchor src/click/testing.py::EchoingStdin (36 lines)
```python
class EchoingStdin:
    _input: t.BinaryIO
    _output: t.BinaryIO
    _paused: bool

    def __init__(self, input: t.BinaryIO, output: t.BinaryIO) -> None:
        self._input = input
        self._output = output
        self._paused = False

    def __getattr__(self, x: str) -> t.Any:
        return getattr(self._input, x)

    def _echo(self, rv: bytes) -> bytes:
        if not self._paused:
            self._output.write(rv)

        return rv

    def read(self, n: int = -1) -> bytes:
        return self._echo(self._input.read(n))

    def read1(self, n: int = -1) -> bytes:
        return self._echo(self._input.read1(n))  # type: ignore

    def readline(self, n: int = -1) -> bytes:
        return self._echo(self._input.readline(n))

    def readlines(self) -> list[bytes]:
        return [self._echo(x) for x in self._input.readlines()]

    def __iter__(self) -> cabc.Iterator[bytes]:
        return iter(self._echo(x) for x in self._input)

    def __repr__(self) -> str:
        return repr(self._input)
```

### anchor src/click/testing.py::CliRunner.isolated_filesystem (57 lines)
```python
    @contextlib.contextmanager
    def isolated_filesystem(
        self, temp_dir: str | os.PathLike[str] | None = None
    ) -> cabc.Generator[str]:
        """A context manager that creates a temporary directory and
        changes the current working directory to it. This isolates tests
        that affect the contents of the CWD to prevent them from
        interfering with each other.

        .. warning::
            This helper predates Python 3 and modern pytest, and is not thread-safe: it
            relies on :func:`os.chdir`, which mutates process-global state, and
            :meth:`invoke` swaps the process-global standard streams too. Parallelize
            tests with processes (``pytest-xdist``), not threads. Locking the runner was
            declined: a lock leaves the global-state mutation in place, and serializing
            thread-unsafe tests is the job of the test framework. A ``set_filesystem()``
            API was declined as unneeded: pytest's ``tmp_path`` and
            ``monkeypatch.chdir()`` cover that case.

        :param temp_dir: Create the temporary directory under this
            directory. If given, the created directory is not removed
            when exiting.

        .. deprecated:: 8.5.0
            Will be removed in Click 9.0. Use
            :class:`tempfile.TemporaryDirectory` or pytest's
            ``tmp_path`` fixture with absolute paths instead.

        .. versionchanged:: 8.0
            Added the ``temp_dir`` parameter.
        """
        import warnings

        warnings.warn(
            "'isolated_filesystem' is deprecated and will be removed in Click"
            " 9.0. Use 'tempfile.TemporaryDirectory' or pytest's 'tmp_path'"
            " fixture with absolute paths instead.",
            DeprecationWarning,
            stacklevel=3,
        )

        cwd = os.getcwd()
        dt = tempfile.mkdtemp(dir=temp_dir)
        os.chdir(dt)

        try:
            yield dt
        finally:
            os.chdir(cwd)

            if temp_dir is None:
                import shutil

                try:
                    shutil.rmtree(dt)
                except OSError:
                    pass
```

### anchor src/click/testing.py::CliRunner.__init__ (21 lines)
```python
    def __init__(
        self,
        charset: str = "utf-8",
        env: cabc.Mapping[str, str | None] | None = None,
        echo_stdin: bool = False,
        catch_exceptions: bool = True,
        capture: CaptureMode = "sys",
    ) -> None:
        if capture not in {"sys", "fd"}:
            raise ValueError(
                f"capture={capture!r} is not valid. Choose from 'sys' or 'fd'."
            )
        if capture == "fd" and sys.platform == "win32":
            raise ValueError(
                f"capture={capture!r} is not supported on Windows. Use 'sys'."
            )
        self.charset = charset
        self.env = env or {}
        self.echo_stdin = echo_stdin
        self.catch_exceptions = catch_exceptions
        self.capture = capture
```

### anchor src/click/testing.py::CliRunner.get_default_prog_name (6 lines)
```python
    def get_default_prog_name(self, cli: Command) -> str:
        """Given a command object it will return the default program name
        for it.  The default is the `name` attribute or ``"root"`` if not
        set.
        """
        return cli.name or "root"
```

### anchor src/click/testing.py::Result (84 lines)
```python
class Result:
    """Holds the captured result of an invoked CLI script.

    :param runner: The runner that created the result
    :param stdout_bytes: The standard output as bytes.
    :param stderr_bytes: The standard error as bytes.
    :param output_bytes: A mix of ``stdout_bytes`` and ``stderr_bytes``, as the
        user would see  it in its terminal.
    :param return_value: The value returned from the invoked command.
    :param exit_code: The exit code as integer.
    :param exception: The exception that happened if one did.
    :param exc_info: Exception information (exception type, exception instance,
        traceback type).

    .. versionchanged:: 8.2
        ``stderr_bytes`` no longer optional, ``output_bytes`` introduced and
        ``mix_stderr`` has been removed.

    .. versionadded:: 8.0
        Added ``return_value``.
    """

    runner: CliRunner
    stdout_bytes: bytes
    stderr_bytes: bytes
    output_bytes: bytes
    return_value: t.Any
    exit_code: int
    exception: BaseException | None
    exc_info: ExceptionInfo | None

    def __init__(
        self,
        runner: CliRunner,
        stdout_bytes: bytes,
        stderr_bytes: bytes,
        output_bytes: bytes,
        return_value: t.Any,
        exit_code: int,
        exception: BaseException | None,
        exc_info: ExceptionInfo | None = None,
    ) -> None:
        self.runner = runner
        self.stdout_bytes = stdout_bytes
        self.stderr_bytes = stderr_bytes
        self.output_bytes = output_bytes
        self.return_value = return_value
        self.exit_code = exit_code
        self.exception = exception
        self.exc_info = exc_info

    @property
    def output(self) -> str:
        """The terminal output as unicode string, as the user would see it.

        .. versionchanged:: 8.2
            No longer a proxy for ``self.stdout``. Now has its own independent stream
            that is mixing `<stdout>` and `<stderr>`, in the order they were written.
        """
        return self.output_bytes.decode(self.runner.charset, "replace").replace(
            "\r\n", "\n"
        )

    @property
    def stdout(self) -> str:
        """The standard output as unicode string."""
        return self.stdout_bytes.decode(self.runner.charset, "replace").replace(
            "\r\n", "\n"
        )

    @property
    def stderr(self) -> str:
        """The standard error as unicode string.

        .. versionchanged:: 8.2
            No longer raise an exception, always returns the `<stderr>` string.
        """
        return self.stderr_bytes.decode(self.runner.charset, "replace").replace(
            "\r\n", "\n"
        )

    def __repr__(self) -> str:
        exc_str = repr(self.exception) if self.exception else "okay"
        return f"<{type(self).__name__} {exc_str}>"
```
