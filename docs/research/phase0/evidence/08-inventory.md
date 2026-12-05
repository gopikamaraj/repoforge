# Stage 8: RQ6 feature inventory (`repoforge repo inventory`)

> **The hand labels were made by this Claude Code session acting as annotator, so they are subjective.**

## What was built

- `repoforge repo inventory --checkout <pin checkout> --package click --coverage-json <coverage.json>` (`src/repoforge/synth/inventory.py`, `cli.py` hook, D10).
- **Clusters:** one per public export of `click/__init__.py`, 64 in all. Each covers the export's definition span, including class methods.
- **Evidence per cluster:**
  - exists (AST at the pin);
  - reachable (re-exported);
  - documented (docstring, and the name appears in `docs/`);
  - covered (statements and branches executed, from coverage.py `--branch` on click's own suite);
  - stub markers (`raise NotImplementedError`, empty non-overload bodies, TODO/FIXME/XXX);
  - mentions (CHANGES.md occurrences, remote branch names).
- **Coverage run:** `scripts/research/stage8_coverage.py`.
  - It runs click's suite locally on Windows against `workspace/click-pin/src`, with `-o addopts= -m 'not stress'`. `tests/test_deprecations.py` is ignored because it needs installed package metadata.
  - Result: `2329 passed, 101 skipped, 1 xfailed` (`evidence/08/pytest-coverage.txt`). The report is `evidence/08/coverage.json`.
- **Status rules** (explicit, in order):
  1. absent: not defined;
  2. partial: stub markers, or 0 < coverage < 0.5;
  3. untested: coverage 0;
  4. implemented: reachable and coverage ≥ 0.5.

**Collector bugs found and fixed during the run:**
- Constants are annotated assignments (`BOOL: t.Final = ...`), so the first pass reported 6 as *absent*.
- `@overload` stubs were taken instead of the real definition, so the first pass reported `command`, `group`, `prompt`, `edit`, `progressbar` and `get_current_context` as *untested*.

Both bugs were fixed in the collector, not in its output.

## Result at the pin: {'implemented': 55, 'partial': 9}

**Agreement with 40 hand labels: 31/40 = 78%.**

- All 40 hand labels are `implemented`. 8.5.1 is a release, and every sampled export is a complete feature.
- Every disagreement is the rule flagging `partial` where the annotator saw a complete feature.
- **Two causes:**
  - **Platform-dependent coverage.** Terminal, editor and launcher functions are skipped on this Windows run: `clear`, `edit`, `launch`, `pause`, `get_app_dir`, plus the prompt-only decorators.
  - **A comment flagged as a stub** (`XXX` in `Parameter`).
- A single-class sample makes chance-corrected agreement (kappa) undefined. With 9 of 9 rule flags wrong, **the precision of `partial` is 0** on this sample.

**What this shows:**
- The rules cannot be validated at a release pin: there are no absent or stub features to find.
- Phase 1 should calibrate at pins *before* known features landed (for example, the RQ1 commits' parents), or on synthetic removals.
- Coverage should come from the Linux verifier image, not a Windows host.
- TODO/XXX should count as a stub only inside otherwise-empty bodies.

## The 40 labelled clusters

| Cluster | Rule status | Hand label | Agree | Coverage | Stub markers | Why the annotator disagrees |
|---|---|---|---|---|---|---|
| `CommandCollection` | partial | implemented | no | 0.26 | - | complete and documented; lightly tested (merging sources is a small feature) |
| `Parameter` | partial | implemented | no | 0.97 | marker at line 2333 | the 'XXX' at line 2333 is an explanatory comment about the default, not a stub |
| `clear` | partial | implemented | no | 0.25 | - | complete; tests are terminal/platform dependent and skip on this Windows run |
| `confirmation_option` | partial | implemented | no | 0.08 | - | complete decorator; its prompt path is exercised only with input |
| `edit` | partial | implemented | no | 0.11 | - | complete; needs an editor, so tests skip on this run |
| `get_app_dir` | partial | implemented | no | 0.08 | - | complete; per-OS branches, only the Windows branch runs here |
| `launch` | partial | implemented | no | 0.33 | - | complete; opens a file/URL, untestable without a desktop |
| `password_option` | partial | implemented | no | 0.14 | - | complete decorator; prompt-only path |
| `pause` | partial | implemented | no | 0.21 | - | complete; no-op unless attached to a TTY |
| `Abort` | implemented | implemented | yes | 1.00 | - |  |
| `Argument` | implemented | implemented | yes | 0.90 | - |  |
| `BOOL` | implemented | implemented | yes | 1.00 | - |  |
| `BadArgumentUsage` | implemented | implemented | yes | 1.00 | - |  |
| `BadOptionUsage` | implemented | implemented | yes | 1.00 | - |  |
| `BadParameter` | implemented | implemented | yes | 0.86 | - |  |
| `Choice` | implemented | implemented | yes | 1.00 | - |  |
| `ClickException` | implemented | implemented | yes | 1.00 | - |  |
| `Command` | implemented | implemented | yes | 0.94 | - |  |
| `Context` | implemented | implemented | yes | 0.97 | - |  |
| `DateTime` | implemented | implemented | yes | 0.92 | - |  |
| `FLOAT` | implemented | implemented | yes | 1.00 | - |  |
| `File` | implemented | implemented | yes | 1.00 | - |  |
| `FileError` | implemented | implemented | yes | 1.00 | - |  |
| `FloatRange` | implemented | implemented | yes | 1.00 | - |  |
| `Group` | implemented | implemented | yes | 0.96 | - |  |
| `HelpFormatter` | implemented | implemented | yes | 0.95 | - |  |
| `INT` | implemented | implemented | yes | 1.00 | - |  |
| `IntRange` | implemented | implemented | yes | 1.00 | - |  |
| `MissingParameter` | implemented | implemented | yes | 0.81 | - |  |
| `NoSuchCommand` | implemented | implemented | yes | 1.00 | - |  |
| `NoSuchOption` | implemented | implemented | yes | 1.00 | - |  |
| `Option` | implemented | implemented | yes | 0.95 | - |  |
| `ParamType` | implemented | implemented | yes | 0.97 | - |  |
| `ParameterSource` | implemented | implemented | yes | 1.00 | - |  |
| `Path` | implemented | implemented | yes | 0.98 | - |  |
| `STRING` | implemented | implemented | yes | 1.00 | - |  |
| `Tuple` | implemented | implemented | yes | 1.00 | - |  |
| `UNPROCESSED` | implemented | implemented | yes | 1.00 | - |  |
| `UUID` | implemented | implemented | yes | 1.00 | - |  |
| `UsageError` | implemented | implemented | yes | 1.00 | - |  |
