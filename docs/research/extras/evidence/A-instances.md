# Part A: fresh sealed instances

`repoforge instance new --task <id> --seed <n>`; listing: `repoforge instance list` (`A/instance-list.txt`). Instances are under `examples/instances/`, are never counted and are not in `tasks/MANIFEST.json`. No model was called.

| instance | slots changed | structure = parent | new names absent from click and shipped tasks | reference | spec mutants killed | Lean certificates | two builds identical | nop | oracle | wrong solutions |
|---|---|---|---|---|---|---|---|---|---|---|
| `max-uses-i101` | 7 | yes (`29bd9d1160e8` both) | yes: max_size, size_floor, path_file | deterministic+search | 8/8 | 65/65 (mutant 4/4) | yes (16 files, `e25c5a640eb8`) | 0.0 | 1.0 | 0.91, 0.96, 0.11, 0.96 |
| `max-uses-i202` | 7 | yes (`29bd9d1160e8` both) | yes: size_limit, size_floor, tag_file | deterministic+search | 8/8 | 65/65 (mutant 4/4) | yes (16 files, `fa82d8e72de0`) | 0.0 | 1.0 | 0.91, 0.96, 0.41, 0.96 |
| `envvar-first-i101` | 2 | yes (`553be3fb625c` both) | yes: region_label, region_code | deterministic+search | 2/2 | 67/67 (mutant 2/2) | yes (16 files, `52ed2472717d`) | 0.0 | 1.0 | 0.94, 0.98 |
| `envvar-first-i202` | 2 | yes (`553be3fb625c` both) | yes: code_region, label_region | deterministic+search | 2/2 | 67/67 (mutant 2/2) | yes (16 files, `af3c608c9d7b`) | 0.0 | 1.0 | 0.94, 0.98 |

Determinism: each `new` runs the whole generation twice (spec, pipeline, contract, package) into separate folders and compares every package file except `repoforge-build.json`. Harbor ran on the first build.
Harbor: `harbor run -p <dir> -a nop|oracle -k 1 -o <out> --no-delete -y`; a wrong solution is the oracle run with that patch as `solution/patch.diff`. Rewards, score summaries and consoles: `A/<instance>/harbor/`.

## Slot changes

- `max-uses-i101` (seed 101): limit:max_uses: `3` -> `5`; limit:min_uses: `2` -> `4`; template:max_uses: `Option {option} was used {count} times; at most {limit} are allowed.` -> `got {count} characters or items, but at most {limit} are allowed.`; template:min_uses: `got {count} values, but at least {limit} are required.` -> `got {count} characters or items, but at least {limit} are required.`; keyword:max_uses: `max_uses` -> `max_size`; keyword:min_uses: `min_uses` -> `size_floor`; param:tag: `tag` -> `path_file`
- `max-uses-i202` (seed 202): limit:max_uses: `3` -> `4`; limit:min_uses: `2` -> `3`; template:max_uses: `Option {option} was used {count} times; at most {limit} are allowed.` -> `is longer than {limit} (got {count}).`; template:min_uses: `got {count} values, but at least {limit} are required.` -> `got {count} characters or items, but at least {limit} are required.`; keyword:max_uses: `max_uses` -> `size_limit`; keyword:min_uses: `min_uses` -> `size_floor`; param:tag: `tag` -> `tag_file`
- `envvar-first-i101` (seed 101): param:region: `region` -> `region_label`; param:zone: `zone` -> `region_code`; unchanged keyword:envvar_first (the specgen lexicon has no names for this rule)
- `envvar-first-i202` (seed 202): param:region: `region` -> `code_region`; param:zone: `zone` -> `label_region`; unchanged keyword:envvar_first (the specgen lexicon has no names for this rule)

## Side by side: `max-uses` and `max-uses-i101`

| | parent | instance |
|---|---|---|
| option | `-t` / `--tag` (`APP_TAGS`) | `-p` / `--path-file` (`APP_PATH_FILE`) |
| keywords | `max_uses`, `min_uses` | `max_size`, `size_floor` |
| limits (max, min) | 3, 2 | 5, 4 |
| message, too many | `Option {option} was used {count} times; at most {limit} are allowed.` | `got {count} characters or items, but at most {limit} are allowed.` |
| message, too few | `got {count} values, but at least {limit} are required.` | `got {count} characters or items, but at least {limit} are required.` |

Instruction excerpt, parent:

```python
import click

@click.command()
@click.option('-t', '--tag', multiple=True, envvar='APP_TAGS', max_uses=3, min_uses=2)
@click.option('--name')
def cli(tag, name):
    ...
```

Instruction excerpt, instance:

```python
import click

@click.command()
@click.option('-p', '--path-file', multiple=True, envvar='APP_PATH_FILE', max_size=5, size_floor=4)
@click.option('--name')
def cli(path_file, name):
    ...
```

## Limits

- `envvar-first` instances change only option and environment variable names: its keyword has no name in the lexicon (EX-D6). A model that knows the parent knows the keyword.
- Parameter names are two-word compounds (`path_file`, `region_label`); no single lexicon word is novel (EX-D5). They read less naturally than the parent's.
- A re-chosen message can fit less well: `max-uses-i101`'s usage error says "characters or items" and no longer names the option.
- `trim-value-min-size-value-regex` has no instances (EX-B1).
- Only two parents. Rule structure is identical by design, so instances measure memorised names and values, not new reasoning.
