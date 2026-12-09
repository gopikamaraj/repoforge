# RepoForge v1.9 preview — final report

Branch `preview/v1.9` (worktree `repoforge-v19`, from tag `v1.8.5-submission`), tagged `v1.9-preview` locally.
Records: `DECISIONS.md` (V19-D1 … V19-D27), `BLOCKERS.md` (B1 … B8), `PROGRESS.md`, `RESULTS.md`, `STAGE7.md`.

## Extensions

| extension | IR operation | status | gap unlocked (peer evidence) | Harbor-accepted tasks |
|---|---|---|---|---|
| E1 | `config_lookup` (a value from a configuration key or section) | done | `scn:inheriting-arguments-from-parent-parsers:1bcba855` | 6 |
| E3 | `default_rule`, mode `extend` (the declared default is the starting value) | done (other two modes left out, V19-D24) | `scn:setting-default-values-for-processed-options:b56b1ebb` | 5 |
| E5 | `parse(value_map)` (named values map to stored values) | done | `scn:support-foreign-enum-values:d2bf4eed` | 5 |
| E6 | `validate(suffix)` (allowed file extensions) | done | `scn:flag-value-file-completion-with-extensions:675750d2` | 4 |
| E2 | `pass_down` (group to subcommand) | blocked (B4): needs a two-level tokenizer in both interpreters and a new IR shape | its gaps are answered by E1 and set B | 0 |
| E4 | `message_override` | deferred (B5) | `scn:enforce-mandatory-individual-flags:42aec1a6` stays open | 0 |

Each done extension has interpreter semantics, case kinds, wrong-solution kinds, an instruction line, a hand-written
click binding, menu rules, a Lean operation with laws (core Lean, standard axioms) and its translation; Lean and Python
were cross-checked on fixtures and their wrong-solution specs with 0 disagreements. Counts are per task; a task can use
two extensions (`datafilename-config-key-config-section` uses E1 and E6).

## New accepted tasks

**19 of 19 built tasks ACCEPTED by Harbor** (full validation: oracle 1, nop 0, every wrong solution below 1, oracle
repeat, two identical builds, Lean). Per-task table with rewards: `RESULTS.md`. The contracts are in `examples/v19/`
(shown, not counted).

| run | chooser | ideas | ready | built | accepted |
|---|---|---|---|---|---|
| `v19-e1-code` | code | 5 | 5 | 5 | 5 |
| `v19-e5-code` | code | 5 | 5 | 5 | 5 |
| `v19-e1-model` | gemma4:31b | 5 | 2 | 2 | 2 |
| `v19-e3-code` | code | 5 | 5 | 5 | 5 |
| `v19-e3-model` | gemma4:31b | 5 | 2 | 2 | 2 |
| `v19-mix-code` | code | 15 | 13 | not built (B8) | – |
| `v19-mix` | gemma4:31b | 15 | 2 | not built (B8) | – |

Attach points of the accepted tasks: type-opt 8, type-multi 9, type-arg 2. Factory cells (family x interacting rules):
7 before (set B), 13 after. All 19 use an operation that no set-A or set-B spec has (`config_lookup`, `default_rule`,
`parse(value_map)`, `validate(suffix)`); by the card family of `repoforge variation cards`, which has no entry for these
operations, 0 are in a family new to sets A and B. Both measures are in `STAGE7.md`.

Pairwise distance (1 − Jaccard of IR operation elements): v1.9 with v1.9 min 0.1, median 0.364; with set A min 0.222,
median 0.545; with set B min 0.1, median 0.400 (set B with itself, for scale: min 0.1, median 0.333).
`repoforge variation cards` over sets A, B and v1.9: `VARIATION_CARDS_V19.md`.

Findings (V19-D26): the code chooser's spread narrows late in a run (13 ready mix specs in 3 cells); the model chooser
repeated forbidden or already-taken rule sets (2 ready of 15 mix ideas); 9 choices were stopped by Lean as partially
certified (`strip + split-env + value-map|extensions`, `default-extend + units`). No gate was loosened.

## Stage 7b (zod, jsoncpp): blocked (B7)

The menu, attach points and assembly are click's; zod's bindings compile only four hand-named surfaces, and jsoncpp has
no repository model or adapter. No surfaces were extracted, no specs made, no jsoncpp operations added. The page lists
both as "not supported yet" and refuses a job.

## Replays (no endpoint, no key)

| run | records | package files | differ |
|---|---|---|---|
| `v19-e1-model` | 23 | 52 | none |
| `v19-e3-model` | 22 | 52 | none |
| `v19-mix` | 31 | – (not built) | none |

The code-chooser runs make no model calls.

## Regression

`scripts/v19/regress.py --lean --kernel --packages` (`evidence/regress-final.json`): **identical to the v1.8.5 baseline**, exit 0. 324 spec outputs compared, 0 differences; 32 Lean modules regenerated and kernel-checked again, 1,993 certificates checked, none failed; 34 packages rebuilt with Docker, 34 identical. After the last code change (repository names moved into `adapters/`) the spec tier was run again: identical, 324 outputs (`evidence/regress-final-spec.json`). The 10 set-B tasks whose rendered tests or instruction differ from their committed files already differed in the baseline run at the tag; v1.9 changed none of them.

## Tests

Full unit suite (`pytest tests/unit`): **855 passed, 0 failed**. The run before the last fix had 854 passed and 1 failed: `test_core_never_mentions_a_specific_repository` caught repository names that Stage 8 had put in core and UI code; they now live in `adapters/page_repos.py`. Also run: `tests/research/test_setb.py` with the v1.9 create tests (33 passed), and the v1.9 tests per extension during the night (see PROGRESS). One timing test (`test_v19_create.py` block-2 build) failed once while a Harbor build loaded the CPU and passed on each rerun.

## Live page checks (Stage 8)

Local server (`scripts/v19/ui_serve.py`), Playwright (`scripts/v19/ui_check.py`):
- code chooser: create → "new spec ready: lowercasedcolornametype-config-key" (102 s, 5 gates passed) → first group of
  block 2 "Made live on this page (not counted)" → quick build **QUICK_OK** (259 s). Screenshots:
  `docs/v19/evidence/ui/ui-create-before.png`, `ui-create-result.png`, `ui-build-result.png`; record `ui-check.json`.
- model chooser: create stopped at "no_candidate" (4 answers refused by the choice gate). Screenshots:
  `docs/v19/evidence/ui-model/`.
- zod and jsoncpp: disabled, "not supported yet".
The check found four page defects, each fixed with a test (PROGRESS, Stage 8).

## VM

Not deployed: Stage 9 was skipped by the owner's decision (V19-D23, B6). No VM service or URL changed.

## What still needs you

- Stage 9 (VM preview): the VM's settings file, then the deploy and the Caddy allow-list for `create/start` and
  `create/cancel`.
- Decisions on the narrowed scope I chose overnight: E4 deferred (B5), Stage 7b not built (B7), mix runs not built (B8).
- Whether any v1.9 task should be counted (all are shown, not counted).

## Confirmations

Nothing was pushed; no remote was changed; no tag was moved (`v1.9-preview` is new and local). No settings file, URL,
key or header was opened, printed, logged or committed; replays used an empty settings file.
