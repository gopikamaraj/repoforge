# Phase 1: decisions taken without the owner

Each entry: what was decided, why, and the conservative alternative rejected (if any). Phase 0's D1–D11 still apply unless overridden here.

## P1-D1. The worktree was created by this session, on the owner's instruction
At start `../repoforge-research-p1` did not exist. The session stopped (as the prompt requires) and reported it; the owner answered "you do it". The session then ran exactly the prompt's intended setup: `git worktree add ../repoforge-research-p1 -b research/phase1 ed328db` from `repoforge-research`. Nothing else in the other worktrees was touched.

## P1-D2. Own virtualenv, called by absolute path
Same as Phase 0 D1: `uv venv .venv` in this worktree plus `pip install -e .[dev] hypothesis libcst pyyaml pytest-cov coverage`. Commands call `.venv/Scripts/python.exe` directly. (A first baseline attempt through `uv run` + a bare `python` inside `capture.py` resolved to the system Python and failed at collection; it was discarded and re-run with the venv interpreter. The discarded output is not used anywhere.)

## P1-D3. The click clone is a local copy of Phase 0's research clone
`workspace/click-full` was cloned from `../repoforge-research/workspace/click-full` (no network), and that clone's remote-tracking branches (`origin/main`, `origin/stable`, `origin/parser-rewrite-1`) were fetched into it so the novelty check sees the same refs as in Phase 0. `workspace/click-pin` and `workspace/click-synth` are detached worktrees at the pin `cf19179`. `core.autocrlf=false` on the clone (Phase 0 blocker note). The Phase 0 worktree's clone was only read.

## P1-D4. Split rule (Stage 1.6)
44 in-scope behaviour-changing commits. The two Phase 0 `encodable` commits (`4271fe28`, `b36e3ede`) are forced into dev, because Stage 1.5 uses them to validate the harness. Of the remaining 42, a stratum (Phase 0 `missing`) with n ≥ 2 gets `max(1, round(14·n/42))` held-out commits; the single-commit strata are pooled and get the remainder (1). Draw: `random.Random(20261126).sample` per stratum in sorted order. Result in `evidence/split.json` (dev 30, held-out 14).

## P1-D5. Replay runs use a neutral pytest config
Each replay run (`src/repoforge/synth/replay.py`) uses `-c /work/pytest.ini` with only `addopts = -p no:cacheprovider`, not the commit's own config. Older click keeps its config in `setup.cfg` with `filterwarnings = error`, and under the image's Python 3.12 / pytest 9 that turns unrelated deprecation warnings into failures at both `P` and `C`, which would silently empty the fail-to-pass set. One config for every commit keeps the comparison between `P`, `C` and `P`+patch fair. (Phase 0's Harbor validation is unchanged: it still uses the pin's own config.)

## P1-D6. "No regression" excludes tests the commit itself breaks
A test of `P`'s suite counts as a regression only if it passes at `P`, fails on `P` + compiled patch, **and passes when `P`'s test files are run against `C`'s code**. A test that `C` also breaks (for example b36e3ede deletes the `'multiple' is not valid with 'is_flag'` expectation) is the intended behaviour change. Both lists are recorded per commit (`regressions`, `broken_but_also_broken_by_commit`).

## P1-D7. `activate` was pulled forward from Stage 3 into Stage 1
Replaying b36e3ede exposed that click ≤ 8.1 activates a flag without `flag_value` to `not default` (a random differential row declared `default=(True, True)` on a multiple flag; click gave `(False, False, False)` for three occurrences). The pin activates to `True`. The rule is therefore version-dependent and has to be a spec parameter. The `activate` op was added with the pin's rule as its default (so every Phase 0 spec keeps its meaning) and `not_default` for older commits. This is the harness-validation fix the prompt allows ("fix the harness or the bindings"); it was not a change of criteria.

## P1-D8. Platform lint lives in the bindings and gates both compile and replay
`click_bindings/lint.py`: for every parameter that has `read_source` ops, click's always-read sources (cli, env when declared, config, default) must all be read. A failing spec is rejected before compiling (`compile_feature` reports `platform-lint` as unresolved) or replaying (verdict `not-yet`, with the message). All 6 Phase 0 specs pass it. Both Stage 1 validation specs failed it on the first try (they omitted `default_map`): the lint did its job on its first day, and both specs were fixed in the spec, not the lint.

## P1-D9. No filesystem predicates (Stage 6.1)
The prompt lists filesystem predicates as Stage 6 work. Under the stopping rule they need ≥2 dev commits (or a named prerequisite of such commits), and the dev set has 0 commits whose behaviour change is a filesystem check (f40631ba touches `click.Path` but is behaviour-preserving under `p1_preserving.py`). They were therefore not added. A later phase with a repository that has path rules should revisit this.

## P1-D10. The help-record spec interpreter stops at the help record
`repoforge.ir.help` predicts `Option.get_help_record(ctx)`, the `(left, right)` pair, and not the formatted `--help` page (column wrapping, terminal width, section order). Every Stage 5 commit's behaviour change is visible in the record. Modelling `HelpFormatter` would add a second spec interpreter for layout that no dev commit needs (stopping rule).

## P1-D11. Behaviour-preserving check, and single-commit exceptions named by the prompt
- `scripts/research/p1_preserving.py` was applied to 8f300853 (as the prompt says) and also to a2456134, 26aa7bf3 and f40631ba. All four have an empty fail-to-pass set at `C` with the neutral config, so they are recorded as `behaviour-preserving` and leave the denominator (26 dev commits remain).
- `required` (a `validate` predicate) and conditional error fields (`FormatError.conditional`) unblock only 1b0e19f5. The prompt names this commit for Stage 6 ("conditional fields"), so it is treated as a named prerequisite, the same as 4271fe28's `choices.repr` in Stage 1. Recorded as catalogue row 14.

## P1-D12. Stage 7 contracts reuse Phase 0's pipeline with a new rule-kind map
The four Stage 7 tasks are written to `contracts/research-ir/<id>` and built into `tasks/research-ir/` exactly like Phase 0's. `scripts/research/pipeline.py` gained only:
- `RESEARCH_EVIDENCE_ROOT` and `RESEARCH_PIPELINE_SUBDIR` so the Phase 1 evidence lands under `docs/research/phase1/evidence/07`;
- the equivalence filter (Stage 2.6) and the kill-rate counters;
- `RULE_KIND` entries for the new operations: help_fragment → output-format, activate → parsing, declare_check → compatibility, merge → cross-parameter.

Phase 0's tasks had no declaration mutant before Stage 7, because no Phase 0 spec had a `declare_check`.

## P1-D13. Stage 7 attempt 1 failed for four reasons, all fixed at the cause (retry 1)
Attempt 1's evidence is kept in `evidence/07/attempt1/`.
1. **Equivalence filter too narrow.** It compared invocation outcomes only, so every help-record and declaration-check mutant was "equivalent" and filtered out before compiling (6 in option-example, 2 in envvar-default, 1 in envvar-first). `synth/mutants.py::equivalent` now also compares the declaration phase (`declare`) on every derived declaration and the help record on every derived help context.
2. **Spec interpreter error.** For `activate(env: flag_value_if_set)` on a boolean flag without `flag_value`, the interpreter used click 8.2's `not default` as the flag's own value even when the op says `unset_flag_value: true` (the pin's rule). The reference patch was right and the spec interpreter wrong: rows with `default=True` and a non-empty envvar expected `False`. The rule now follows `unset_flag_value`. The only replay spec that uses `flag_value_if_set` (17874977) sets `not_default`, so its meaning is unchanged.
3. **Guard cases dropped click's own checks.** `plain_feature` (the behaviour without the new keyword) dropped every `validate` op, including `click.Choice` membership. That is click's own behaviour and holds without the keyword, so a guard test expected success where click rightly errors. `plain_feature` now keeps checks that the declared type or attributes imply (Choice membership, `required=True`) together with their error.
4. **Instruction renderer.** `FIELD_WORDS` lacked `choices.repr` and `envvar` (KeyError). Added.
5. **Spec change for env-presence.** Per-flag `flip-activate-env` mutants compile to the reference patch: one keyword gates presence activation for every flag that sets it, so the per-flag difference cannot be written in code. Two changes followed. `mutants.py` now also emits one joint mutant (presence never activates). The env-presence spec gained the declaration rule "`env_presence=True` without an envvar raises TypeError" (human-authored; counts as the spec's retry 1). D7 was re-measured before rebuilding.
6. **Build environment.** `task build` refused `workspace/click-full` as dirty. `git diff --ignore-cr-at-eol` was empty: the 171 files differed only in line endings, left over from the clone being made before `core.autocrlf=false` was set. The files were restored with `git checkout -- .` in that scratch clone. It is this session's own clone, so no user data was involved.

## P1-D14. D7 among the Stage 7 tasks themselves
D7 is measured against every contract that existed before Stage 7, and the four candidates score at most 0.25 against them. Measured against each other, envvar-default scores exactly 0.5 against each of the other three. envvar-default is the interacting task the prompt asks for (env + activation + precedence + help), so its function set is by construction the union of the other three's {`Option.__init__` plus one function each}. The pair scores are recorded in `evidence/07/overlap.json` (`pairwise`) and the issue is listed in BLOCKERS. The task is kept rather than weakened, because dropping any one of its four concerns would break the prompt's definition of task 4.

## P1-D15. Post-freeze fix: core modules named the repository (full-suite failure)
The first Stage 10 full-suite run (`evidence/10-full-pytest-attempt1.txt`: 1 failed, 407 passed, 2 skipped, 1 xfailed) failed `tests/unit/test_contracts.py::test_core_never_mentions_a_specific_repository`. Phase 1 code had put the word "click" into `ir/` and `synth/` (comments and docstrings, plus the replay harness's clone path, Docker image and neutral pytest config). The cause was fixed, not the test:
- the three replay settings moved, byte-identical, to `adapters/click_bindings/replay_env.py`;
- the comments and docstrings now say "the library" or "the 8.2 line".

No logic changed. Checks: the research tests and `test_contracts.py` pass (104 passed). Re-replaying 4271fe28 gives an identical record except one timing field. The freeze-run record was kept, because the freeze-run evidence must not be rewritten. The frozen catalogue, interpreter logic and bindings are unchanged, so the held-out verdicts stand.
