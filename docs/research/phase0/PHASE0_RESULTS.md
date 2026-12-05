# Phase 0 results: deterministic-first task generation from a feature IR

Branch `research/phase0`, base `c06205d` (tip of `step3-drafting`). No model was called. Every number below comes from a run whose output is under `docs/research/phase0/evidence/`.

## What Phase 0 showed

A feature written once as a typed graph of ten standard operations is enough to derive, with code only, four things:
- a correct reference implementation for click (through hand-written bindings plus enumerative hole search);
- tests whose expected outcomes come from an independent spec interpreter;
- spec-mutant wrong solutions;
- the instruction.

**The tasks pass.** Three new tasks built this way were **ACCEPTED** by RepoForge's unchanged Harbor validator, with a 100% determinism ratio and no hand edits.

**The spec interpreter agrees with hand-written code.** It matched two independent hand-written implementations on 172/172 generated tests once one spec omission was fixed. Synthesised code passed 54 of Step 2's 56 hand-written tests; the 2 failures are exactly the rules the IR records as inexpressible.

**But the catalogue describes little of click's real history.** Only 2 of 46 behaviour-changing click commits were fully encodable, and 17 of 46 at least partially, so the RQ1 gate (≥ 60%) **failed** clearly. The approach is a strong *generator* inside its domain, and its domain is narrower than the real work: help output, flag/default reconciliation and declaration-time checks dominate.

## Gate table

| Gate | Target | Result | Verdict | Evidence |
|---|---|---|---|---|
| RQ1: catalogue covers real feature work | ≥ 60% of commits encodable | 2/46 = 4% encodable; 17/46 = 37% at least partially. Excluding help-output commits: 2/28 = 7% and 17/28 = 61%. | **FAILED** | `evidence/07-rq1.md` |
| Golden calibration: the spec interpreter is correct | generated tests agree with Step 2's hand-written references | 2 mismatches in 168 on the first run, both a **spec** omission (no `default_map` source); 172/172 after the fix. 5/5 of Step 2's hand-written wrong patches are killed by the generated tests. | **PASSED** (after one spec fix) | `evidence/03-golden-calibration.md` |
| Golden synthesis: synthesised code vs hand-written tests | Step 2's feature tests pass on synthesised patches | conflicts-with 27/27; duration 27/29 (the 2 failures are the IR's `unexpressed` rules) | **PASSED** with documented gaps | `evidence/04-golden-synthesis.md` |
| 3 new tasks through the full pipeline | 3 ACCEPTED | all-or-none, max-uses, key-value: **3/3 ACCEPTED**. Each had oracle 1, nop 0, all 4 wrong patches 0, repeat 1. (together-with was also ACCEPTED but excluded as a duplicate, D11.) | **PASSED** | `evidence/06-tasks.md` |
| Determinism ratio | 100% (no unresolved holes, no hand edits) | 100% on all 6 references (2 golden, 4 new). 0 hand edits to generated files. | **PASSED** | `evidence/06/*/pipeline.json` |
| Spec-mutant kill rate | ≥ 3 killed mutants per feature | 36/38 = **95%** of compiled mutants killed. The 2 survivors are **equivalent mutants**. 10 of 48 mutants did not compile (no binding). Every feature has ≥ 4 killed. | **PASSED** | `evidence/06/*/pipeline.json` |

## Stages

| Stage | Status | Notes |
|---|---|---|
| 0 Setup | done | Baseline suite: 334 passed, 2 skipped, 1 xfailed (`evidence/00-setup.txt`). |
| 1 IR and catalogue | done | `src/repoforge/ir/`, `docs/research/phase0/ir.md`; schema and validation tests. |
| 2 Interpreter | done | Hypothesis laws: conflict symmetry/order, precedence total/deterministic, accumulate bound, grammar round-trips, determinism (`evidence/02-interpreter-tests.txt`). |
| 3 Golden calibration | done | Above. |
| 4 Bindings and synthesiser | done | libcst edits at AST anchors; holes are insertion point, variable in scope and helper. The search re-discovered the hand-written reference's insertion point. |
| 5 Tests and wrong solutions | done | Boundary derivation, behaviour/guard split, seeded differential table (D5), public/hidden cases, template instruction plus leak check, 7 mutant kinds. |
| 6 Three new tasks | done | 3/3 ACCEPTED. One shape-1 replacement was needed (together-with → all-or-none, D11). |
| 7 RQ1 | done | Gate failed; see below. |
| 8 RQ6 inventory | done (prototype) | `repoforge repo inventory`. 31/40 agreement with hand labels; the rules over-flag `partial` (platform-skipped coverage, comment markers). |
| 9 Results and wrap-up | done | This file, ADR-R1, IMPLEMENTATION_STATUS research section. Full suite (existing + new): **374 passed, 2 skipped, 1 xfailed** (baseline 334/2/1 plus 40 new research tests; nothing regressed) (`evidence/09-full-pytest.txt`). |

## Spec mutants per feature

| Feature | Generated | Compiled | Killed | Survived | No binding |
|---|---|---|---|---|---|
| conflicts-with (golden) | 9 | 6 | 6 | 0 | 3 (flip-precedence) |
| duration (golden) | 14 | 9 | 8 | 1 (`each_once=false` is equivalent when `descending=true`) | 5 (1 flip-precedence, 4 error-field: see Surprises) |
| all-or-none | 5 | 5 | 5 | 0 | 0 |
| max-uses | 9 | 8 | 8 | 0 | 1 (flip-precedence) |
| key-value | 6 | 5 | 4 | 1 (`strip_items=false` is equivalent because the key=value parse strips) | 1 (flip-precedence) |
| together-with (excluded) | 5 | 5 | 5 | 0 | 0 |

## Surprises

1. **The calibration failure was in the spec, not the spec interpreter.** The duration spec omitted the `default_map` source that click always reads. Only the differential table, which samples all sources regardless of the spec, exposed it. Platform invariants belong in the bindings as a lint.
2. **The search re-discovered the hand-written reference's design.** For conflicts-with, 15 tries ended at the same insertion point in `Command.parse_args` (directly after the parameter loop) that the hand-written reference uses.
3. **Generators were wrong more often than the spec interpreter.** All three were found by the Docker sanity runs and fixed at the generator, never in output:
   - a scalar `default_map` value for a `multiple` param;
   - a guard-feature placeholder that dropped `default_map`;
   - a `_` (gettext) shadowing bug in a binding template.
4. **Anchor reuse makes binding-synthesised tasks similar.** together-with hit the duplicate threshold (functions Jaccard 0.50) against conflicts-with only because both bind to `Option.__init__`, `Option.to_info_dict` and `Command.parse_args`.
5. **Field semantics can diverge between the interpreter and a binding.** The 4 duration error-field mutants (`value.compact → value.str`, `bound.compact → bound`) could not be compiled.
   - By code inspection: the interpreter renders `value.str` as `str()` of its own `Seconds` value, while the type binding renders `str(timedelta)`. No candidate could satisfy the mutant's public cases.
   - The field library needs per-type rendering rules shared by both sides.
6. **RQ1's selection is dominated by help output.** 18 of 50 commits that match "option/default/multiple" in click's history are help or formatting changes, which no input-handling catalogue addresses.

## Limitations

- **The specs were not written blind.** All specs were written by this session, which had read Step 2's hand-written tests before writing the golden specs. They were written from `instruction.md`, but independence is weaker than with a second author.
- **The RQ1 and RQ6 labels are subjective** and come from a single annotator (this session). The 10 least certain RQ1 judgements are listed in `evidence/07-rq1.md`.
- **Binding conventions are not IR-derived.** They are TypeError for bad names, the resilient-parsing skip, and pass-through of typed values, and they account for 4 of conflicts-with's 27 hand-test passes.
- **No binding for non-standard precedence orders.** Precedence-flip mutants are therefore always unresolved.
- **Only one repository (click) and one domain (input handling).** Each task takes about 35 s to build and about 9 min to validate.
- **The tests are not proven sufficient.** The generated tests check only invocation-level behaviour. An agent could pass them while breaking declaration-time behaviour the IR does not state. The existing regression suite partly covers that.
- **The coverage evidence for RQ6 has caveats.** It came from a Windows run (101 skipped, `test_deprecations.py` ignored), which biases the inventory toward `partial`.

## What Phase 1 (binding mining) should do first

1. **Close the in-domain gaps RQ1 found, in this order:**
   1. a flag-activation transform (`flag_value`);
   2. `declare_check` (declaration-time validation);
   3. shared destinations;
   4. absent-vs-None defaults.

   Then decide whether help output (`render_help`) is in scope. It is the single largest gap (18/46).
2. **Mine bindings from history.**
   - For each RQ1 `partial` commit, diff the code at the anchors the IR names, and generalise to a template with holes.
   - Validate a mined binding by recompiling the commit's own behaviour and running the commit's tests.
3. **Add a platform-invariant lint to the bindings** (e.g. "click always reads cli > env > default_map > default"), so a spec cannot silently omit a source (surprise 1).
4. **Unify field rendering.** One per-type rendering table should be used by both the interpreter and the bindings (surprise 5).
5. **Diversify anchors.** Make the D7 overlap score an input to spec selection, preferring features that bind to unused anchors (surprise 4).
6. **Recalibrate the RQ6 inventory** at the parents of RQ1 commits, where features are genuinely absent, with coverage from the Linux verifier image.

## Where things are

- **Code:**
  - `src/repoforge/ir/`
  - `src/repoforge/synth/`
  - `src/repoforge/adapters/click_bindings/`
  - `scripts/research/`
- **Specs:** `specs/click/{golden,new}/`.
- **Contracts and packages:** `contracts/research-ir/`, `tasks/research-ir/`.
- **Decisions:** `DECISIONS.md` (D1–D11). **Blockers:** `BLOCKERS.md`.
- **Shared-module changes:**
  - `contracts/models.py`: an optional `extensions` table (D6);
  - `cli.py`: `repo inventory` (D10).
