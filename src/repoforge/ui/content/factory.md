---
status: draft
owner_review: every section below was drafted by Claude Code from the repository's documents; each claim is followed by its source. Numbers are placeholders resolved from data.
---

## Problem {#problem}

Benchmarks for AI coding systems age fast: public tasks leak into training data, and hand-made tasks are slow to produce and hard to check. Evaluators need fresh, realistic feature tasks on real repositories, where it is **proven** that a reference solution passes, that the tests fail without the change, and that plausible wrong solutions are caught.
<!-- source: docs/hackathon/explainer-notes.md -->

The organisers ask for a **factory**, not a set of tasks: a reusable pipeline that turns a pinned commit of a real repository into validated Harbor task packages, with evidence a judge can check.
<!-- source: docs/hackathon/requirements.md -->

## The idea {#idea}

For 14 of the 18 counted tasks, RepoForge writes the feature once as a precise, typed spec (the IR). Code then derives everything that decides correctness: an interpreter computes the expected answers, the tests and the instruction are rendered from them, and spec mutants become plausible wrong solutions. The reference patch comes from a **code ladder** that tries code first (bindings, then search), and uses a model only where code cannot reach, either to choose among edits that code lists, or, last, to write a patch. Harbor's oracle, no-patch, wrong-patch and repeat runs decide acceptance. The other 4 tasks are model-led: a model drafted their contracts, tests included, and only Harbor and the wrong solutions accepted them.
<!-- source: docs/research/phase0/PHASE0_RESULTS.md; docs/research/phase4/PHASE4_RESULTS.md -->

## Opportunity and what makes it different {#opportunity}

- **In spec-based tasks, correctness does not depend on AI.** Expected answers come from an interpreter of the spec, so such a task's tests are right by construction, and they were calibrated against hand-written implementations ({{metric:calibration.oracle}} tests agreeing).
<!-- source: docs/research/phase0/PHASE0_RESULTS.md -->
- **Wrong solutions are generated, not imagined.** Each spec mutant changes one rule; it ships only if the generated tests kill it. Every wrong solution across the submission set scored below reward 1.0 in Harbor (the guide's rule 6): {{metric:validation.wrong_killed}}.
<!-- source: src/repoforge/ui/content/submission.yaml (task_sets) -->
- **Models choose, code edits (LLM-Modulo).** In the advisor rung the model only answers typed questions with ids from lists that code builds; code makes every edit, and a decision log rebuilds each accepted patch with no model: {{metric:replay.phase5}} byte-identical in the latest phase.
<!-- source: research/phase5:PITCH_NUMBERS.md -->
- **Variation is measured.** Tasks are placed in a grid (type, area, API surface, rule kinds) and compared with two duplicate measures; duplicates are excluded and shown, not hidden.
<!-- source: docs/variation.md; research/phase5:docs/research/phase5/PHASE5_RESULTS.md -->
- **No model needed to rebuild.** Rebuilding and validating the release makes no model calls and costs {{metric:cost.model_usd}}. The pipeline's own models are local (gemma4 through Ollama). During development, Gemini's paid API drafted two model-led tasks and `claude-cli` one; agent evaluation used local models only (`DISCLOSURE.md`).
<!-- source: docs/research/phase3/PHASE3_RESULTS.md -->

## Features {#features}

- `repoforge repo snapshot` pins a commit and records a source-tree hash anyone can recompute.
- `repoforge task build` renders a Harbor v0.25 package from a contract and calibrates it in Docker; `repoforge task validate` runs the oracle, nop, every wrong solution and an oracle repeat, and prints ACCEPTED, REJECTED or UNVERIFIED.
- `repoforge factory run` builds and validates a whole folder of contracts and writes one report.
- `repoforge variation report` measures how different the tasks are.
- The spec-compiled pipeline turns an IR spec into a contract: reference, tests, mutants, instruction, with the rung of every artefact recorded.
- `repoforge advisor replay` rebuilds accepted advisor patches from their decision logs without a model.
- Every pipeline command runs as a captured session that `repoforge sessions verify` can re-run and compare.
<!-- source: README.md; docs/research/phase4/PHASE4_RESULTS.md -->

## Process flow {#process}

- **Repo pin** (code): pin a tag and commit; record the tree hash.
- **Study** (code): index the repository and its tests at the pin.
- **Plan** (per task): pick a grid cell that no task covers yet.
- **Idea** (per task): a new behaviour that does not exist at the pin (novelty check).
- **Spec (IR)** (per task): typed operations, sources, rules, error templates.
- **Spec interpreter** (code): computes the expected outcome of every case.
- **Tests** (code): behaviour and guard tests rendered from the cases.
- **Code ladder** (search): bindings, search, advisor, writer, human, in that order.
- **Wrong solutions** (code): spec mutants compiled to patches; kept only if killed.
- **Instruction** (code): rendered from the spec, with a leak check.
- **Build** (code): the Harbor package, calibrated in Docker.
- **Harbor** (harbor): oracle 1, nop 0, every wrong solution below 1.0, repeat 1.
- **Duplicate check** (code): two duplicate measures against every existing task.
<!-- source: docs/research/phase0/PHASE0_RESULTS.md; src/repoforge/stepper/flows/spec_compiled.py; research/phase5:docs/research/phase5/PHASE5_RESULTS.md -->

## Architecture {#architecture}

- **Inputs**: pinned repository (click), IR specs, and contracts authored by Claude Code or drafted by a model.
- **Compiler**: IR and interpreter, case deriver, test renderer, bindings and search, advisor, writer, mutants, instruction.
- **Factory**: contract, package builder, Docker calibration, Harbor validation, variation report.
- **Evidence**: append-only evidence store, captured sessions, decision logs, replay and verify.
- **Interfaces**: the CLI, this UI, and the static export.
<!-- source: ARCHITECTURE_DECISIONS.md; src/repoforge/ -->

## Estimated cost {#cost}

Rebuilding and validating the release makes no model calls and costs {{metric:cost.model_usd}}. The pipeline's own models are local (gemma4 through Ollama). During development, Gemini's paid API (`gemini-3.8-flash`) drafted two model-led tasks and the `claude-cli` backend one; agent evaluation used local models only (`DISCLOSURE.md`). The latest research phase used {{metric:cost.phase5_calls}} local calls. Each task takes minutes of Docker and Harbor time to build and validate, on one workstation.
<!-- source: research/phase5:PITCH_NUMBERS.md; docs/research/phase3/PHASE3_RESULTS.md -->

## Key numbers {#numbers}

The tiles above are computed from the evidence when this page renders; click any number to open its source.

## Tasks {#tasks-intro}

One card per task in the submission set. The bar shows who made each of the five artefacts (spec, reference, tests, instruction, wrong patches); the verdict is Harbor's; the duplicate scores are the highest against any other counted task, on the function-level and changed-line measures.

## Validation {#validation-intro}

Every counted task went through Harbor: the reference solution (Harbor oracle) must score 1, no solution (nop) must score 0, every wrong solution must score below 1.0, and an oracle repeat must give the same result. Each cell links to the report or log it came from.

## Variation {#variation-intro}

Variation is engineered and measured, not claimed. The grid shows which cells (area × API surface) the counted tasks cover; the matrix shows every pair's duplicate score; tasks that came too close to another are excluded and listed with the reason.

## Pairs counted on the changed-line measure {#variation-note}

Some pairs among the earlier tasks score at or above the threshold at the function level but below it on the changed-line measure, which earlier phases used to count them; they are flagged in the matrix and listed below rather than hidden.
<!-- source: docs/research/phase3/PHASE3_RESULTS.md (duplicate scores); docs/research/phase2/PHASE2_RESULTS.md (finer D7) -->

## Run it {#run-intro}

Pick a spec and run the same pipeline the CLI runs, step by step, through the existing session engine. During validation the kill matrix fills in as each Harbor run finishes. The submission is the CLI; this page shows what it does.

## Working implementation and repeatability {#judging-working-implementation-and-repeatability}

**Evidence.** The factory runs end to end from a spec or a contract to an ACCEPTED Harbor package; it was run on several task sets, not one hand-prepared example ({{metric:tasks.accepted}} accepted in the submission set). Oracle repeats matched in {{metric:validation.repeat_equal}} tasks; advisor patches rebuild byte-identical from their decision logs ({{metric:replay.phase5}}); captured sessions can be re-run and compared with `repoforge sessions verify`.
<!-- source: docs/research/phase4/evidence/04/revalidate-11.md; research/phase5:PITCH_NUMBERS.md -->

**Limits.** One repository (click) so far; a second adapter (zod) is planned. Each validation takes minutes of Docker time per task.
<!-- source: CLAUDE.md; KNOWN_LIMITATIONS.md -->

## Validity {#judging-validity}

**Evidence.** Every counted task: reference reward 1, no-patch reward 0 (feature tests fail, regression suite passes), every wrong solution below reward 1.0 ({{metric:validation.wrong_killed}}), plus guard tests that must pass with and without the change. The oracle agreed with independent hand-written implementations ({{metric:calibration.oracle}}).
<!-- source: docs/research/phase0/PHASE0_RESULTS.md; docs/evidence/step2/STEP2_RESULTS.md -->

**Limits.** The generated tests check invocation-level behaviour; an agent could still break declaration-time behaviour the spec does not state (the regression suite partly covers it). Code under test can forge in-process test reports (KL-1), which is documented.
<!-- source: docs/research/phase0/PHASE0_RESULTS.md; KNOWN_LIMITATIONS.md -->

## Meaningful variation {#judging-meaningful-variation}

**Evidence.** Tasks differ in area, API surface and the kinds of interacting rules (boundary, precedence, error format, parsing, help output); two duplicate measures are computed for every pair, and duplicates are excluded ({{metric:tasks.excluded}} excluded and listed).
<!-- source: docs/variation.md; research/phase5:docs/research/phase5/evidence/04/d7/d7.json -->

**Limits.** Many tasks share one family (a new keyword on an option and what reads it); the empty grid cells (parsing, prompts, multi-file) are the next target.
<!-- source: research/phase5:docs/research/phase5/PHASE5_RESULTS.md -->

## Originality and engineering judgement {#judging-originality-and-engineering-judgement}

**Evidence.** A spec interpreter that decides the expected answers, generated wrong solutions, a code-first ladder that records the rung of every artefact, and the rule that models propose and code decides, with a replayable decision log. The model-led tasks have model-written tests and are accepted by Harbor alone. Targets were set before each phase and missed targets are reported (see Research, Journey).
<!-- source: docs/research/phase4/PHASE4_RESULTS.md; docs/research/phase0/PHASE0_RESULTS.md -->

**Limits.** The catalogue of operations covers a small share of the repository's real history ({{metric:rq1.phase0}} commits fully encodable at first); see Research, Results.
<!-- source: docs/research/phase0/PHASE0_RESULTS.md -->

## Impact and communication {#judging-impact-and-communication}

**Evidence.** Tasks whose correctness never depended on a model are a clean yardstick for AI coding systems, with no training-data contamination of the new behaviour (novelty checked at and after the pin). This UI, its tour and the static export make every number traceable to a file.
<!-- source: docs/hackathon/explainer-notes.md; research/phase5:docs/research/phase5/PHASE5_RESULTS.md -->

**Limits.** Agent difficulty (how hard the tasks are for real agents) is not measured yet; Wave 1 started it and has not reported.
<!-- source: research/wave1:docs/research/wave1/PROGRESS.md -->

## Measured limits {#limits}

- **One repository so far.** All tasks are on pallets/click at one pinned commit; the factory's adapter boundary is designed for more (zod is planned).
- **Coverage of real history is low.** The spec language describes a small share of the repository's real feature commits, and unseen commits less than seen ones ({{metric:rq1.phase1_heldout}} held-out commits encodable in Phase 1, {{metric:rq1.phase2_b3}} in Phase 2's last blind batch).
- **Model rungs are not deterministic.** The writer's patches were byte-identical across runs in {{metric:p3.repro}} items; the advisor fixed this with replayable decision logs.
- **Task difficulty for agents is not measured yet.**
<!-- source: docs/research/phase1/PHASE1_RESULTS.md; docs/research/phase2/PHASE2_RESULTS.md; docs/research/phase3/PHASE3_RESULTS.md; KNOWN_LIMITATIONS.md -->

## AI use {#ai-use}

- **Specs:** not generated by the pipeline: authored by Claude Code at the owner's direction (declared; recorded with the label `human-authored` in each contract), or enumerated by code (the 3 spec-generation tasks).
- **Expected answers, tests, instructions:** code only (the interpreter and renderers).
- **Reference patches:** code first; a model only in the advisor rung (chooses among code-listed edits) or the writer rung (writes a patch), each accepted only by running tests and Harbor.
- **Wrong patches:** compiled from spec mutants; some by the advisor or writer, each kept only if the tests kill it.
- **Step 3 contracts:** drafted by models, checked by code, accepted only by Harbor evidence.
- **This UI's narrative text:** drafted by Claude Code from the repository's documents; marked draft for the owner.
<!-- source: MANUAL_EDITS.md; contracts/research-ir/max-uses/contract.toml; contracts/click/generated/format-test-result/contract.toml -->

## Manual edits {#manual-edits}

No generated package file was edited by hand; each package's build record lists the hash of every file. What is written by hand is the factory's input (specs and contracts), and each manual edit is listed in `MANUAL_EDITS.md`.
<!-- source: MANUAL_EDITS.md -->
