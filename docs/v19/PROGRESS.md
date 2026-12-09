# v1.9 preview — progress

Branch `preview/v1.9` (worktree `repoforge-v19`), from tag `v1.8.5-submission` (V19-D1). Nothing pushed.

## Stage 0: Design — done

- **Gaps.** `DESIGN.md` §1 lists click's 13 eligible gaps with the operation that answers each:
  - 8 are answered (2 already by set B);
  - 4 are documentation or completion work, outside any input-handling op;
  - 1 is already in click.
- **Design.** One section per extension (E1–E6), each with: IR, interpreter, cases, bindings, mutants, instruction, Lean, attach points, family and gaps. §9 covers the chooser, skip list, portfolio and duplicate gate.
- **Regression baseline.** Recorded at the unchanged tag (`scripts/v19/regress-baseline.json`): 27 spec tasks, 32 Lean modules, 324 derived outputs (V19-D3).
- **Known repeat fixed (V19-D4).**
  - **Before:** a no-model smoke run re-created set B's `lowercasedletterscolorname` and `lettersenvlisttext`.
  - **Fix:** `intent/skip.py` reads the 20 committed factory tasks (set B and the factory-run packages) into the skip list, the duplicate and code-site gates, and the word list.
  - **After:** the same run (`docs/v19/evidence/00-smoke-skiplist-summary.json`) proposes no existing task. All 8 candidates the current catalogue can still offer stop at a gate, which confirms the catalogue is the bottleneck.
  - **Test:** `tests/unit/test_v19_skip.py` (2 passed).
- **Open blockers:** B1 (no model endpoint in this worktree), B2 (Docker not running at the start).

## Stage 1: E1 `config_lookup` — done

- **Implemented** (commit `0d39c0c8`):
  - IR op;
  - interpreter;
  - 21 case kinds;
  - 5 wrong-solution kinds;
  - an instruction line;
  - a hole-free click binding;
  - the menu rules `config-key` and `config-section`;
  - plain-option targets `opt-text` and `opt-int`, offered only with a new rule;
  - chooser schema, prompt and ranking ("a new operation first");
  - the gap fit for `scn:inheriting-arguments-from-parent-parsers:1bcba855`;
  - the Lean op, semantics and 6 laws (only `propext`);
  - the translation.
  
  Decisions V19-D5 to V19-D9.
- **Tests.**
  - `tests/unit/test_v19_config_lookup.py` and `test_v19_config_laws.py` (Hypothesis, derandomized): 30 tests.
  - Full unit suite: 787 passed.
- **Cross-check (Lean vs Python).** 5 fixtures × (derived cases + 1,000 random + 1,000 wide + up to 1,000 nested-config rows):
  - 14,303 supported rows plus 845 unsupported rows, **0 disagreements**;
  - with the 19 wrong-solution specs: 71 rows differ, all the pre-existing list-as-own-entry difference (V19-D8);
  - evidence: `evidence/e1-crosscheck.json`.
- **Regression.** `regress.py --lean --kernel` is identical to the baseline. All 32 modules compile and every certificate is kernel-checked (`evidence/regress-e1.json`).
- **Factory runs** (rows in `RESULTS.md`).
  - `v19-e1-code` (`--no-model`): 5 ideas, 5 ready, **5/5 ACCEPTED** by Harbor (full matrix), every one an E1 task.
  - `v19-e1-model` (`--chooser model`, gemma4:31b, after B1 was resolved and the prompt fix V19-D21): 5 ideas, 2 ready,
    **2/2 ACCEPTED**. The model chose the foreign-enum gap both times (E5 `value-map`), not E1; 16 of its answers
    stopped at the choice gate. The replay with no endpoint is recorded below.

## Stage 5 (taken early, V19-D13): E5 `value_map` — done
- **Code.**
  - the IR grammar `value_map` and its validation;
  - interpreter;
  - 13 case kinds;
  - 3 new wrong-solution kinds, plus the existing case-sensitivity flip;
  - an instruction line;
  - the binding inside the new type's `convert`;
  - the menu rule `value-map` with three fixed tables, and the typed-combination limits;
  - the gap fit for `scn:support-foreign-enum-values` ("map");
  - Lean `Grammar.valueMap` with 6 laws (standard axioms only).

  Decisions V19-D13 to V19-D16.
- **Fixtures against real click.** All 4 `vm-*` references pass every local test (53, 68, 75 and 79 tests). The 5 `cfg-*` references were re-checked after V19-D15 and pass too.
- **Tests.** `tests/unit/test_v19_value_map.py`: 10 tests. With the E1 tests, 47 v1.9 tests. Full unit suite: 804 passed.
- **Cross-check (Lean vs Python), fixtures and wrong-solution specs.**
  - E5: 70,782 rows compared, 0 disagreements. 377 rows are the pre-existing V19-D8 shape.
  - E1, re-run: 67,395 rows compared, 0 disagreements, 71 pre-existing.
  - Evidence: `evidence/e5-crosscheck.json` and `evidence/e1-crosscheck.json`.
- **Regression.** `regress.py --lean --kernel` (`evidence/regress-e5.json`):
  - every value in the baseline is unchanged;
  - all 32 Lean modules are regenerated equal to the committed ones;
  - 31 modules are kernel-checked, 1,993 certificates, none failed or banned.

  The script's exit code 1 came from the kernel measurements the baseline lacks (V19-D17, fixed).

## Stage 6 (taken early, V19-D13): E6 `suffix` — done
- **Code.**
  - IR predicate `suffix` and its validation;
  - interpreter (`suffix_ok`);
  - 14 case kinds;
  - 4 wrong-solution kinds;
  - an instruction line;
  - the binding in the new type's `convert`;
  - the menu rule `extensions` with three fixed sets;
  - the gap fit "suffix";
  - Lean `Pred.suffix` with 4 laws (standard axioms only).

  Decisions V19-D18 and V19-D19.
- **Fixtures against real click.** All 5 `sx-*` references pass every local test (54, 71, 73, 77 and 82). Real and predicted code sites are at most 0.167 against counted tasks.
- **Tests.** `tests/unit/test_v19_suffix.py`: 10 tests; v1.9 tests in all: 62. Full unit suite: 819 passed.
- **Cross-check (Lean vs Python).** 111,053 rows compared, **0 disagreements**; 261 rows are the pre-existing V19-D8 shape (`evidence/e6-crosscheck.json`).
- **Regression.** `regress.py --lean --kernel` exits 0 (`evidence/regress-e6.json`):
  - identical to the baseline, 324 spec outputs compared;
  - 32 Lean modules, 1,993 certificates kernel-checked, none failed.

## Stages 5 and 6: factory run `v19-e5-code` — 5/5 ACCEPTED

`--no-model`, 5 ideas, 5 ready, **5/5 ACCEPTED** (full Harbor matrix; rows in `RESULTS.md`). Three tasks use E6
`extensions` (one together with E1), two use E5 `value-map`. Two builds ran in parallel for part of the run (V19-D22,
approved by the owner); after free RAM fell to 0.65 GB the second lane was stopped and builds went back to one at a
time.

**Harbor-accepted tasks per extension so far:** E1 6, E5 4 (2 chosen by the model), E6 3. Each has at least 2.


## Replay of the model run (no endpoint)

`repoforge factory run --replay v19-e1-model`, with the settings file pointed at an empty file (no endpoint, no key)
and run on the code that produced the run: the decision log answered every call. The ideas gave the same outcomes and
both tasks were rebuilt and re-ACCEPTED by Harbor. 23 records and 52 package files compared, **none differ**
(`evidence/replay-e1-model.json`). The no-model runs (`v19-e1-code`, `v19-e5-code`) make no model calls.

## Stage 3: E3 `default_rule` (extend) — done

- **Code.**
  - IR op `default_rule` (mode `extend`; `position` and `from_default` for wrong solutions only) and its validation;
  - interpreter step between resolution and processing;
  - 7 case kinds and 2 guards;
  - 3 wrong-solution kinds;
  - an instruction line;
  - the binding at the start of `Option.process_value`;
  - the menu rule `default-extend` on `opt-multi` and `type-multi`;
  - the gap fit "default" and the gap rule (V19-D24);
  - Lean `Op.defaultRule`, `defaultExtend` in `Eval.processAll`, 4 laws (only `propext`).

  Decision V19-D24.
- **Fixtures against real click.** `df-multi`, `df-type-lower`, `df-type-oneof`: each reference passes every local test (61, 66, 62); each of the 9 wrong solutions fails at least 15.
- **Tests.** `tests/unit/test_v19_default_extend.py`: 8 tests. Full unit suite: 836 passed, 2 failed; both were tests whose expectations the new rule changes (prompt wording; a gap pairing, which was a real defect, fixed by the gap rule), now passing. One timing test (`test_runner` cancel) failed once while the regression check loaded the CPU and passes alone (29/29).
- **Cross-check (Lean vs Python).** 3 fixtures and their 13 wrong-solution specs: 40,059 rows, **0 disagreements**; 97 rows are the V19-D8 shape (`evidence/e3-crosscheck.json`).
- **Regression.** `regress.py --lean --kernel` exits 0 (`evidence/regress-e3.json`): identical to the baseline; 32 Lean modules, 1,993 certificates kernel-checked, none failed.

- **Factory run `v19-e3-code`** (code chooser): see RESULTS.md; E3 has at least 2 Harbor-accepted tasks (`pairtype-extend-default`, `lowercasedletterstextparam-extend-default`).

## Stage 7: variety — measured; mix runs made through the portfolio only (B8)

- `STAGE7.md` (generated): accepted tasks per family and attach point, new operations, factory cells before and after, pairwise distances against sets A and B (V19-D26).
- `VARIATION_CARDS_V19.md` and `cards-v19.json`: `repoforge variation cards` over sets A, B and v1.9.
- `examples/v19/`: the accepted contracts (not counted).

## Stage 7b: zod and jsoncpp — blocked (B7)

## Stage 8: the live page — done (V19-D25)

- Block 1 "Create a task" above Run it; block 2's dropdown starts with "Made live on this page (not counted)"; quick validation by default; "Start live run" fixed.
- Tests: `tests/unit/test_v19_create.py` (11) and the UI product tests: 53 passed.
- Playwright check (`scripts/v19/ui_check.py`) against the page with a stand-in factory (`ui_serve.py --fake`): create with the code chooser, the spec appears in block 2, build gives `QUICK_OK`, zod and jsoncpp disabled: ok. The same check against the real factory and Docker is in the final section.

## Replays of tonight's model runs (no endpoint)

- `v19-e3-model`: 22 records and 52 package files, **none differ**; both tasks rebuilt and re-ACCEPTED (`evidence/replay-v19-e3-model.json`).
- `v19-mix` (through the portfolio): 31 records, **none differ** (`evidence/replay-v19-mix.json`).

## Page-made runs see the committed v1.9 tasks

The real UI check re-made `datafilename-config-key-config-section`, an accepted E5 task: page-made runs see only committed tasks (V19-D4), and v1.9's were not committed. `examples/v19/*/provenance.json` and `skip.committed_v19` now feed them to page-made runs only; counted runs keep their inputs, so the replays above stay valid. Test: `test_page_made_runs_see_the_committed_v19_tasks`.

## Stage 8: the real Playwright check — passed

`scripts/v19/ui_check.py` against `repoforge ui` with the real factory and Docker (`evidence/ui/ui-check.json`, screenshots `ui-create-before.png`, `ui-create-result.png`, `ui-build-result.png`): click, zod and jsoncpp listed, zod and jsoncpp disabled as "not supported yet"; the command shown before the start; create with the code chooser gave "new spec ready: lowercasedcolornametype-config-key" in 102 s with the 5 gates passed; block 2's first group is "Made live on this page (not counted)"; the quick build gave **QUICK_OK** in 259 s (Lean 85/85).

Four defects found on the way by this check, each fixed with a test: the block 2 build could not find `repoforge` when the server's PATH lacked the venv; `factory run --repo R --run-id <existing>` without chooser flags fell into the older intent path, which had crashed since v1.8.1; a crashed build showed as "done"; page-made runs re-made accepted v1.9 tasks, then (once they saw them) ran out of tries on cheap gate stops (V19-D27). The check now retries while Docker is busy and stops at a page error. Quick builds print QUICK_OK in the console too, never ACCEPTED.

The same check with the model chooser (`--chooser model`, `gemma4:31b` through the settings file's endpoint; `evidence/ui-model/`) ran and **stopped at creation**: the 4 model answers each re-proposed a rule set already taken (`lower + value-map`, `strip + value-map`), the choice gate refused each, and the page showed "stopped: no_candidate" with every gate "not reached". So block 2 was not reached with a model-made spec. This is the model chooser's yield problem recorded in V19-D26, not a page defect; the page now says "nothing chosen" instead of "chosen by null" in that case.
