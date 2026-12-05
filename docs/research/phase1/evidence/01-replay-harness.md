# Stage 1: the commit replay harness (a mechanical encodability check)

Phase 0's RQ1 verdicts were one annotator's judgement. Stage 1 replaces them with a check code runs.

## What the harness does

- **Code:** `src/repoforge/synth/replay.py` (library) and `scripts/research/replay.py` (CLI).
- **Records:** one JSON record per commit in `evidence/replay/<sha8>.json`.
- **Artefacts:** under `workspace/replay/artifacts/<sha12>/` (git-ignored): the generated `test_spec.py`, `compiled.diff` and `compile-log.txt`.

For a commit `C` with parent `P` and a replay spec `S` (`specs/click/replay/<sha8>.ir.yaml`; `repo.commit` names `C`):

| Step | What runs | Pass condition |
|---|---|---|
| Faithful | `S`'s generated tests (derived cases plus 20 differential rows), at `C` and at `P` | all pass at `C`; at least one **behaviour** test (not `test_guard_*`) fails at `P` |
| Fail-to-pass set | the files `C` added or changed under `tests/`, run at `C`, and at `P` with those files overlaid from `C` | f2p = passes at `C` and does not pass at `P` (computed, never chosen) |
| Compile | `S` through the click bindings onto `P`'s sources (Phase 0's search, `P` as the pristine tree) | a patch is produced (otherwise `no-binding`, `binding-unresolved-at-parent` or `search-exhausted`) |
| Complete | on `P` + patch: the f2p tests (with `C`'s test files overlaid), `S`'s own tests, and `P`'s full suite | every f2p test passes, every spec test passes, and no regression (P1-D6) |

- **Verdicts:**
  - `encodable` = faithful and complete;
  - `faithful-only` = faithful, plus the reason completeness failed or could not be checked;
  - `not-yet` = not faithful, or rejected by the platform lint.
- **Execution:** every run is in Docker on Linux, in image `research-click-env:8.5.1` (Python 3.12.16, pytest 9.0.2).
  - It runs on a copy of a cached detached worktree of the commit (`workspace/replay/co/<sha12>`, cloned from `workspace/click-full`), with `PYTHONPATH=<copy>/src`.
  - It uses a neutral pytest config (P1-D5) and no network.
  - Containers are named `research-replay-<uuid>`.
  - Runs are cached by the hash of the commit, patch, overlay, generated tests, targets, image and config (`workspace/replay/runs/`).
- **Platform lint** (P1-D8): a spec that omits a source click always reads is rejected before anything runs.

## Validation on Phase 0's two encodable commits (Stage 1.5)

Both must come out `encodable`. Both do:

| Commit | Parent | Spec tests (at C / at P) | Behaviour tests failing at P | C's fail-to-pass | Compile (tries, holes) | f2p on P+patch | P suite: base → patched | Regressions | Broken by C too | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| `4271fe28` choice fail | `17874977` | 30 pass / 29 pass + 1 fail | 1 (`test_api_get_invalid_choice_message_outsider_c006`) | `tests.test_types::test_choice_get_invalid_choice_message` | 1 try; 1 hole, deterministic | 1/1 pass | 613 → 613 passed | 0 | 0 | **encodable** |
| `b36e3ede` multiple flags | `d34d31f6` | 31 pass / 31 fail | 31 (declaring `is_flag` + `multiple` raises TypeError at P) | `tests.test_defaults::test_multiple_flag_default` | 4 tries; 3 holes (2 deterministic, 1 search) | 1/1 pass | 583 → 582 passed + 1 failed | 0 | 1: `test_invalid_flag_combinations[...'multiple' is not valid with 'is_flag'...]`. C deletes this expectation. | **encodable** |

**The compiled patch for b36e3ede is the real fix.** It has the same two hunks as the upstream diff:
- it removes the `if self.multiple and self.is_flag: raise TypeError(...)` guard;
- it adds a `()` default for a multiple flag without a declared default.

How it got there:
- The guard was found deterministically. Declaring the fixture at `P` raised exactly that message, and the binding looked up the `raise` with that literal (`change_bindings.relax_units`).
- The default entry was found by the search, on try 4. The candidates were: no edit, or after each top-level statement of `Option.__init__` that mentions `self.default`. The "no default declared" expression is the local `default_is_missing`.

## What it took to get there (fixes to causes, in order)

1. **Spec error (both specs), caught by the new lint.** Both specs first read only `cli` and `default`. Click always reads `default_map`, so 3 and 11 differential rows failed at `C`. This is Phase 0's surprise 1 again. The platform lint (Stage 2.5, pulled forward) now rejects such specs with a clear message. Both specs were fixed by adding `read_source(config)`.
2. **Generator bug.** The differential table gave a *multiple* flag a scalar `default_map` value. `differential_rows` now gives multiple flags lists of activations. Phase 0 specs have no multiple flags, so their rows are unchanged.
3. **Interpreter gap: version-dependent flag activation (P1-D7).**
   - In click ≤ 8.1, a flag without `flag_value` activates to `not default`. One random row declared `default=(True, True)`, and click at `C` gave `(False, False, False)` for `--force --force --force`.
   - The pin activates to `True`.
   - The `activate` op (catalogue change #1) makes the rule a spec parameter.
4. **Binding:** two fixture params were rejected by the same guard, so the relax units are de-duplicated by message. The default-table entry is de-duplicated too.

None of these touched a replay criterion, an upstream test, or a generated file.

## Fail-to-pass computation, checked by hand once

For `4271fe28`, `tests/test_types.py` from `C` has 39 tests. At `P` with `C`'s file overlaid, exactly one fails: `test_choice_get_invalid_choice_message` (AttributeError). That is the single f2p test. For `b36e3ede`, `C` changes `tests/test_defaults.py` (adds `test_multiple_flag_default`) and `tests/test_options.py` (deletes one parametrisation). The deleted case cannot be f2p, and the added test is the only f2p test.

## Dev / held-out split (Stage 1.6)

The split is in `evidence/split.json` (`scripts/research/p1_split.py`, seed 20261126, rule in P1-D4).

| | Count |
|---|---|
| In-scope behaviour-changing commits | 44 (46 minus `831c8f09` command-dispatch and `f2e579ab` completion) |
| Dev | 30 (including the 2 harness-validation commits) |
| Held-out | 14: help-render 6, flag-activation 3, declaration-check 1, fs-predicate 1, prompt 1, shared-destination 1, singletons 1 |

The held-out commits are `c53d3732 607316f9 bb7be1f6 1c20dc6e 06847da9 9caedb92 1a4d8c1b 06b15883 28082793 662a30e4 3d029e03 2cc7244b 8967b81b ffebd597`. Their diffs and tests stay closed until Stage 8 (see PROGRESS.md).

Held out from the prompt's named targets, so they are replayed only in Stage 8:
- Stage 2: `1c20dc6e`;
- Stage 3: `bb7be1f6`, `06847da9`, `9caedb92`;
- Stage 4: `ffebd597`.
