# Context pack (6962 tokens estimated)

## API facts

Importable from `click` (top level): Abort, Argument, BOOL, BadArgumentUsage, BadOptionUsage, BadParameter, Choice, ClickException, Command, CommandCollection, Context, DateTime, FLOAT, File, FileError, FloatRange, Group, HelpFormatter, INT, IntRange, MissingParameter, NoSuchCommand, NoSuchOption, Option, ParamType, Parameter, ParameterSource, Path, STRING, Tuple, UNPROCESSED, UUID, UsageError, argument, clear, command, confirm, confirmation_option, custom_version_option, echo, echo_via_pager, edit, format_filename, get_app_dir, get_current_context, get_pager_file, getchar, group, help_option, launch, make_pass_decorator, open_file, option, pass_context, pass_obj, password_option, pause, progressbar, prompt, secho, style, unstyle, version_option, wrap_text.
Importable from `click.types`: BOOL, BoolParamType, Choice, CompositeParamType, DateTime, DateTimeInfoDict, FLOAT, File, FileInfoDict, FloatParamType, FloatRange, FuncParamType, INT, IntParamType, IntRange, OptionHelpExtra, ParamType, ParamTypeInfoDict, Path, PathInfoDict, STRING, StringParamType, Tuple, TupleInfoDict, UNPROCESSED, UUID, UUIDParameterType, UnprocessedParamType, convert_type.
NOT importable from `click` top level: BoolParamType (use click.types.BoolParamType), CompositeParamType (use click.types.CompositeParamType), DateTimeInfoDict (use click.types.DateTimeInfoDict), FileInfoDict (use click.types.FileInfoDict), FloatParamType (use click.types.FloatParamType), FuncParamType (use click.types.FuncParamType), IntParamType (use click.types.IntParamType), OptionHelpExtra (use click.types.OptionHelpExtra), ParamTypeInfoDict (use click.types.ParamTypeInfoDict), PathInfoDict (use click.types.PathInfoDict), StringParamType (use click.types.StringParamType), TupleInfoDict (use click.types.TupleInfoDict), UUIDParameterType (use click.types.UUIDParameterType), UnprocessedParamType (use click.types.UnprocessedParamType), convert_type (use click.types.convert_type).
Never use names that are not listed here unless the task itself adds them.

## API

## click.types (src/click/types.py)
class click.types.ParamTypeInfoDict(t.TypedDict)
class click.ParamType(t.Generic[_ValueT_co, _InputT_contra], abc.ABC)
    def to_info_dict(self) -> ParamTypeInfoDict
    def get_metavar(self, param: Parameter, ctx: Context) -> str | None
    def get_missing_message(self, param: Parameter, ctx: Context | None) -> str | None
    def convert(self, value: _InputT_contra, param: Parameter | None, ctx: Context | None) -> _ValueT_co
    def split_envvar_value(self, rv: str) -> cabc.Sequence[str]
    def fail(self, message: str, param: Parameter | None=None, ctx: Context | None=None) -> t.NoReturn
    def shell_complete(self, ctx: Context, param: Parameter, incomplete: str) -> list[CompletionItem]
class click.types.CompositeParamType(ParamType[_ValueT_co])
    def arity(self) -> int
class click.types.FuncParamType(ParamType[_ValueT_co], t.Generic[_ValueT_contra, _ValueT_co])
    def __init__(self, func: t.Callable[[_ValueT_contra], _ValueT_co]) -> None
    def to_info_dict(self) -> FuncParamTypeInfoDict[_ValueT_contra, _ValueT_co]
    def convert(self, value: _ValueT_contra, param: Parameter | None, ctx: Context | None) -> _ValueT_co
class click.types.UnprocessedParamType(ParamType[t.Any])
    def convert(self, value: _ValueT, param: Parameter | None, ctx: Context | None) -> _ValueT
class click.types.StringParamType(ParamType[str])
    def convert(self, value: t.Any, param: Parameter | None, ctx: Context | None) -> str
class click.Choice(ParamType[_ValueT_co], t.Generic[_ValueT_co])
    def __init__(self, choices: cabc.Iterable[_ValueT_co], case_sensitive: bool=True) -> None
    def to_info_dict(self) -> ChoiceInfoDict[_ValueT_co]
    def normalize_choice(self, choice: object, ctx: Context | None) -> str
    def get_metavar(self, param: Parameter, ctx: Context) -> str | None
    def get_missing_message(self, param: Parameter, ctx: Context | None) -> str
    def convert(self, value: t.Any, param: Parameter | None, ctx: Context | None) -> _ValueT_co
    def get_invalid_choice_message(self, value: t.Any, ctx: Context | None) -> str
    def shell_complete(self, ctx: Context, param: Parameter, incomplete: str) -> list[CompletionItem]
class click.types.DateTimeInfoDict(ParamTypeInfoDict)
class click.DateTime(ParamType[datetime])
    def __init__(self, formats: cabc.Sequence[str] | None=None)
    def to_info_dict(self) -> DateTimeInfoDict
    def get_metavar(self, param: Parameter, ctx: Context) -> str
    def convert(self, value: t.Any, param: Parameter | None, ctx: Context | None) -> datetime
class click.types.IntParamType(_NumberParamTypeBase[t.SupportsInt | t.SupportsIndex, int])
class click.IntRange(_NumberRangeBase[int, int], IntParamType)
class click.types.FloatParamType(_NumberParamTypeBase[t.SupportsFloat | t.SupportsIndex, float])
class click.FloatRange(_NumberRangeBase[float, float], FloatParamType)
    def __init__(self, min: float | None=None, max: float | None=None, min_open: bool=False, max_open: bool=False, clamp: bool=False) -> None
class click.types.BoolParamType(ParamType[bool])
    def str_to_bool(value: str | bool) -> bool | None
    def convert(self, value: t.Any, param: Parameter | None, ctx: Context | None) -> bool
class click.types.UUIDParameterType(ParamType[uuid.UUID])
    def convert(self, value: uuid.UUID | str, param: Parameter | None, ctx: Context | None) -> uuid.UUID
class click.types.FileInfoDict(ParamTypeInfoDict)
class click.File(ParamType[t.IO[t.Any]])
    def __init__(self, mode: str='r', encoding: str | None=None, errors: str | None='strict', lazy: bool | None=None, atomic: bool=False) -> None
    def to_info_dict(self) -> FileInfoDict
    def resolve_lazy_flag(self, value: str | os.PathLike[str]) -> bool
    def convert(self, value: str | os.PathLike[str] | t.IO[t.Any], param: Parameter | None, ctx: Context | None) -> t.IO[t.Any]
    def shell_complete(self, ctx: Context, param: Parameter, incomplete: str) -> list[CompletionItem]
class click.types.PathInfoDict(ParamTypeInfoDict)
class click.Path(ParamType[_PathT_co, str | os.PathLike[str]], t.Generic[_PathT_co])
    def __init__(self, exists: bool=False, file_okay: bool=True, dir_okay: bool=True, writable: bool=False, readable: bool=True, resolve_path: bool=False, allow_dash: bool=False, path_type: type[_PathT_co] | None=None, executable: bool=False) -> None
    def to_info_dict(self) -> PathInfoDict
    def coerce_path_result(self, value: str | os.PathLike[str]) -> _PathT_co
    def convert(self, value: str | os.PathLike[str], param: Parameter | None, ctx: Context | None) -> _PathT_co
    def shell_complete(self, ctx: Context, param: Parameter, incomplete: str) -> list[CompletionItem]
class click.types.TupleInfoDict(ParamTypeInfoDict)
class click.Tuple(CompositeParamType[tuple[t.Any, ...]])
    def __init__(self, types: cabc.Sequence[type[t.Any] | ParamType[t.Any]]) -> None
    def to_info_dict(self) -> TupleInfoDict
    def name(self) -> str
    def arity(self) -> int
    def convert(self, value: t.Any, param: Parameter | None, ctx: Context | None) -> tuple[t.Any, ...]
class click.types.OptionHelpExtra(t.TypedDict)
def click.types.convert_type(ty: t.Any | None=None, default: t.Any | None=None) -> ParamType[t.Any]

## Anchors

### anchor src/click/types.py::FloatRange (41 lines)
```python
class FloatRange(_NumberRangeBase[float, float], FloatParamType):
    """Restrict a :data:`click.FLOAT` value to a range of accepted
    values. See :ref:`ranges`.

    If ``min`` or ``max`` are not passed, any value is accepted in that
    direction. If ``min_open`` or ``max_open`` are enabled, the
    corresponding boundary is not included in the range.

    If ``clamp`` is enabled, a value outside the range is clamped to the
    boundary instead of failing. This is not supported if either
    boundary is marked ``open``.

    .. versionchanged:: 8.0
        Added the ``min_open`` and ``max_open`` parameters.
    """

    name = "float range"

    def __init__(
        self,
        min: float | None = None,
        max: float | None = None,
        min_open: bool = False,
        max_open: bool = False,
        clamp: bool = False,
    ) -> None:
        super().__init__(
            min=min, max=max, min_open=min_open, max_open=max_open, clamp=clamp
        )

        if (min_open or max_open) and clamp:
            raise TypeError("Clamping is not supported for open bounds.")

    def _clamp(self, bound: float, dir: t.Literal[1, -1], open: bool) -> float:
        if not open:
            return bound

        # Could use math.nextafter here, but clamping an
        # open float range doesn't seem to be particularly useful. It's
        # left up to the user to write a callback to do it if needed.
        raise RuntimeError("Clamping is not supported for open bounds.")
```

### anchor src/click/types.py::IntRange (22 lines)
```python
class IntRange(_NumberRangeBase[int, int], IntParamType):
    """Restrict an :data:`click.INT` value to a range of accepted
    values. See :ref:`ranges`.

    If ``min`` or ``max`` are not passed, any value is accepted in that
    direction. If ``min_open`` or ``max_open`` are enabled, the
    corresponding boundary is not included in the range.

    If ``clamp`` is enabled, a value outside the range is clamped to the
    boundary instead of failing.

    .. versionchanged:: 8.0
        Added the ``min_open`` and ``max_open`` parameters.
    """

    name = "integer range"

    def _clamp(self, bound: int, dir: t.Literal[1, -1], open: bool) -> int:
        if not open:
            return bound

        return bound + dir
```

### anchor src/click/types.py::Tuple (51 lines)
```python
class Tuple(CompositeParamType[tuple[t.Any, ...]]):
    """The default behavior of Click is to apply a type on a value directly.
    This works well in most cases, except for when `nargs` is set to a fixed
    count and different types should be used for different items.  In this
    case the :class:`Tuple` type can be used.  This type can only be used
    if `nargs` is set to a fixed number.

    For more information see :ref:`tuple-type`.

    This can be selected by using a Python tuple literal as a type.

    :param types: a list of types that should be used for the tuple items.
    """

    def __init__(self, types: cabc.Sequence[type[t.Any] | ParamType[t.Any]]) -> None:
        self.types: cabc.Sequence[ParamType[t.Any]] = [convert_type(ty) for ty in types]

    def to_info_dict(self) -> TupleInfoDict:
        return {
            "types": [ty.to_info_dict() for ty in self.types],
            **super().to_info_dict(),
        }

    @property
    def name(self) -> str:  # type: ignore[override]
        return f"<{' '.join(ty.name for ty in self.types)}>"

    @property
    def arity(self) -> int:  # type: ignore[override]
        return len(self.types)

    def convert(
        self, value: t.Any, param: Parameter | None, ctx: Context | None
    ) -> tuple[t.Any, ...]:
        len_type = len(self.types)
        len_value = len(value)

        if len_value != len_type:
            self.fail(
                ngettext(
                    "{len_type} values are required, but {len_value} was given.",
                    "{len_type} values are required, but {len_value} were given.",
                    len_value,
                ).format(len_type=len_type, len_value=len_value),
                param=param,
                ctx=ctx,
            )

        return tuple(
            ty(x, param, ctx) for ty, x in zip(self.types, value, strict=False)
        )
```

### anchor src/click/types.py::DateTime (69 lines)
```python
class DateTime(ParamType[datetime]):
    """The DateTime type converts date strings into `datetime` objects.

    The format strings which are checked are configurable, but default to some
    common (non-timezone aware) ISO 8601 formats.

    When specifying *DateTime* formats, you should only pass a list or a tuple.
    Other iterables, like generators, may lead to surprising results.

    The format strings are processed using ``datetime.strptime``, and this
    consequently defines the format strings which are allowed.

    Parsing is tried using each format, in order, and the first format which
    parses successfully is used.

    :param formats: A list or tuple of date format strings, in the order in
                    which they should be tried. Defaults to
                    ``'%Y-%m-%d'``, ``'%Y-%m-%dT%H:%M:%S'``,
                    ``'%Y-%m-%d %H:%M:%S'``.
    """

    name = "datetime"

    formats: cabc.Sequence[str]

    def __init__(self, formats: cabc.Sequence[str] | None = None):
        self.formats = formats or [
            "%Y-%m-%d",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d %H:%M:%S",
        ]

    def to_info_dict(self) -> DateTimeInfoDict:
        return {"formats": self.formats, **super().to_info_dict()}

    def get_metavar(self, param: Parameter, ctx: Context) -> str:
        return f"[{'|'.join(self.formats)}]"

    def _try_to_convert_date(self, value: t.Any, format: str) -> datetime | None:
        try:
            return datetime.strptime(value, format)
        except ValueError:
            return None

    def convert(
        self, value: t.Any, param: Parameter | None, ctx: Context | None
    ) -> datetime:
        if isinstance(value, datetime):
            return value

        for format in self.formats:
            converted = self._try_to_convert_date(value, format)

            if converted is not None:
                return converted

        formats_str = ", ".join(map(repr, self.formats))
        self.fail(
            ngettext(
                "{value!r} does not match the format {format}.",
                "{value!r} does not match the formats {formats}.",
                len(self.formats),
            ).format(value=value, format=formats_str, formats=formats_str),
            param,
            ctx,
        )

    def __repr__(self) -> str:
        return "DateTime"
```

### anchor src/click/types.py::File.convert (44 lines)
```python
    def convert(
        self,
        value: str | os.PathLike[str] | t.IO[t.Any],
        param: Parameter | None,
        ctx: Context | None,
    ) -> t.IO[t.Any]:
        if _is_file_like(value):
            return value

        try:
            lazy = self.resolve_lazy_flag(value)

            if lazy:
                lf = _LazyFile(
                    value, self.mode, self.encoding, self.errors, atomic=self.atomic
                )

                if ctx is not None:
                    ctx.call_on_close(lf.close_intelligently)

                return t.cast("t.IO[t.Any]", lf)

            f, should_close = open_stream(
                value, self.mode, self.encoding, self.errors, atomic=self.atomic
            )

            # If a context is provided, we automatically close the file
            # at the end of the context execution (or flush out).  If a
            # context does not exist, it's the caller's responsibility to
            # properly close the file.  This for instance happens when the
            # type is used with prompts.
            if ctx is not None:
                if should_close:
                    ctx.call_on_close(_safecall(f.close))
                else:
                    ctx.call_on_close(_safecall(f.flush))

            return f
        except OSError as e:
            self.fail(
                f"'{format_filename(value)}': {e.strerror}",
                param,
                ctx,
            )
```
