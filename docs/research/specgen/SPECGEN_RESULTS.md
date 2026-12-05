# Automatic spec generation: results

Branch `research/specgen` (= `research/lean` + `research/phase5`). Pin: click 8.5.1, `cf19179e`. Written 29 Nov 2026.
Decisions SG-D1..SG-D19 are in `DECISIONS.md`; the ADR is ADR-R7.

**In short:**
- One command went from the pinned repo to six Harbor-validated tasks with no human-written spec, code, tests or instruction, and no manual edits.
- Five tasks were **ACCEPTED** and fully Lean-certified. Their specs replay byte for byte, and their packages rebuild identically.
- **None counts**, because all five duplicate an existing click task at the function level (0.667–1.0).
- The catalogue's surface is a keyword on a parameter class with a check, transform or help item. On click that surface is saturated: under a conservative site rule, 0 of 214 enumerated shapes can clear the duplicate gate.
- Shape recall of the 27 dev specs is 0, because 25 of them are bugfix or change commits.
- The core targets are missed and reported as measured.

## Targets

| Target | Result | Met |
|---|---|---|
| ≥ 3 ACCEPTED generated tasks (counted: duplicate score < 0.5) | 5 ACCEPTED, **0 counted** | **no** |
| ≥ 1 with 2–3 interacting rules | 0. No 2–3-rule shape survives the filters. | **no** |
| Duplicate score < 0.5 (function-level and changed-line) | 0 of 5. Best function-level score 0.667. | **no** |
| Lean 100% where ops are covered | 6/6 certified, 0 failed (46–53 certificates each). Lean now models `transform` (SG-D11). | yes |
| Replay 100% | 6/6 byte-identical. 2 via the full decision log; 4 via recorded choices, because their logs were overwritten (SG-D15). | yes, with that caveat |
| Rebuild identical 100% | 5/5 ACCEPTED packages built twice: files, `repoforge-build.json` minus its volatile fields, and both image file trees are identical. | yes |
| Shape recall reported (target ≥ 50%) | **0/27** | reported; **target missed** |
| Invalid answers ≤ 2% | 0 of 51 calls | yes |
| Model calls ≤ 600 | 51: 33 in the counted run, 18 in the ranker comparison | yes |
| One command, with its timing documented | `repoforge factory generate --repo click --count 5 --seed 20261201 --ranker model`: 3 h 20 min for 6 attempts | yes |

**Timing.** 3 h 20 min in all.
- Filter verdicts took about 2.5 min.
- A normal attempt takes 14–15 min:
  - mutants about 3 min;
  - task-build about 45 s;
  - Harbor validation 8–9.5 min.
- Attempt 5's validation sat for 1 h 48 min while the Docker daemon was down, then failed.

## The command and what it does

    repoforge factory generate --repo click --count 5 --seed 20261201 --ranker model --max-attempts 8 --call-budget 600

1. **Planner.** Orders cells from least to most covered against the existing contracts, with ties broken by the seed. Of 270 cells, 16 have shapes.
2. **Enumerator** (`specgen/enumerate.py`). Per cell, a shape is a target parameter, the class that gains the keyword, and 1–3 catalogue rules:
   - checks: range or length min/max, regex;
   - transforms: lower, strip, clamp;
   - a help item showing the keyword.

   Each shape has slots, whose options come from fixed tables: keyword name, parameter name, limit, pattern, unit, message template and error class.
3. **Filters** (`specgen/filters.py`), with no model and no Docker:
   1. schema and lint;
   2. interpreter;
   3. reachability: every rule node must change an outcome;
   4. interaction: the four-way definition (SG-D5);
   5. novelty: not at the pin, and in no upstream commit's changed lines across 3,418 commits;
   6. duplicate: IR structure, plus the predicted touched sites (SG-D7, SG-D16);
   7. feasibility: reported only.
4. **Choosing** (`specgen/choose.py`). The model answers only typed questions whose answers are JSON-schema enums of ids that code listed:
   - a ranking of up to 20 shapes;
   - then one id per slot.

   Every answer goes into a decision log, and the spec is filled by code.
5. **The captured spec-compiled flow** for each spec:
   - spec, reference, cases, tests, sanity, mutants, instruction;
   - Lean `certify`;
   - contract, task-build;
   - the full Harbor matrix: oracle, nop, every wrong patch, and an oracle repeat.

   The reference is written by Phase 5's advisor rung, where code creates every candidate and the model ranks them (`--advisor model`).
6. **Duplicate gate on the real reference.** Phase 5's function-level (D7) and changed-line measures, each with threshold 0.5, against every contract in the repository and every task generated earlier in the run. A task that passes is copied to `contracts/click/specgen/`.

## Funnel (counted run `20261129T102313Z-specgen-model-s20261201`)

| Stage | Count |
|---|---|
| Planner cells (all) / with shapes | 270 / 16 |
| (cell, shape) pairs enumerated | 786 |
| Unique shapes | 214 |
| Rejected: schema / interpreter | 0 / 0 |
| Rejected: reachability (dead rule) | 38 |
| Rejected: interaction (rules do not interact) | 106 |
| Rejected: novelty (no new name left) | 0. Novelty prunes names: `trim_whitespace`, `lowercase` and others are dropped where click or its history has them. |
| Rejected: duplicate, under the rule the run used (first candidate per kind) | 64: 26 identical structure, 38 predicted sites |
| **Passed all filters under that rule** | **6** (all single transforms) |
| Chosen, spec written, decision log written | 6 |
| Replay identical at write time | 6 |
| Lean certified | 6 |
| Reference found by the code rung | 6 |
| Harbor ACCEPTED | 5. Attempt 5 is UNVERIFIED (infra_error: "Docker daemon is not running"). |
| **Passed the duplicate gate** | **0** |

After the run, the site prediction was made conservative (SG-D16). Under the new rule, 70 shapes reach the duplicate filter:
- all 70 would pass if the code landed in the best site;
- only 8 pass whichever site the code lands in, and those 8 are help-item shapes structurally identical to argument-hint;
- so **0 of 214** pass (`evidence/filter-all-shapes.json`, `evidence/site-scan.json`).

## The generated tasks

Every row was generated with no person writing the spec, code, tests or instruction.

**Spec choices (all by the model):**

| # | Shape | Keyword | Parameter name |
|---|---|---|---|
| 1 | opt-text/Option/strip | `trim` | `token` |
| 2 | arg-text/Argument/strip | `trim` | `token` |
| 3 | opt-text/Parameter/lower | `case_fold` | `token` |
| 4 | opt-text/Parameter/strip | `trim` | `token` |
| 5 | arg-text/Parameter/strip | `trim` | `token` |
| 6 | opt-text/Option/lower | `case_fold` | `token` |

**Pipeline results:**

| # | Lean certificates | Harbor | Functions the code touched | Function-level score (nearest) | Changed-line score (nearest) | Counted |
|---|---|---|---|---|---|---|
| 1 | 53/53 | ACCEPTED | `Option.__init__`, `Parameter.process_value` | **1.0** (count-cap) | 0.222 (strip-length) | no |
| 2 | 46/46 | ACCEPTED | `Argument.__init__`, `Parameter.process_value` | **1.0** (variadic-min) | **0.6** (argument-lowercase) | no |
| 3 | 53/53 | ACCEPTED | `Parameter.__init__`, `Parameter.process_value` | **0.667** (value-pattern) | 0.143 (argument-lowercase) | no |
| 4 | 53/53 | ACCEPTED | `Parameter.__init__`, `Parameter.process_value` | **0.667** (value-pattern) | 0.125 (value-pattern) | no |
| 5 | 46/46 | UNVERIFIED (Docker down) | — | — | — | no |
| 6 | 53/53 | ACCEPTED | `Option.__init__`, `Parameter.process_value` | **1.0** (count-cap) | 0.333 (argument-lowercase) | no |

**Why the gate fails.**
- **Where the code lands.** In every attempt the code rung placed the transform in `Parameter.process_value`. Its first-ranked placement failed the tests, and the next one passed 31/31.
- **What the filter assumed.** The prediction took the generator's first transform site, `Parameter.type_cast_value`, which no task touches.
- **What the existing tasks cover.** count-cap, variadic-min and value-pattern already cover `{owner.__init__, Parameter.process_value}` for all three owners.
- **Moving the code would only game the measure.** Steering the rung to a site no task touches would lower the score without changing the feature, so it was not done (SG-D7).

**Code quality.** In all five ACCEPTED references the rung inserted the transform above `process_value`'s docstring. The docstring becomes a plain string expression. Behaviour is unaffected and Harbor accepts, but a reviewer would move it.

## Model vs heuristic vs random

The three rankers answered the same questions on the counted run's six lists (`evidence/rankers.json`, SG-D18):

| | Model | Heuristic | Random (seed 20261201) |
|---|---|---|---|
| Invalid answers | 0 / 18 questions | — | — |
| Fallbacks to the heuristic | 0 | — | — |
| Shape agrees with the model | — | 2/6 | 2/6 |
| Slots agree with the model when the shape agrees | — | 0/4 | 1/4 |
| Agrees with the counted run's model answers | shape 6/6, slots 11/12 | | |

- **Where the rankers differ.**
  - **Model:** prefers short verbs (`trim`, `case_fold`) and the name `token`, and varied once (`trim_whitespace` on attempt 5).
  - **Heuristic:** picks by fewest rules, then owner, then id, so it picks `trim_value`, `ignore_case_value` and `code`.
  - **Random:** spreads across shapes.
- **Yield is the same for all three.** Every listed shape fails the duplicate rule (SG-D16) whichever ranker picks it, so no ranker's choice was re-run through Harbor. The ranker changes names, not whether a task is a duplicate.

## Shape recall (Stage 4)

Of the 27 encodable dev specs (`specs/click/replay/`), **0** have their structure (labelled rule nodes, edges and domain, ignoring names and values) among the enumerated shapes, before or after the filters (`evidence/shape-recall.json`, SG-D13).

| Why missed | Specs |
|---|---|
| Task type is bugfix (20) or change (5): the enumerator makes feature / new-parameter only | 25 |
| No new keyword (changed behaviour). This holds for all 27, including the 2 features. | 27 |
| Ops outside the catalogue: `help:extra:default`, `activate`, `accumulate`, `declare_check`, `validate:required`, `validate:one_of` | 17 |
| Over the size bound: 4 rules > 3 | 1 |

The reasons overlap. The dev set is mostly changes to existing behaviour, which this catalogue does not attempt.

## Failures by step

| Step | Specs stopped there | Reason |
|---|---|---|
| Filters (before any spec is written) | 208 shapes | interaction 106, reachability 38, duplicate 64 (run rule) |
| spec … contract, task-build | 0 | — |
| task-validate (Harbor) | 1 (attempt 5) | `infra_error`: Docker daemon not running, 0 trials |
| Duplicate gate | 5 (attempts 1–4, 6) | function-level ≥ 0.5 (all five); changed-line ≥ 0.5 (attempt 2 also) |

## What was automatic and what was not

**Automatic (code or model only, no person):**
- **Specs:**
  - cell order;
  - enumeration and every filter;
  - the choice of shape, names, values and templates, where the model picked ids from lists;
  - the spec text.
- **Generated artefacts:**
  - tests, cases and spec mutants;
  - the instruction;
  - the Lean certificates;
  - the reference and wrong patches: code made every candidate, the model ranked them, and the tests decided.
- **Packaging and gates:**
  - package build;
  - the full Harbor matrix;
  - the duplicate gate;
  - replay.
- **Manual edits to generated output: 0.**

**Not automatic (disclosed inputs):**
- **Written by the Claude Code session that ran this phase:**
  - the rule catalogue and its op bindings;
  - the targets and owners;
  - the slot tables (name stems, parameter names, limits, patterns, units, templates, error classes) (SG-D4);
  - the filter definitions;
  - the Lean `transform` semantics.
- **Written earlier by people and earlier sessions:**
  - the adapter's conventions and op-family site lists;
  - Phase 5's candidate kinds.
- **The novelty check reads click's upstream history** from a local clone. It removes names; it never adds them.

## Generator fixes made after the counted run

These are generator fixes, with no edit to any output:
- **SG-D15:** spec files and decision logs are named by attempt. The counted run had overwritten four logs. The specs were restored byte for byte from the sessions' own inputs (`runs/…/NOTE.md`).
- **SG-D16:** the site prediction became conservative.
- **SG-D17:** `repoforge specgen replay <session>` was added.

These fixes were not followed by a second counted run. Under SG-D16 no shape survives, so it would stop at the filters.

## Sessions

`repoforge sessions verify <sid> --no-rerun` passes for all six: 11/11 steps captured each, exit 0 (`evidence/verify-no-rerun.txt`). `repoforge specgen replay <sid>` is identical for all six (`evidence/replay/`).

Debugger: this worktree's UI, `repoforge ui --port 8771`, started from `repoforge-specgen`.

| # | Session | Link |
|---|---|---|
| 1 | `20261129T102606Z-spec_compiled-741846` | http://127.0.0.1:8771/#/dsession?sid=20261129T102606Z-spec_compiled-741846 |
| 2 | `20261129T104323Z-spec_compiled-1c36cd` | http://127.0.0.1:8771/#/dsession?sid=20261129T104323Z-spec_compiled-1c36cd |
| 3 | `20261129T105829Z-spec_compiled-7788cd` | http://127.0.0.1:8771/#/dsession?sid=20261129T105829Z-spec_compiled-7788cd |
| 4 | `20261129T111318Z-spec_compiled-52c1c4` | http://127.0.0.1:8771/#/dsession?sid=20261129T111318Z-spec_compiled-52c1c4 |
| 5 | `20261129T112914Z-spec_compiled-816e1d` | http://127.0.0.1:8771/#/dsession?sid=20261129T112914Z-spec_compiled-816e1d |
| 6 | `20261129T132926Z-spec_compiled-29b7fb` | http://127.0.0.1:8771/#/dsession?sid=20261129T132926Z-spec_compiled-29b7fb |

## Tests

- **Specgen unit tests:** 16 (`tests/unit/test_specgen.py`).
- **Full offline suite** (`-m "not docker and not network"`, `evidence/final-pytest-offline.txt`): **745 passed, 1 failed, 1 skipped**.
  - The failure is `test_trace_import_ui.py::test_read_only_and_safe_paths`, a Windows `ConnectionAbortedError` when the UI server refuses a POST.
  - It is intermittent: 1 of 3 isolated runs of its file failed, and 2 of 3 runs of the single test (`evidence/flaky-ui-test-reruns.txt`).
  - The UI server and the test are byte-identical to `research/lean`. The only change in `ui/` or `trace/` is a research importer from the Phase 5 merge, so this is not a regression. It is still a failing test, and is not claimed as passing.
- **Stage 0 baseline** (`evidence/stage0-pytest-offline.txt`): 725 passed and 1 failed, the Lean determinism test fixed in SG-D1.

## Next

The cheapest way to get counted generated tasks is a surface the existing tasks have not used.

1. **Type-owned keywords** (SG-D19). For example `click.Path(..., trim=True)` coded in `Path.convert`, which no task touches. This needs a type-owned API keyword in the IR (through `type_args`), the test renderer, the instruction and the code rung. It gives about one unique task per type class (Path, Choice, File).
2. **Bugfix and change shapes.** These are what the 27 dev specs are, so this would also raise shape recall. It needs catalogue entries for `activate`, help defaults, `declare_check`, `required` and `one_of`, and an enumerator for changed behaviour.

## Evidence

All under `docs/research/specgen/`.

| Path | What |
|---|---|
| `runs/20261129T102313Z-specgen-model-s20261201/` | attempts.json, summary.json, filters.json, model-calls.jsonl, the per-attempt specs, decision logs, advisor drafts, NOTE.md |
| `evidence/run-model.json`, `evidence/run-model.stderr.txt` | the command's output and wall time |
| `evidence/filter-all-shapes.json` (SG-D16 rule), `evidence/filter-all-shapes-v1.json` (the run's rule) | filter verdicts for all 214 shapes |
| `evidence/site-scan.json` | best and worst site combination per shape |
| `evidence/rankers.json` | the ranker comparison, with its call log in `evidence/rankers/` |
| `evidence/build-twice.json`, `evidence/build-twice.stdout.txt` | the rebuilds |
| `evidence/replay/*.json`, `evidence/verify-no-rerun.txt` | replay and capture checks |
| `evidence/shape-recall.json` | Stage 4 |
| `INVENTORY.md`, `MERGE_NOTES.md`, `DECISIONS.md` | Stage 0 inventory, merge, decisions |
