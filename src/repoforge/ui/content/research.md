---
status: draft
owner_review: drafted by Claude Code from docs/research/phase*/PHASE*_RESULTS.md and the decision files; each claim is followed by its source.
---

## The objective {#objective}

**Can coding tasks be *compiled* from a precise spec, so that correctness never depends on AI, with AI used only where code can't reach?**

The research track tests this one phase at a time on a real repository (pallets/click): write a feature as a typed spec, let code derive the right answers, the tests and the wrong solutions, and climb a ladder from code to models only for the code patch itself.
<!-- source: docs/research/phase0/PHASE0_RESULTS.md; docs/research/phase4/PHASE4_RESULTS.md -->

## Why it matters {#why}

When a model writes both a task's solution and its tests, an evaluation can only be as right as that model. Tasks whose expected answers come from an interpreter, and whose wrong solutions are known to be caught, measure AI coding systems against something that does not share their mistakes. Fresh behaviour that does not exist in the repository also avoids training-data contamination.
<!-- source: docs/hackathon/explainer-notes.md; docs/research/phase3/PHASE3_RESULTS.md -->

## Sixty seconds {#stepthrough}

- **Feature idea**: a new behaviour that click does not have at the pinned commit, chosen for an uncovered grid cell.
- **Spec (IR)**: the feature written once as typed operations: sources, precedence, checks, error templates.
- **Interpreter**: code runs the spec on every derived case and computes the right answer; no model is asked.
- **Tests and wrong solutions**: the answers become behaviour and guard tests; each spec mutant becomes a wrong patch that must fail them.
- **Code ladder**: bindings, then search, then a model that only chooses among code-listed edits, then a model writer, then a human.
- **Harbor proves it**: reference reward 1, no patch 0, every wrong solution below 1.0, and a repeat; otherwise the task is not counted.
<!-- source: docs/research/phase0/PHASE0_RESULTS.md; src/repoforge/stepper/flows/spec_compiled.py -->

## Headline findings {#findings}

- **Correctness artefacts are made by code.** Tests and instructions of {{metric:ladder.code_share}} counted tasks came from code. [How we know](#/research/results)
- **New tasks with new behaviour:** {{metric:tasks.accepted_new_behaviour}} ACCEPTED, and {{metric:prov.no_model_code}} references contain no model-written code. [How we know](#/research/results)
- **Model answers carry information, but only inside code's lists.** With the same lists and budgets, the model accepted {{metric:p4.mhr.dev_model}}, the generator's own order {{metric:p4.mhr.dev_heuristic}}, random answers {{metric:p4.mhr.dev_random}}. [How we know](#/research/results)
- **Replay makes model rungs reproducible.** Writer patches matched across runs in {{metric:p3.repro}} items; advisor patches rebuild byte-identical from decision logs ({{metric:replay.phase4}}, then {{metric:replay.phase5}}). [How we know](#/research/results)
- **The honest limit: coverage of real history is low.** {{metric:rq1.phase0}} commits fully encodable at first; unseen commits stayed low. [How we know](#/research/results)
<!-- source: research/phase5:PITCH_NUMBERS.md; docs/research/phase4/PHASE4_RESULTS.md; docs/research/phase0/PHASE0_RESULTS.md -->

## How it works {#how-intro}

Click a block to see what it does, who does it, a real input and output from a committed run (the max-uses task), what was expected and what happened.

### spec
**What and why.** The feature is written once as typed operations (read a source, resolve precedence, accumulate, validate, format an error). Everything else is derived from it, so a mistake shows up everywhere at once instead of hiding in one artefact.
**Who.** human
**Expected.** The spec loads and validates against the IR schema.
<!-- source: docs/research/phase0/ir.md -->

### oracle
**What and why.** The interpreter runs the spec on cases derived from it (each source alone, source pairs, boundaries) and records the outcome: values, or the exact error and exit code.
**Who.** code
**Expected.** The interpreter agrees with hand-written implementations.
<!-- source: docs/research/phase0/PHASE0_RESULTS.md -->

### tests
**What and why.** Each case becomes a test; guard tests run the same command without the new keyword and check that nothing changed.
**Who.** code
**Expected.** At the pin, behaviour tests fail and guards pass; with the reference, all pass.
<!-- source: docs/research/phase0/PHASE0_RESULTS.md -->

### reference
**What and why.** The code ladder fills the edit: hand-written bindings at known anchors, then search over the holes, then the advisor, then the writer.
**Who.** search
**Expected.** A patch that makes every generated test pass and breaks no existing test.
<!-- source: docs/research/phase4/PHASE4_RESULTS.md -->

### mutants
**What and why.** Each mutant changes one rule of the spec (a boundary, a source, an error field); its patch is compiled the same way and kept only if the tests catch it.
**Who.** code
**Expected.** Every compiled, non-equivalent mutant is killed.
<!-- source: docs/research/phase0/PHASE0_RESULTS.md -->

### instruction
**What and why.** The task text is rendered from the spec, with a leak check so it never quotes the hidden cases or the solution.
**Who.** code
**Expected.** No leaks.
<!-- source: docs/research/phase0/PHASE0_RESULTS.md -->

### harbor
**What and why.** The package is built and Harbor runs the oracle, nop, every wrong solution and a repeat in separate containers.
**Who.** harbor
**Expected.** Oracle 1, nop 0, every wrong solution below 1.0, repeat 1: ACCEPTED.
<!-- source: docs/evidence/step2/STEP2_RESULTS.md -->

## The code ladder {#ladder}

Each artefact records which rung made it. Code is tried first; a model is used only where code leaves a gap, and every model output is accepted only by running tests. The bars count the rung of each counted task's reference patch.
<!-- source: docs/research/phase4/PHASE4_RESULTS.md; research/phase5:PITCH_NUMBERS.md -->

## LLM-Modulo: the model chooses, code edits {#modulo}

In the advisor rung the model never writes code. Code lists the sites, the edit kinds and the concrete edits; the model answers typed questions whose answers must be ids from those lists (a JSON-schema enum). Code makes the edit and the tests decide. Every question, answer and check goes into a decision log, and `repoforge advisor replay` rebuilds the accepted patch from the log alone, with no model.
<!-- source: docs/research/phase4/PHASE4_RESULTS.md -->

## Journey {#journey-intro}

Each phase asked one question, set its targets before running, and reported them met or missed. Missed targets are shown as they are: they decided what the next phase tried.

### phase-0
**Question.** Is a typed spec enough to derive a correct reference, tests, wrong solutions and the instruction with code only?
**Built.** The IR and interpreter, bindings and enumerative search, the test and mutant generators.
**Taught.** Yes inside its domain, but the catalogue covered little of click's real history.
**Next.** Grow the catalogue from real commits.
<!-- source: docs/research/phase0/PHASE0_RESULTS.md -->

### phase-1
**Question.** Can the catalogue be grown to cover real feature work?
**Built.** New operation families (flag activation, merge, declaration checks, help fragments) and a replay harness.
**Taught.** Coverage grew on the commits it was fitted to, and did not transfer to unseen ones.
**Next.** Test generalisation blind.
<!-- source: docs/research/phase1/PHASE1_RESULTS.md -->

### phase-2
**Question.** Does it generalise to unseen commits?
**Built.** An era model of click's behaviour, blind batches, and an extension protocol.
**Taught.** The specs were right; the bindings (the code side) were the wall.
**Next.** Let a model write the code, with code deciding correctness.
<!-- source: docs/research/phase2/PHASE2_RESULTS.md -->

### phase-3
**Question.** Can a model write the code patch while code decides correctness?
**Built.** A writer rung with counterexample rounds, and model-written mutant patches.
**Taught.** It closes some binding gaps, but the answer format wasted calls and its patches were not reproducible.
**Next.** Ask the model typed questions instead of asking for code.
<!-- source: docs/research/phase3/PHASE3_RESULTS.md -->

### phase-4
**Question.** If code lists the options and the model only chooses, is that better and reproducible?
**Built.** A candidate generator, typed questions, three rankers, decision logs and replay.
**Taught.** The answers carry information and replay is exact, but multi-site features had no single candidate.
**Next.** Kinds that create code, and stacking partial edits.
<!-- source: docs/research/phase4/PHASE4_RESULTS.md -->

### phase-5
**Question.** With code-creating kinds and stacking, can the advisor build new tasks with new behaviour?
**Built.** Code-creating edit kinds, bundles of edits, a strict in-loop gate, a build-twice check.
**Taught.** Yes for one family of features, with byte-identical replay; three more accepted tasks were duplicates.
**Next.** Kinds beyond a new keyword, and a duplicate check before building.
<!-- source: research/phase5:docs/research/phase5/PHASE5_RESULTS.md -->

### wave-1
**Question.** How hard are the tasks for a real coding agent?
**Built.** An agent runner on the local model, rule-coverage and metamorphic checks.
**Taught.** Not finished; the stage table shows where it stands.
**Next.** Finish the agent runs and report difficulty.
<!-- source: research/wave1:docs/research/wave1/PROGRESS.md -->

## Results {#results-intro}

Each chart is drawn from the evidence when the page renders; the source of every number is one click away.

## AI's role {#ai-role}

| Artefact | Who makes it | What accepts it |
|---|---|---|
| Feature spec (IR) | a person | the IR schema; then every derived check |
| Expected answers | code (the interpreter) | calibration against hand-written implementations |
| Tests and instruction | code | Docker runs at the pin and with the reference; leak check |
| Reference patch | code first (bindings, search); the advisor model chooses among code-listed edits; the writer model writes; a person last | the generated tests, the existing suite, then Harbor |
| Wrong patches | compiled from spec mutants (code, advisor or writer) | must fail some feature test; Harbor reward below 1.0 |
| Step 3 contracts | drafted by models | code checks, then Harbor evidence |
| Acceptance | Harbor | oracle 1, nop 0, wrong below 1.0, repeat 1 |
| This UI's narrative | drafted by Claude Code | the owner's review (marked draft) |
<!-- source: research/phase5:PITCH_NUMBERS.md; MANUAL_EDITS.md; docs/research/phase3/PHASE3_RESULTS.md -->

## Limits and next {#limits-intro}

The measured limitations and the next steps, taken from the latest phase report and the known-limitations file.

## Glossary {#glossary-intro}

Every term used in tooltips across both functions, searchable.
