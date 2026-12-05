# Phase 2: decisions taken without the owner

Each entry: what was decided, why, and the conservative alternative rejected (if any). Phase 0's D1–D11 and Phase 1's P1-D1–P1-D15 still apply unless overridden here.

## P2-D1. Own virtualenv and own click clone, both local
`uv venv .venv` in this worktree plus `uv pip install -e .[dev] hypothesis libcst pyyaml pytest-cov coverage` (same as P1-D2). `workspace/click-full` was cloned from Phase 1's research clone (`../repoforge-research-p1/workspace/click-full`, read only, no network) with `core.autocrlf=false`, and that clone's remote-tracking branches were fetched in so history queries see the same refs. The research image `research-click-env:8.5.1` (built in Phase 0) is reused unchanged.

## P2-D2. The replay CLI takes `--out`
`scripts/research/replay.py` writes to `docs/research/phase1/evidence/replay` by default (so Phase 1's commands still reproduce Phase 1's layout). Phase 2 always passes `--out docs/research/phase2/evidence/<stage>/...`, so no Phase 1 record is overwritten. Each record now also carries `code_head` (this worktree's HEAD at the time of the run). The replay run cache (`workspace/replay/runs/`) started empty in this worktree, so every Phase 2 run up to the first cache hit is a real Docker run.

## P2-D3. The fresh pool uses Phase 0's history range
The pool query covers the ancestors of the pin `cf19179` (click 8.5.1), exactly Phase 0's range, plus `decorators.py` (the prompt adds it). The 28 commits after the pin on `origin/main` are not used: Phase 0 and 1 never looked past the pin, and keeping one population keeps the phases comparable.

## P2-D4. A candidate regression must reproduce before it counts
The first baseline replay of 00393594 (Phase 1: encodable) came out faithful-only: one "regression", `tests.test_utils::test_echo_via_pager[test5-cat ]`, on a patch that only changes the help-label separator in `Option.__init__`. The full test suite was running on the same machine at the same time, and the pager test spawns `cat`. The run cache would have kept that one failed run forever. The harness now re-runs the test modules of every candidate regression twice on P + patch, uncached. A test stays a regression if it fails in **either** re-run; only a test that passes in both is recorded as `not_reproduced` (in `complete.regression_reruns`). The criterion (a test the patch breaks is a regression) is unchanged; one-off failures that do not reproduce are no longer counted. The conservative alternative (count every one-off failure) was rejected because it makes a verdict depend on machine load, and the cache freezes that.

## P2-D5. Pool filter A (keyword filter kept)
The keyword-filtered pool with a parent at click ≥ 8.0 has 27 commits, at least the prompt's 24, so the keyword filter was kept, as the prompt's rule says. The threshold is applied before scope marking (the prompt's order), so the in-scope pool is smaller (20).

## P2-D6. Batches of 6; 2 commits held in reserve
20 in-scope commits cut into three equal batches give 6 each. The two left over (e79c2b47, 1cb86096) are neither measured nor opened. Adding them to a batch would make batches unequal; dropping the equal-size rule was rejected.

## P2-D7. Era baselines are calibrated black-box against release tags
Release source code contains the changes of not-yet-measured blind commits (B1–B3 are 8.0-era commits). Reading `core.py` at a release tag would open those changes indirectly. The era baselines are therefore derived only from CHANGES text (allowed for blind commits) and from running generated tests against release tags in Docker and looking at pass/fail and outputs, the same black-box access the blind protocol's repair rounds allow. No release source was read in Stage 2.

## P2-D8. A spec's target version is the release its commit ships in
The package version at a development commit is often the previous release (9caedb92 reads `8.2.1` but is the commit that turns 8.2.1's flag semantics into 8.2.2's). The era should be that of "the release it leads to". The target version is therefore the **lowest release tag that contains the commit** (`git tag --contains`, release-shaped tags only; fallback: the package version). This is history metadata, not the commit's content, so it is also available for blind commits. With this convention the meaning-preserving migration of Phase 1's 17 dev specs needs explicit era deltas in only one spec (6c4a77ba, whose sentinel change was reverted before 8.3.0), against eight specs with deltas under the package-version convention.

## P2-D9. Two migration modes, both scripted (`scripts/research/p2_migrate.py`)
- **preserve** (Phase 1's dev replay specs, in place): meaning-preserving. A rule the spec left out used to mean the pin's rule; the migration states it explicitly where the pin's rule differs from the era's, drops it where it equals the era's, and then drops every remaining delta the interpreter cannot observe (the mutant equivalence filter over derived cases, 1000 seeded random rows, declaration and help cases). The replay verdicts must not change.
- **native** (Phase 1's held-out specs, which are dev now): written to `specs/click/p2-dev/`, leaving the blind originals untouched. Every explicit activation value is dropped, because in those specs each one named an era's rule (the prompt's "replace the per-commit enum values with era rules"); the dropped values are recorded in each spec's header. Nothing else in the spec changes.
The schema stays backward compatible: specs without `target` mean the pin, and explicit values are still accepted as deltas.

## P2-D10. Era table, derived from the laws
Seven eras: 7 (< 8.0, era-stress only), 8.0, 8.1, 8.2 (8.2.0–8.2.1), 8.2.2, 8.3 (8.3.0–8.3.2), 8.3.3 (8.3.3 to the pin). The prompt's example boundaries (8.0, 8.1, 8.2, 8.3+) were refined where a release behaved differently on the probes: 8.2.2 (activation, sentinel, envvar, unset non-boolean default, default_map True) and 8.3.3 (sentinel scope). Five new rule values were needed and were added to the interpreter, each from a failing law: env `raw` (8.0/8.1 non-boolean flags take envvar text verbatim), `unset_default: false` (8.2.2), `config_true: flag_value` (8.2.2), `settings_combine: or` (8.0 ORs Option and Context show_default), and `flag_type_from_value` (era 7 does not type non-boolean flags by flag_value). Era 7 keeps one known gap: `multiple` with a `default_map` list raises a composite-type TypeError at 7.1.2 (14 of 52 defaults-probe tests). It is recorded and not fixed (era-stress is reported, not targeted).

## P2-D11. Stage 5 adds prompts, not callable defaults
Stage 5's in-family sweep found two candidate capabilities each motivated by dev commits: prompts (a6e0d293, 607316f9; plus 985ca165's prompt half) and callable defaults. Only prompts met the stopping rule with a shared mechanism (one op, one era rule pair, law 15/15 over releases). The callable-default commits need different things (call-at-help-time vs call-at-resolve-time), so they did not count as two commits for one entry. They stay candidates for the Stage 7 extension protocol, which has its own rule.

## P2-D12. The replay harness is layout-aware (pre-`src/` commits)
Click moved its package to `src/` in 7.1 (early 2020). B2's af24c8de (an 8.0 *development* commit of 2019) crashed the harness: `compile_feature` read `src/click/core.py`. This is a measurement failure, not a replay verdict, so the harness was fixed before B3:
- `compile.src_root` / `compile.actual_path` map the bindings' `src/click/...` paths to `click/...` when the checkout has no `src/`;
- `read_pristine` reads a missing binding file as empty;
- the local search copies the package root (without tests/docs);
- `git_diff_patch` writes the actual paths;
- the Docker run sets `PYTHONPATH` to `/tmp/r/src` or `/tmp/r`;
- the declaration probes use the same root;
- the checkout cache tests for `.git`, not for `src/`.
No replay criterion changed. Re-replays (`evidence/06/P2-D12/`):
- **af24c8de** now runs: 33 spec tests fail at both C and P. Black-box reading of the outputs gives two causes. The commit's `get_parameter_source` returns plain strings, and the renderer's `.name` expects the 8.0.0 enum: the commit predates its own release's API (version gap, pre-release API). The commit also has no DEFAULT_MAP source (spec error). The renderer was **not** changed: it is right for the target era, and the stopping rule does not cover a one-commit API drift.
- **81930b58** (era-stress, 2014) runs too, then fails at import: `click.testing` does not exist yet. The rendered tests' API is a version gap of era < 2.0, recorded and not fixed (era-stress is reported, not targeted).
B2's committed verdicts are unchanged (they were spent blind); the re-replays are dev evidence.

## P2-D13. One core `extension` op; packages plug in through hooks
The prompt asks for one directory per extension. A pydantic discriminated union is closed, so each extension cannot add its own `op` literal without editing the core schema every time. The core therefore gains **one** op, `extension` (`ext`, `param`, `args`), whose `args` the named package validates.

Every core consumer calls the package's hooks. Each hook defaults to "no change", so features without extension ops behave exactly as before:
- the interpreter (`raw`, `convert`);
- the help-record spec interpreter (`help_items`, `owns_default`/`default_text`);
- the deriver (`samples`, `cli`, `derive`), and the plain feature, which keeps extension ops;
- the mutant generator (`mutations`; args listed in `LIBRARY_RULES` change on every op of the extension at once, because they state one library rule);
- the instruction (`rule_line`);
- the renderer (`PREAMBLE`, `default_literal`, and the declaration probe uses the preamble too);
- `units_for` (the adapter module's `units`).

The cost is one level of indirection. The gain is that an accepted extension never changes the core again, and the registry (`NAMES`) is the list of accepted extensions.

Choice (cap 4): `count_value` (3d029e03) and `callable_default` (28082793). They follow the prompt's preference list (count values, callable defaults), and both are singletons of the dev set with an IR-gap class. Filesystem predicates (06b15883) were not taken. Its diff also rewrites three error messages, and a third task would not fit the time box. Prompts are already a catalogue op (Stage 5).

Disclosure: B3's commit messages were read in Stage 1 for scope marking (`evidence/01/read/`); they were not re-read for this choice.

## P2-D14. The finer D7 measure: changed-line Jaccard, threshold 0.5 (fixed before measuring)
Stage 9 asks for a rule-level or changed-line-level duplicate measure alongside the function-level one. **Changed-line level** was chosen because it applies to every contract, including Step 2's hand-made ones, which have no IR spec to compare rules with.

Each changed line of a reference patch becomes one element, `file::enclosing function::+|-::text`:
- the text has its whitespace collapsed;
- blank and comment-only lines are dropped;
- every identifier that is new to the patch is replaced by `<new>`. An identifier is new if it appears in the patch's added lines and nowhere in the file before the patch, for example the task's new keyword.

With that substitution, two tasks that make the same edit under different keyword names still match. The function-level measure is kept unchanged (`repoforge.packaging.variation`).

The duplicate threshold is **0.5**, the same as D7, and is fixed here before any pair is scored. A task is a duplicate under the finer measure if its changed-line Jaccard with an existing task is ≥ 0.5. Both measures are reported for every pair (`scripts/research/p2_d7.py`, `evidence/09/d7.json`).

## P2-D15. envvar-default is excluded (kept, not deleted)
The changed-line measure (P2-D14) separates envvar-default from two of its three Phase 1 siblings: 0.174 against env-presence and 0.08 against option-example. Against **envvar-first** it scores **0.652**, at or above the 0.5 fixed in P2-D14. Its precedence edit repeats envvar-first's, a guarded `Parameter.consume_value` block under a different keyword. So it is still a duplicate, and it is marked excluded in `docs/research/phase2/excluded-tasks.json`, as together-with was in Phase 0. The contract and task package stay, unedited.

together-with (Phase 0, function level 0.5) scores 0.094 at changed-line level. Its exclusion is not lifted: a decision taken under a fixed threshold is not revisited because a later measure is kinder. The number is reported.

The surviving envvar-default mutant m1 is **equivalent as compiled**, shown with the interpreter (`scripts/research/p2_survivor.py`, `evidence/09/survivor.json`):
- The IR mutant is distinguishable: on `--color` with `default_map={'color': False}` the spec gives `always` and the mutant `False`. No deriver case is missing, since that case is in the generated tests (`cli-and-config`).
- The compiled patch emits the flipped order in a second block with the same guard as the first, so the second block is unreachable.
- The feature that code realises is equivalent to the spec on 1,052 compared observations.

So no test can kill it. The real gap is in the binding, which emits unreachable code for per-option orders under one shared keyword. Changing the binding would turn the killed m2 into "no binding", which would make the Phase 1 mutant table worse, so it is recorded instead (Phase 3).

## P2-D16. Core modules name no repository (the full suite's rule), fixed in Stage 10
The first full-suite run of Stage 10 (`evidence/10-full-pytest-attempt1.txt`: 1 failed, 534 passed) failed `tests/unit/test_contracts.py::test_core_never_mentions_a_specific_repository`. Phase 2 comments and docstrings in `ir/eras.py`, `ir/extensions/*`, `synth/compile.py` named click, and two law fixtures used `adapter: "click"` as data.

Fixed at the cause, without touching the test:
- the words were made generic;
- the law fixtures use the adapter name `law`;
- the click wording of the `callable_default` instruction line comes from the adapter's `InstructionStyle`, through two new fields with generic defaults: `library` and `context_api`.

Both Stage 7 contracts' instructions re-render byte-identical, so nothing generated changes.

The research tests had only checked for click *imports* in core. Stage 2's own check was for P1-D15 imports, which is why this was not caught before Stage 10.
