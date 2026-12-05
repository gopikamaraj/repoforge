# Implementation Status

| Milestone | Status |
|---|---|
| M0 Repository foundation | **Complete**: acceptance criterion met (below) |
| M1 Verification engine | **Functional**, with one high-severity limitation (KL-1) and G4/G5 not built |
| Windows host support | **Done** (Step 2 preflight, ADR-023): full suite including Docker tests passes on Windows 11 (234 passed) |
| M2 Repository intelligence | In progress (see below when updated) |
| Step 1 Harbor task (pallets/click) | **Done**: one hand-made task, `tasks/click-conflicts-with`. v1.1.0: oracle 1, nop 0, two wrong patches 0, repeat oracle 1. KL-1 reproduced on Harbor; the exit-code cross-check stops report-only forgery, but exit-code forgery still passes. See `docs/evidence/step1/STEP1_RESULTS.md` |
| Step 2 Factory (contracts -> validated Harbor packages) | **Done** (ADR-024): `task build`, `task validate`, `factory run`, `variation report`. The clean run built and validated 5 click contracts (Step 1's plus 4 new: feature, change, 2 bugfixes) in 34.3 min, **5/5 ACCEPTED**, 27 Harbor runs, all on the first attempt. 13 wrong patches, 3 derived from public rejected PRs. See `docs/evidence/step2/STEP2_RESULTS.md` |
| Step 3 Model drafting (`factory generate`, direct flow) | **Working** (ADR-026, ADR-027): 3 generated tasks ACCEPTED, 2 drafted with Gemini and 1 with claude-cli. Paid backends are off by default. See `docs/evidence/step3/runs/README.md` |
| Step 3b Local-model-only flow (`factory generate --flow local`) | **Working, below target** (ADR-028). The counted run ACCEPTED 1 of 15 attempts (`click-format-help-list`; target 4), with 709 Ollama calls in 181 min and no paid calls. C3 (cases) and D (reference) are the weakest steps. See `docs/evidence/step3b/STEP3B_RESULTS.md` |
| Step 3c Local-flow tuning (`--tuning none\|cases\|all`) | **Built, no gain measured** (ADR-029). On the same 11 cells, `all` accepted 1, the same task as Step 3b, at 529 calls and 163 min against 475 and 126. Five of the six old C3 fault types fell to 0, and E3 stops fell from 8 to 2. D and C3 kind coverage now limit yield. One seed, no ablation. See `docs/evidence/step3c/STEP3C_RESULTS.md` |
| Step debugger (`repoforge ui` -> Debug; branch `integrate/debugger`) | **Built** (ADR-030). Both flows run as steps through `repoforge.stepper` (batch for the CLI, one step at a time in a session) with a model gate at `Drafter.call`. See `docs/debugger/DEBUGGER_RESULTS.md` |
| Complete capture (`repoforge sessions ...`, UI Captured runs; branch `integrate/debugger`) | **Built** (ADR-031). Every CLI command and research script is a captured session; any step re-runs alone from its checkpoint (Debug from here); `sessions verify` checks capture, re-run and reproducibility. See `docs/debugger/CAPTURE_RESULTS.md` |
| M3 Ablation engine | Not started |
| M4 Forward engine | Not started |
| M5 Packaging and demo | Not started |

**M0 acceptance criterion** (Master §15): "these commands work against an actual Git repository and the resulting snapshot can be independently checked."
Met for `./sample-project`, Django Oscar 4.2.1 and pallets/click. Evidence is in `TEST_RESULTS.md` §2–3.

## M0 items

| # | Item (Master §6) | Status | Where |
|---|---|---|---|
| 1 | Python project structure | Done | `pyproject.toml`, `src/repoforge/` |
| 2 | CLI | Done | `cli.py`: `repo snapshot`, `repo inspect` |
| 3 | Git repository inspection | Done | `repository/git.py` |
| 4 | Commit pinning | Done | `--commit <rev>` resolved to a full 40-character SHA |
| 5 | Clean working-tree validation | Done | `service.py`, ADR-011 |
| 6 | Snapshot creation | Done | `service.py`, `snapshot.py` |
| 7 | Deterministic source-tree hashing | Done | `tree_hash.py`, ADR-002/005 |
| 8 | Dependency and environment inspection | Done, with a caveat | `environment.py`: Docker digest untested against a real daemon |
| 9 | Snapshot manifest generation | Done | `tree-manifest.tsv`, `files.json`, `hash-policy.json` |

Snapshot requirements 1–14 (Master §6): all implemented and tested. Included and excluded files are recorded in `files.json`, and the hash policy version in `snapshot.json` and the manifest header.

## M1 items (Master §6)

| # | Item | Status | Where |
|---|---|---|---|
| 1 | Docker sandbox | Done; not rootless (KL-3) | `sandbox/docker.py`, ADR-016 |
| 2 | Command execution | Done | `sandbox/docker.py` |
| 3 | Resource and timeout controls | Done: memory, CPU, PIDs, nofile, wall clock; tested | ADR-016 |
| 4 | pytest runner | Done; pytest only (KL-5) | `verification/engine.py` |
| 5 | JUnit XML parser | Done; hardened | `runner/junit.py`, ADR-019 |
| 6 | Baseline test execution | Done, cached, known failures recorded | `verify baseline` |
| 7 | Feature test execution | Done (G2) | `verify run --tests` |
| 8 | Regression test execution | Done (G3), KNOWN/NEW/UNCLASSIFIED | `verification/gates.py` |
| 9 | Protected-path validation | Done (G6) | `verification/workspace.py`, ADR-018 |
| 10 | Gate engine | G0, G1, G2, G3, G6 implemented; **G4, G5 not built** (reported SKIPPED, non-mandatory) | `verification/gates.py` |
| 11 | Verdict engine | Done; exhaustively tested | `verification/verdict.py`, ADR-014 |
| 12 | Evidence storage | Done; append-only, SHA-256 manifest | `evidence/store.py`, ADR-020 |
| 13 | Replay | Done: REPRODUCED / MISMATCH / NON_COMPARABLE | `verification/engine.py` |

**M1 acceptance (Master §11 lifecycle, 11 steps):** executed for real through the CLI (`docs/evidence/m1-calculator-lifecycle.txt`) and as a test (`test_calculator_lifecycle`). Task start FAIL (MISSING_API), reference PASS (3/3 feature tests, regression clean versus baseline), incorrect implementation FAIL (ASSERTION), reference replay REPRODUCED, all evidence hashes verified.

**Not done in M1:** the "move to a real repository" step. Django Oscar and a second repository still need per-repository images with dependencies (KL-4).

## Files created (M0; M1 adds `sandbox/ runner/ verification/ evidence/`, `tests/verification/`, `scripts/calculator_lifecycle.sh`, `scripts/build_test_image.sh`, `docker/`, `examples/calculator/`)

```
pyproject.toml  README.md  .gitignore
ARCHITECTURE_DECISIONS.md  IMPLEMENTATION_STATUS.md  TEST_RESULTS.md  KNOWN_LIMITATIONS.md
docs/evidence/m0-cli-session.txt
src/repoforge/__init__.py  cli.py  config.py
src/repoforge/core/        enums.py  exceptions.py  hashing.py  paths.py
src/repoforge/repository/  models.py  git.py  tree_hash.py  environment.py  snapshot.py  service.py
tests/conftest.py
tests/unit/       test_core.py  test_tree_hash.py  test_environment.py
tests/security/   test_snapshot_policy.py
tests/integration/ test_cli.py  test_snapshot_identity.py  test_real_repository.py
```

Packages listed in Master §6 but deliberately not created yet: `sandbox/`, `runner/`, `verification/`, `evidence/`, `persistence/`, `reporting/`. See ADR-001.

## Next step (recommended)

**M1 slice 1: run the synthetic calculator lifecycle through a real sandbox.** In order:
1. Resolve contradictions C2 (internal error classes vs public verdicts) and C3 (`verify` command shape) before coding the verdict engine.
2. Get a Docker daemon (rootless) on the build machine. Build one `python:3.12-slim`-based image and pin it by digest with `repo snapshot --image`.
3. `runner/`: process execution with timeout, CPU, memory and PID limits; JUnit XML parser that treats missing or malformed JUnit as never-PASS.
4. `sandbox/`: materialise the repository with `git archive <commit>` (ADR-002). Network off, non-root, read-only root filesystem, protected tests mounted read-only.
5. Baseline run on `sample-project`, then the calculator lifecycle (Master §11 steps 1–11) as the first M1 integration test.
6. Then assess Django Oscar's test suite: runtime, database needs, existing failures.

## Open decisions (not answered here; Arch Part 16)
- Organiser task interface and format; whether Harbor is mandatory; hidden-test expectations.
- First and second real repository. Oscar and click both snapshot cleanly, but neither has had its test suite run yet.
- LLM provider.

## Research track (branch `research/phase0` only)

Deterministic-first task generation from a typed feature IR. No model calls. Full results: `docs/research/phase0/PHASE0_RESULTS.md`. Decision: ADR-R1.

| Piece | Where | Status |
|---|---|---|
| IR models and graph validation (10-op catalogue) | `src/repoforge/ir/models.py`, `validation.py` | done; `tests/research/test_ir_schema.py` |
| Spec interpreter | `src/repoforge/ir/interpreter.py` | done; Hypothesis property tests in `tests/research/test_interpreter_props.py` |
| Boundary derivation, differential table | `src/repoforge/synth/cases.py` | done |
| click bindings (libcst) and hole search | `src/repoforge/adapters/click_bindings/`, `src/repoforge/synth/compile.py` | done for conflict, require_together (Option- and Command-level), accumulate, validate (length on options; range/one_of/regex in types), parse (number_with_units, key_value, list_with_separator from env) and new ParamTypes. Non-standard precedence orders are **unresolved** (no binding). |
| Spec mutants, instruction renderer, contract emitter | `src/repoforge/synth/{mutants,instruction}.py`, `scripts/research/pipeline.py` | done |
| `repoforge repo inventory` (RQ6) | `src/repoforge/synth/inventory.py` | prototype; rules need calibration at pre-feature pins |
| IR-generated contracts and packages | `contracts/research-ir/`, `tasks/research-ir/` | all-or-none, max-uses and key-value ACCEPTED; together-with ACCEPTED but excluded as a duplicate (D11) |

### Research Phase 1 (branch `research/phase1` only)

Goal: make the catalogue cover real work. Full results: `docs/research/phase1/PHASE1_RESULTS.md`. ADR-R1 has a Phase 1 addendum.

| Piece | Where | Status |
|---|---|---|
| Commit replay harness (verdicts encodable / faithful-only / not-yet) | `src/repoforge/synth/replay.py`, `scripts/research/replay.py` | done; validated on 4271fe28 and b36e3ede |
| Phase 1 ops: `activate`, `merge`, `declare_check`, `help_fragment` | `src/repoforge/ir/{models,interpreter,help,render}.py` | done; logged in `docs/research/phase1/catalogue-changes.md` |
| Change bindings and platform lint | `src/repoforge/adapters/click_bindings/{change_bindings,lint}.py` | done; single-site templates (multi-site changes are out of reach) |
| Equivalent-mutant filter | `src/repoforge/synth/mutants.py::equivalent` | done (invocations, declarations, help records) |
| Coverage | `docs/research/phase1/evidence/coverage.md` | dev 14/26 encodable (target 75%: missed); held-out 1/14 (target 60%: missed) |
| Regression at the freeze (079af8b) | `docs/research/phase1/evidence/10-regression/` | calibration 172/172; 0 no-binding mutants |
| Four new IR tasks | `contracts/research-ir/{option-example,env-presence,envvar-first,envvar-default}`, `tasks/research-ir/` | 4/4 ACCEPTED, determinism 100% |

### Research Phase 2 (branch `research/phase2` only)

Goal: generalise to unseen commits. Full results: `docs/research/phase2/PHASE2_RESULTS.md`. ADR-R1 has a Phase 2 addendum.

| Piece | Where | Status |
|---|---|---|
| Version eras (target version as spec input) | `src/repoforge/ir/eras.py`, `src/repoforge/adapters/click_bindings/eras.py` | done; 9 eras; era laws in `docs/research/phase2/evidence/02/era-laws/` |
| Multi-site bindings (≤ 3 anchors, ≤ 200 fillings) and version-aware anchors | `src/repoforge/synth/compile.py`, `src/repoforge/adapters/click_bindings/{bindings,anchors}.py` | done |
| Shared deriver registry (renderer = equivalence filter) | `src/repoforge/synth/cases.py::OBSERVERS` | done; `tests/research/test_phase2_pipeline.py` |
| Ops `help_option`, `prompt` | `src/repoforge/ir/{models,interpreter,help}.py` | done; logged in `docs/research/phase2/catalogue-changes.md` |
| Extension op + packages `count_value`, `callable_default` | `src/repoforge/ir/extensions/`, `src/repoforge/adapters/click_bindings/extensions/` | provisional (0/2 confirmed on B3); laws in `tests/research/test_extensions.py` |
| Blind measurement (B1, B2, B3, era-stress) | `scripts/research/p2_measure.py`, `docs/research/phase2/evidence/{03,06,08}-*.md` | done; held-out 0/6 at every batch (in-family specs faithful, binding gaps) |
| Changed-line D7 measure | `scripts/research/p2_d7.py` | done; envvar-default excluded (P2-D15) |
| Two new extension tasks | `contracts/research-ir/{count-range,default-context}`, `tasks/research-ir/` | 2/2 ACCEPTED, determinism 100% |

### Research Phase 3 (branch `research/phase3` only)

Goal: a model writes the code; code decides correctness. Full results: `docs/research/phase3/PHASE3_RESULTS.md`. ADR-R1 has a Phase 3 addendum.

| Piece | Where | Status |
|---|---|---|
| Local model access (drafting client; budget, call log, lock) | `src/repoforge/synth/model.py` | done; 568 of 800 calls used |
| Code rung (context, edit format 2, counterexample loop, leak check) | `src/repoforge/synth/llm_patch.py`, `src/repoforge/adapters/click_bindings/llm_hooks.py` | done; 29 unit tests, no model needed |
| Ladder and replay integration (`--model`, `--model-only`, upstream line overlap) | `src/repoforge/synth/{compile,replay}.py`, `scripts/research/replay.py` | done |
| Model-written mutant patches | `src/repoforge/synth/llm_mutant.py`, `scripts/research/p3_mutants.py` | done; 22/83 (deterministic 58/83) |
| `nargs` / variadic and option-string-check families | `src/repoforge/ir/{models,eras,interpreter,validation}.py`, `src/repoforge/synth/cases.py` | done; 5/5 dev specs faithful, 1/5 encodable |
| Calibration and benchmark | `docs/research/phase3/evidence/{02-calibration,04-binding-gap}.md` | 10/27; 2/5 excluding possibly-recalled |
| Three new tasks (option-hint, argument-hint, argument-envvar-help) | `contracts/research-ir/`, `tasks/research-ir/` | 3/6 ACCEPTED; 8/8 earlier tasks re-validated |

### Research: world context engine (branch `research/world` only)

Feature candidates from a world graph of evidence-backed capabilities (ADR-R9). Results: `docs/research/world/WORLD_RESULTS.md`. 536 of 900 model calls.

| Piece | Where | Status |
|---|---|---|
| World graph schema, validator, deterministic JSON | `src/repoforge/world/schema.py` | done; `tests/unit/test_world_schema.py` |
| Local-model client with decision log and replay | `world/llm.py` | done |
| Inventory: 12 domains, 64 apps, allowlisted fetch cache | `world/{fetch,inventory,stage2}.py`, `world/inventory.json` | done |
| Capability extraction with verbatim-quote checks, merges | `world/{extract,stage3}.py` | done: 551 capabilities, 663/663 quotes verbatim |
| Fitting (`repoforge world fit`), language adapters | `world/{fit,stage4}.py`, `world/adapters/` | done: click, zod, blind entity-framework-core |
| Gap ranking, novelty, upstream flags, scenarios | `world/{gaps,stage5}.py` | done |
| Guardrails: effect whitelist, invariants, Lean laws, free-text filter and classifier | `world/guard.py`, `world/policy.toml`, `lean/RepoForgeIR/Laws/Policy.lean` | done; `tests/unit/test_world_guard.py` |
| Gap → IR mapping, `factory generate --from-world` | `world/{mapping,worldrun}.py` | run: 0 of 13 click gaps mappable, 0 new tasks |
| Realism back-test | `world/realism.py` | done: recall 1@10, 2@30 of 27 (random 0, 1) |

### Research: tier promotion (branch `research/promote` only)

Move a behaviour from model-led to hybrid through Gate A (ADR-R10). Results: `docs/research/promote/PROMOTION_RESULTS.md`. 4 of 300 model calls.

| Piece | Where | Status |
|---|---|---|
| Demand collection, code grouping, deterministic score, seeded held-out split | `src/repoforge/promote/demand.py`, `scripts/research/promote_demand.py`, `promote/demand/` | done: 15 items, 11 groups, chosen `g:text-layout:call` |
| Function surface (pure API function computed by one op) | `src/repoforge/ir/function.py` | done |
| Operation `wrap_bulleted_list` (schema, semantics, deriver, mutants, laws, PROPOSAL) | `src/repoforge/ir/extensions/wrap_bulleted_list/` | done; interface model-drafted; `tests/research/test_promote_wrap.py` 11/11 |
| Gate A runner, calibration from case tables, frozen-code digest | `src/repoforge/promote/{gate,calibrate}.py`, `promote/groups/` | run: calibration 10/10 (4/10 before F1), held-out 5/6, **Gate A FAIL** |
| `repoforge promote status` / `promote calibrate` | `src/repoforge/promote/{status,cli}.py` | done; no model; `tests/research/test_promote_gate.py` |
| Lean port: laws and cross-check | `lean/RepoForgeIR/{Ops,Laws}/Wrap.lean`, `lean/WrapEval.lean` | done: 6/6 laws proved, 0 disagreements on 2,016 inputs |
| Hybrid task through the pipeline | – | skipped: nothing promoted (BLOCKERS P2) |
