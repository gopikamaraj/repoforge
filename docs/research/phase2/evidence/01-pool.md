# Stage 1: a fresh held-out pool and the blind protocol

## The pool (`scripts/research/p2_pool.py`, output `pool.json`)

Query, over the same history as Phase 0 (ancestors of the pin `cf19179`, click 8.5.1; P2-D3):

```
git -C workspace/click-full log --no-merges --format=%H%x09%as%x09%s cf19179 -- \
    src/click/{core,parser,types,decorators}.py click/{core,parser,types,decorators}.py
```

A commit survives when it:
- is not one of Phase 0's 50 selected commits (every commit Phase 0 or 1 examined is among them);
- changes a non-test `.py` file under `src/click/` or `click/` by more than whitespace (`git show --numstat -w`);
- has no subject marking it docs-, typing-, tests- or release-only (Phase 0's DROP regex).

| | count |
|---|---|
| survivors before the keyword filter | 398 |
| with Phase 0's keyword filter (uncapped) and a parent at click ≥ 8.0 | **27** |
| with the keyword filter and a parent at click < 8.0 | 86 |

27 ≥ 24, so **filter A (Phase 0's keyword filter, without its cap) applies** (P2-D5). The click version at each parent comes from its packaging metadata (`pyproject.toml` `version =`, else `__version__` in `(src/)click/__init__.py`, else `setup.cfg`/`setup.py`); the nearest CHANGES heading is recorded as a cross-check in `pool.json`.

Most of the 27 modern commits are click 8.0 development commits (parent version `8.0.0.dev`, `8.0.dev` or `8.0.0a2`): Phase 0 took the newest 50 survivors, so the rest of the ≥ 8.0 population is older. Two are later (8.1.4.dev0, 8.5.0.dev).

## Scope, from the message and CHANGES entry only

`scripts/research/p2_read.py` saved exactly what was read for each commit (`01/read/<sha8>.txt` for the modern pool, `01/read-era/<sha8>.txt` for the older one): the full commit message and the lines the commit adds to `CHANGES.rst`/`CHANGES.md`. No diff, test or source of any pool commit was opened. The marks and their reasons are in `scripts/research/p2_batches.py` and `batches.json`.

**Modern pool: 20 in scope, 7 out of scope.**

| out of scope | reason |
|---|---|
| 21a68bd1 add pass_meta_key decorator | passes a key from `Context.meta`: context plumbing |
| 3f17cd89 support passing a list of commands to Group | command dispatch |
| 89349070 add an ExitStack to the context | context resources |
| c4659126 add command_class and group_class to Group | command dispatch |
| dee49e50 add Context.formatter_class | context plumbing |
| ca4e4d96 add Command.context_class | context plumbing |
| 5bbe6b49 add repr to Command | not parameter behaviour |

Borderline commits were put **in** scope (the conservative direction for a coverage measurement): 9f9b149e (`@custom_version_option`, an option whose behaviour is its callback's output), 27ec9387 (difflib suggestions for an unknown option), a2b13e9b (a context's `show_default` inherited from its parent), 05c38db2 (option callback on a prompted value).

## The batches (`batches.json`)

In-scope modern commits sorted by full sha, shuffled with `random.Random(20261127)`, cut into three batches of `floor(20 / 3) = 6`. The 2 commits left over (e79c2b47, 1cb86096) stay blind and are not measured (reserve, P2-D6).

| batch | commits (parent version) |
|---|---|
| **B1** | 985ca165 show help text with invalid default (8.0.1.dev0); 94cc293e correct interaction of default=tuple with multiple=True (8.0.0.dev); e389b5ee suggest renaming option from 'name' to '--name' (8.0.0.dev); 9f9b149e Add `@custom_version_option` (8.5.0.dev); 3d3ea9c6 nargs=-1 works with envvar (8.0.0.dev); d314f45b add ability to provide non-flag option without value (8.0.0.dev) |
| **B2** | 05c38db2 option callback is invoked when validating prompt value (8.0.0a2); 75b708a1 add open intervals to FloatRange (8.0.0.dev); af24c8de context distinguishes the source of a parameter (8.0.dev); f1a41de4 show boolean flag name for default (8.0.0.dev); a2b13e9b context.show_default defaults to parent context (8.0.0.dev); 27ec9387 use difflib to suggest possible long option names (8.0.0.dev) |
| **B3** | 6d64ca5d path type supports pathlib (8.0.0a2); b4df3b9c Add `cls` to signature of `argument` and `option` (8.1.4.dev0); 25a88794 handle default=None for nargs and multiple (8.0.0.dev); 32eec714 show_default string is shown if default is None (8.0.0a2); 83af9bb5 argument with nargs=-1 and envvar prefers command line value (8.0.1.dev0); 7de47088 flag option with duplicate names raises ValueError (8.0.0.dev) |

**Era-stress batch** (parents at click < 8.0; reported, not targeted). The older pool was shuffled with the same seed and read in that order until 8 in-scope commits were found (16 read, 8 out of scope: group callbacks, Python 2 console, command short-help width, completion, context objects, vendoring, group arguments, docs):

38b3b415 alternative prefix chars (0.1); 1ac1fb35 help text for dynamic default values (7.0-dev); f7c124ed tuple types (4.0-dev); 2be59231 Float Range (7.0-dev); 5381d65d callback evaluation order (0.5.1); 81930b58 count support and int ranges (0.2); 2e8354a8 nargs in other places (0.1); 02ea9ee7 choices listed in the prompt (7.0-dev).

## The blind protocol (used in Stages 3, 6 and 8)

1. Write each spec from `01/read/<sha8>.txt` only (message + CHANGES entry). The record of what was read is that file.
2. Replay it on the frozen code. Record the **first-attempt** verdict.
3. **Black-box repair, at most 2 rounds.** Allowed: run the spec's generated tests at C and at P, and look at pass/fail and observed outputs. Not allowed: C's diff, C's tests, C's source. Revise the spec and replay. Record the **repaired** verdict.
4. Commit all verdicts. Only then open the diffs and classify each non-encodable commit as IR gap, binding gap, version gap, or spec error that survived repair.
5. The batch is then dev, for good.

First-attempt minus repaired is the spec-authoring error rate; the repaired verdict is the catalogue's coverage. Both are reported. "In-family" means the commit's capability is in the catalogue at the freeze, judged from the message before the replay and confirmed or corrected after opening the diff; both judgements are recorded.
