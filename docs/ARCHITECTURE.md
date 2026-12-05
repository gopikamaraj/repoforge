# RepoForge architecture

RepoForge is a factory that turns a pinned repository (pallets/click 8.5.1, `cf19179e`) into validated Harbor v0.25 task packages. Three ideas run through it:
- **Verification decides.** A model may propose or rank, but a package ships only when Harbor's matrix accepts it.
- **Code owns every decision it can.** Tests, expected outcomes, instructions and wrong solutions are derived by code wherever possible.
- **Everything is recorded.** Every run is a captured session that can be replayed, re-run step by step, or rebuilt byte for byte.

**The method is intent compilation.** A requirement is written once as a typed IR spec (the intent). Code then compiles it into everything a task needs:
- the **instruction** an agent reads;
- the **tests**, with expected outcomes computed by the IR interpreter;
- the **wrong solutions**, compiled from spec mutants;
- the **code**, through the reference ladder.

A model may draft the intent or choose among options code lists, but it never decides what is correct. The LLM-first flow (Tier A below) is the uncompiled baseline the method is measured against.

Decisions are in `ARCHITECTURE_DECISIONS.md` (ADR-001 to ADR-031, ADR-R1 to ADR-R10, ADR-UI-1).

> **Two meanings of "tier".** "Tier A" and "Tier B" below name the two *flows* (LLM-first, spec-compiled). The **task tiers** (deterministic, hybrid, model-led, reference) label each shipped package by how much of it a model made; see [Task tiers](#task-tiers).

## The pipeline

```mermaid
flowchart LR
    subgraph inputs[Inputs]
        R[Pinned repo<br/>click 8.5.1]
        C1[Feature contract<br/>hand-written or model-drafted]
        S1[IR spec<br/>hand-written or enumerated by code]
    end
    subgraph llm[Tier A: LLM-first flow]
        D[Drafting chain<br/>idea, spec, tests, code, adversary]
        LC[Local checks<br/>apply, run, kill]
    end
    subgraph sc[Tier B: spec-compiled flow]
        I[Spec interpreter<br/>expected outcomes]
        T[Tests<br/>cases, guards, differential rows]
        L[Code ladder<br/>binding, search, bundle, advisor, writer]
        M[Spec mutants<br/>wrong patches]
        N[Instruction<br/>rendered from the spec]
        LE[Lean certify<br/>kernel-checked]
    end
    K[Contract<br/>contract.toml + files]
    B[task build<br/>render + Docker calibration]
    V[task validate<br/>Harbor matrix]
    P[Package<br/>tasks/...]
    R --> D
    C1 --> K
    D --> LC --> K
    S1 --> I --> T
    S1 --> L
    S1 --> M
    S1 --> N
    T --> LE
    M --> LE
    L --> K
    T --> K
    M --> K
    N --> K
    K --> B --> V --> P
```

Both tiers produce the same thing: a **feature contract** (`docs/contract-format.md`). It holds the instruction, the reference patch, the feature tests, the wrong patches (each with the tests it must fail), and the pin.

From the contract on, one path builds and judges every task:

1. **`repoforge task build`** renders the Harbor package: `task.toml`, `instruction.md`, `environment/Dockerfile`, `solution/solve.sh` with `patch.diff`, and `tests/test.sh` with the feature and regression suites. It then **calibrates** the package in Docker:
   - the baseline (the pin with no patch) must pass the repository's own suite (2,434 tests);
   - the reference must pass every feature test;
   - guard tests must pass with and without the change.
2. **`repoforge task validate`** runs `harbor run` for:
   - the oracle (reward 1);
   - nop (reward 0: feature tests fail, regression passes);
   - every wrong patch (reward 0, each failing its declared tests);
   - an oracle repeat (reward 1).

   The package is ACCEPTED only if every run matches. A Docker failure gives UNVERIFIED, never a pass.

## Tier A: the LLM-first flow (Steps 1 to 3c)

`repoforge factory generate` plans a cell of the variation grid: task type, area, rule kind, API surface and rule count. A drafting chain then writes the contract, and code checks every piece before the factory accepts it. There are two variants:
- **Step 3 (`--flow direct`, the default):** one drafting call per role (spec, tests, implementation, adversary). Paid backends are refused unless `REPOFORGE_ALLOW_PAID_BACKENDS=true` (ADR-027).
- **Step 3b/3c (`--flow local`):** Ollama only. Code renders the instruction and the tests, the model fills small checked gaps, and every decision is code's (ADR-028, ADR-029).

Every model call is recorded under `drafts/<run-id>/`, and `--replay-from` re-runs a recorded run with no model. Step 2's hand-written contracts (`contracts/click/*`) go through the same build and validation path; they ship as reference examples.

## Tier B: the spec-compiled flow (research Phases 0 to 5, Lean, specgen)

The input is an **IR spec** (`repoforge-ir/1`, `src/repoforge/ir/`). It declares:
- the public API the feature adds;
- a fixture command;
- a DAG of typed operations, such as `read_source`, `resolve_precedence`, `validate`, `transform`, `conflict`, `accumulate`, `format_error` and `help_fragment`.

Everything else is derived by `scripts/research/pipeline.py`, run as steps through the stepper (`stepper/flows/spec_compiled.py`):

| Step | What it does | Who decides |
|---|---|---|
| cases | The **interpreter** (`ir/interpreter.py`, pure Python, no CLI library) computes each case's exact outcome: values and sources, or the error class, message and exit code. Its laws are property-tested with Hypothesis. | code |
| tests | Behaviour cases, guard cases (the fixture without the new keyword must behave exactly as before) and 40 differential rows are rendered into a pytest module. | code |
| reference | The **code ladder** (`synth/compile.py`), below. | code, or a model choosing among code-made candidates |
| mutants | One IR node is changed, compiled through the same ladder, and kept only if the generated tests catch it. These become the wrong patches. | code |
| instruction | Rendered from the spec and the public cases, then checked for leaks. | code |
| certify | Lean certificates (below). | code + the Lean kernel |
| contract | Assembled, with each artefact's rung recorded (`reference_provenance`, `wrong_patches_provenance`). | code |

**The code ladder** tries each rung in turn and stops at the first patch that passes the spec's tests:

1. **binding:** per-repo code templates with named holes, edited with libcst at AST anchors (`adapters/click_bindings/`).
2. **search:** holes filled by enumerative search over insertion points, names in scope and helpers.
3. **bundle / advisor:** code lists the candidates: sites from an AST index and call graph, 16 edit templates, fills from the scope and the spec's literals, and kinds that create code (new keyword, check, transform, help item). Candidates combine into bundles that are stacked best-first (ADR-R4, ADR-R5).
   - A **ranker** orders the lists: the **heuristic** (code), a **seeded random** ranker, or the **model**. The model answers typed questions (locate, template, fill, assign, diagnose) whose answers are JSON-schema enums of the listed ids, so it can only choose.
   - Every question and answer goes into a decision log, and `repoforge advisor replay` rebuilds the accepted patch byte for byte with no model.
   - `--advisor log:<record>` replays a model-ranked run's answers against the current code. It stops on any question the log does not hold.
4. **writer** (Phase 3, `synth/llm_patch.py`): a local model writes SEARCH/REPLACE edits, accepted only if the tests pass. No shipped task uses this rung after the release rebuild.

**Spec generation** (`repoforge factory generate --repo click`, `specgen/`) removes the hand-written spec:
- code enumerates candidate specs per grid cell, from a hand-chosen catalogue of rules and slots;
- filters for reachability, interaction, novelty and predicted duplicate sites prune them;
- a model only chooses ids from the lists code made, and every choice is logged;
- `repoforge specgen replay` rebuilds the spec byte for byte with no model (ADR-R7, ADR-R8).

## The Lean layer

`lean/` holds a second, total interpreter of the IR, written in core Lean 4 (v4.36.0, no Mathlib). `repoforge lean certify <task>` generates a module from the task's committed test module, in which:
- every test's expected outcome, computed by the Lean interpreter, is proved equal to the Python interpreter's (`decide +kernel`);
- each shipped wrong patch's spec mutant is proved to differ from the spec on a test that caught it;
- reachability is checked: every rule node is reached by some committed test.

Seven laws of the operations are proved for all inputs. Lean proves nothing about the repository's code, so Harbor stays the judge of the code (ADR-R6).

## Capture, sessions and the debugger

- **Every run is a captured session** (`.repoforge/sessions/`, ADR-030, ADR-031). This covers every CLI pipeline command, every research script and the spec-compiled flow.
- **Capture records:** file reads and writes (by hash), commands (argv, exit code, output, Docker image id), model calls, decisions at named choice points, and sub-steps.
- **Storage:** content goes into a shared, redacted, content-addressed blob store.
- **Re-running:** `repoforge sessions rerun` re-runs any step alone from its checkpoint, and `repoforge sessions verify` checks each step for capture, re-runnability and reproducibility.
- **Model gate:** every model call passes a gate. In a debug session the owner can send the call live, edit it, reuse a recorded response or paste one.
- **The UI** (`repoforge ui`, 127.0.0.1 only) shows:
  - Code Factory and Research pages, computed from committed evidence;
  - the trace views;
  - the step debugger.

  POSTs need a per-launch token, the page's Origin and Host. `repoforge ui export` writes a static snapshot after a secret scan.

## Task tiers

Every shipped package has a tier, computed from its contract's provenance fields and, for a generated spec, from a byte-for-byte replay of its decision log (`scripts/release/tiers.py`, `tasks/SUBMISSION_SET.md`):

| Tier | Rule | Shipped (v1.1) |
|---|---|---|
| **deterministic** | deterministic derivation: everything after the spec is produced by code: an IR spec; tests, instruction, reference and wrong patches by code or search; any model choice is replayable from the decision log, byte for byte | 8 |
| **hybrid** | an IR spec and deterministic tests, but the reference or wrong patches come from the advisor (bundle) or writer rung, or a model choice that does not replay | 6 |
| **model-led** | no IR spec (the LLM-first flow); tests and reference accepted only by Harbor | 4 |
| **reference** | a hand-written example, not counted | 5 |

The input specs of the deterministic and hybrid tiers were written by Claude Code sessions (the three specgen tasks: chosen by gemma from code-made lists); their wording ships in the instructions.

## The world context engine (research, `src/repoforge/world/`, ADR-R9)

The engine is a source of feature *ideas* grounded in other software, instead of the enumerator's grid. It runs in five stages:

1. **Inventory (Stage 2):**
   - The model proposes application domains and real libraries.
   - Code checks that each library exists, records its licence and caches its docs. The cache is git-ignored; its index is committed.
2. **Extraction (Stage 3):**
   - Capabilities are extracted from the cached docs.
   - Each quote must match the cache verbatim at its offset, and each example must be literal.
3. **Fitting (Stage 4):**
   - A target repository is fitted into the world graph.
   - A capability counts as present only with a symbol that exists in the target, and as absent only when the mechanical checks find nothing (the mechanical result wins).
4. **Gaps (Stage 5):**
   - A capability that peers have and the target lacks becomes a ranked gap, with scenarios.
   - The ranking uses the families of the target's existing tasks.
5. **Mapping:**
   - A gap is mapped onto the IR catalogue.
   - A mapping is accepted only if the interpreter reproduces the capability's examples.
   - Accepted mappings feed the unchanged specgen pipeline (`factory generate --from-world`).

**Replay:** every model answer is stored in a decision log keyed by the prompt's SHA-256, and `--mode replay` re-runs a stage from the log and the cache with no model and no network.

**Result:** in the research run, 0 click gaps mapped onto the catalogue, so the engine produced no task (`docs/RESULTS.md`).

## Tier promotion (research, `src/repoforge/promote/`, ADR-R10)

A behaviour moves up a tier (model-led → hybrid → deterministic) only through gates that code decides:

1. **Demand.**
   - Demand items are model-led tasks with verified case tables, plus world gaps and world candidates that lacked an operation.
   - Code groups them by behaviour class and example shape; the model may only name merges by id.
   - A deterministic score picks a group, and a seeded split holds one item out.
2. **Operation.** A new IR operation is added as an extension package under `src/repoforge/ir/extensions/<op>/`. It holds:
   - its schema and pure semantics;
   - at least 3 laws (Hypothesis);
   - a deriver;
   - at least 2 mutation operators;
   - a proposal.
3. **Gate A (model-led → hybrid).**
   - The operation must reproduce 100% of the calibration items' cases. Disagreements are triaged; the tasks are never edited.
   - It is then frozen, by commit and by a digest of its code.
   - Frozen, it must reproduce every case of the held-out item.
4. **Gate B (hybrid → deterministic):** target bindings that replay the item's cases in Docker. Not built yet.

**Commands:** `repoforge promote status` and `repoforge promote calibrate --group <id>` re-run every gate from committed files, with no model.

**Result:** the first run's Gate A failed (held-out 5 of 6), so nothing was promoted.

## Guardrails

- **A closed catalogue with effect tags.**
  - Every IR operation carries effect tags.
  - `world/policy.toml` forbids network, process execution, file writes, deletion, secrets and code evaluation.
  - Because no catalogue operation carries a forbidden effect, a capability that needs one cannot be expressed as a spec at all.
- **Lean-proved policy invariants** (`lean/RepoForgeIR/Laws/Policy.lean`, ∀ specs and inputs, standard axioms):
  - **I1:** every error comes from a `format_error` node.
  - **I3, the template half:** an error renders exactly its node's declared fields.
  - **I4:** the evaluator is total and deterministic.
  - I2 and the code half of I3 are checked in code only.
- **The secret-echo policy** (`src/repoforge/ir/policy.py`, final merge). A parameter whose name suggests a secret never has its value rendered in an error message, help text or example output. It is enforced in three places:
  - the spec lint;
  - the specgen message-template filter;
  - the instruction renderer.

  With I3, a spec that passes the lint cannot render the value.
- **The free-text filter.** Capability descriptions and scenarios pass a deterministic word and secret-shape filter, then a model classifier; flagged text goes to `world/review/`. This is a filter, not a proof.

## Where AI is used, and where it is not

| Artefact | LLM-first flow | Spec-compiled flow |
|---|---|---|
| Task idea / spec | model-drafted (Step 3), or hand-written (Step 2) | hand-written IR, or **enumerated by code** with the model choosing ids (specgen) |
| Tests and expected outcomes | model-drafted and checked (Step 3); code-rendered from model-filled slots (local flow) | **code**: the spec interpreter decides them |
| Reference patch | model-written, accepted by tests | **code** (binding, search, bundle); the advisor's ranker may be a model that only chooses among code-made candidates |
| Wrong patches | model-drafted adversary, checked to fail | **code**: spec mutants compiled through the same ladder |
| Instruction | model-drafted (Step 3); code-rendered (local flow) | **code** |
| Acceptance | Harbor | Harbor (plus Lean for the tests' expected outcomes) |

- **The factory's own source** was written with Claude Code; `DISCLOSURE.md` has the details.
- **Local models:** Ollama `gemma4:26b`, with `gemma4:31b` as failover.
- **Paid models:** Gemini (Step 3 run 3) and claude-cli (Step 3 run 4) drafted three shipped Step 3 contracts.
- **Since then,** paid backends are off by default.

## Repository independence

- Core packages (`ir/`, `synth/`, `advisor/`, `specgen/`, `lean/`) never name a repository; `test_core_never_mentions_a_specific_repository` enforces this.
- Repository knowledge lives in adapters: `adapters/click*` holds build and test commands, result parsing, bindings, raise forms and owner access.
- The pin comes from `study.json`.
- Only one adapter, click, exists today (LIMITATIONS.md).
