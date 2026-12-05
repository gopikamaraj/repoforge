# Mark repeatable options with `...` in help output

The repository in `/app` is [pallets/click](https://github.com/pallets/click) at release 8.5.1, installed in editable mode. Change click's source code (`/app/src/click`) as described below.

## Background

An option declared with `multiple=True` can be given several times (`--tag a --tag b`), but its help row looks exactly like a single-value option's:

```
  --tag TEXT  Tag to apply.
```

Readers cannot tell that the option can be repeated. Click already writes `...` after a metavar when a parameter takes several values at once (`nargs`). Use the same marker for repeatable options.

## Required behaviour

The marker is three dots, `...`, placed directly after the metavar with no space.

1. **Repeatable options get the marker.** An option has `multiple=True` and takes a value; it is neither a flag (`is_flag`) nor a counter (`count=True`). Its metavar ends with `...`. This covers:
   - a metavar derived from the type: `--tag TEXT...`, `--count INTEGER...`;
   - a `click.Choice`: `--mode [fast|slow]...`;
   - an explicit `metavar=`: with `metavar="NAME"` the help row shows `--tag NAME...`. With `metavar="X Y"`, `nargs=2` and `multiple=True`, it shows `--pt X Y...`.
2. **Never more than one marker.** If the metavar already ends with `...`, nothing is added:
   - an explicit `metavar="ITEM..."` stays `ITEM...`;
   - an option with `nargs=2` and `multiple=True` and no explicit metavar shows `FLOAT...` (click already adds the marker for `nargs`), not `FLOAT......`.
3. **The metavar itself changes, not only the help text.** `Option.make_metavar(ctx)` returns the marked form (`"TEXT..."`, `"NAME..."`, `"[a|b]..."`), so the help row and anything else that builds on `make_metavar` (such as a custom help formatter) see the same text.
4. **Everything else stays as it is:**
   - options without `multiple=True`, including an explicit metavar with `nargs=2` (`--pt X Y` stays unmarked) and the existing `nargs` marker (`--point FLOAT...`);
   - flags and counters, even with `multiple=True`: `--verbose` and `--shout / --no-shout` show no metavar and no marker;
   - arguments: their usage forms (`[FILES]...`, `SRC...`) are unchanged;
   - parsing: repeated values are collected exactly as before.

## Constraints

- Keep all existing behaviour not covered above, and click's existing test suite passing.
- Do not add new dependencies.
