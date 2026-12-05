# Stage 5: help records

The `help_fragment` op (catalogue rows 11–12) covers:
- slots: names, help, extra, hidden;
- extra keys: envvar, default, required, attr;
- `name_order`, `dedent`, `label_separator`, `settings_order`, `default_from`, `render`.

The oracle is `repoforge.ir.help`, and it predicts `get_help_record(ctx)` only (P1-D10). Tests are generated twice, once on the decorated command and once on a directly constructed `click.Option`.

| commit | verdict | spec tests | at P | upstream f2p | tries | note |
|---|---|---|---|---|---|---|
| 61f8101f | **encodable** | 55 | 4 failed | 1 | 1 | empty-string default branch |
| bf1e8be9 | **encodable** | 30 | 1 failed | 1 | 1 | flag default from default_map |
| 00393594 | **encodable** | 35 | 4 failed | 0 | 1 | deprecation label separator |
| 2c70a0c1 | **encodable** | 36 | 1 failed | 0 | 1 | cleandoc in Option |
| 271effb3 | **encodable** | 51 | 4 failed | 8 | 1 | new `get_help_spec` method |
| 144f3701 | faithful-only | 17 | 1 failed | 1 | – | no-binding: Option.show_default over Context.show_default needs a two-site change |
| 684b3f5b | faithful-only | 27 | 26 failed | 17 | – | no-binding: `help` keyword on Argument |
| 26aa7bf3 | behaviour-preserving | – | – | empty | – | |

Not attempted before the freeze. These are the gaps, judged from each commit's own diff; dev commits may be read.

| commit | gap | class |
|---|---|---|
| 405a5481 | `help` moves to `Parameter` (info dict, Argument help): same binding gap as 684b3f5b | binding gap |
| 047adef2 | order of the implicit help option's names (`Command.get_help_option_names`) | IR gap: the implicit `--help` option is not a declared parameter |
| 0b7a9acc | help option customisable from its decorator | IR gap (implicit help option) |
| f2ae6799 | Enum choices: the default is rendered as the member name | IR gap: Enum-valued choices are not in the value domain |
