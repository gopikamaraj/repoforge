# RepoForge: technical explanation

One page for the five headings the participant guide asks for. Every claim links to the file that holds the evidence. This is the v1.8 submission (the task set is unchanged since v1.6): **18 counted tasks on pallets/click 8.5.1** (16 new features, 2 behaviour changes), plus 3 reference examples that are not counted. Longer treatments: `docs/ARCHITECTURE.md`, `docs/RESULTS.md`, `ARCHITECTURE_DECISIONS.md`, `PITCH_NUMBERS.md`.

## 1. Design decisions

- **Verification decides, not a model.** A package ships only if Harbor's own `nop` agent gives reward 0.0 and its `oracle` agent gives 1.0, and every wrong solution scores below 1.0 (`evidence/VALIDATION_SUMMARY.md`; raw output in `evidence/validation/<task>/official/`). **Models propose; code decides.** In the 4 model-led tasks the tests and wrong solutions are themselves model-written: Harbor's runs of them accepted those tasks, and nothing checks them against a spec.
- **Intent compilation** (14 of the 18 counted tasks). A requirement is written once as a typed IR spec. Code compiles it into the instruction, the tests (expected outcomes computed by the IR interpreter), the wrong solutions (spec mutants), and the reference code (a ladder of bindings, search, a candidate bundle and an advisor). `docs/ARCHITECTURE.md`.
- **Code owns every decision it can.** Models propose; code decides. In spec generation and the advisor, the model picks ids from short lists that code wrote, and each pick is logged and is replayable from the decision log with no model (`repoforge specgen replay`). In the writer rung and the model-led tier a model writes code or a whole contract, accepted only by running it.
- **Formal check of the answers.** Lean 4 (core only) kernel-checks each expected answer and each mutant for the 14 counted tasks that have an IR spec: 11 fully certified, 3 partial (808 of 877 cases, 34 of 40 mutants). Lean agrees with the Python interpreter on 1,000+ seeded inputs per task (`lean/certificates/summary.json`).
- **The guide's reward, in `tests/score.py`.** Fail-to-pass tests are the feature tests that fail at the pin (`tests/fail_to_pass.json`); click's own suite and the feature tests that already pass at the pin are pass-to-pass (`tests/pass_to_pass.json`). Reward 0.0 if any pass-to-pass test fails; 1.0 if every fail-to-pass test passes; otherwise the share passing. The score runs as root and the tests as an unprivileged user; this narrows, and does not close, the known gap that code under test might forge a test report (`KNOWN_LIMITATIONS.md`, KL-1).
- **Repeatability.** Each task is built twice from its contract; the package files and the image file trees must be identical (21 of 21). Harbor judged build 1 (V16-D4).
- **Package format.** `instruction.md`, `solution/`, `tests/`, `environment/`, `task.toml` with `base_commit` (the 40-character commit), `license` and provenance. `docs/release/V16_DECISIONS.md`.

## 2. Core assumptions

- **One repository per submission.** All counted tasks are on pallets/click at `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (tag 8.5.1), so the base commit is always the unmodified upstream commit. No task starts from a modified tree. The earlier bug-fix flow exists but is outside Track 1 scope, and no bug-fix task is submitted (`LIMITATIONS.md`).
- **A feature is describable as operations on a parameter.** The IR covers validate, transform, combine and error-message operations on click parameters. The world engine found 13 peer-backed gaps in click and none fitted the catalogue as ranked (`docs/research/world/WORLD_RESULTS.md`); no counted task comes from them. Tasks without a spec form the model-led tier.
- **Click's own test suite is the regression oracle.** 2,434 tests pass at the pin in the task image; a task never changes them.
- **No network in tests.** The image is built with dependencies from the lock file, and the v1.6 audit found no test that uses the network (a static check, `docs/release/evidence/v16/00-compliance-audit.md`); a run of one task with the network disabled is listed as unverified in `LIMITATIONS.md` if not done.
- **Docker and Linux containers.** Development was on Windows 11 with Docker Desktop; all task execution is in Linux containers (ADR-023).
- **Wrong solutions are plausible mutants, not exhaustive.** A mutant that happens to be equivalent to the reference is detected and dropped; a task with fewer mutants is reported as it is (`LIMITATIONS.md`).

## 3. Reused components

Full list with versions and licences: `DISCLOSURE.md`. In short:
- **Target:** pallets/click 8.5.1 (BSD-3-Clause), cloned into `workspace/`, not redistributed.
- **Task runner:** Harbor 0.25.0 (Apache-2.0): task format, `nop` and `oracle` agents, `harbor run`.
- **Libraries:** Pydantic, Typer, PyYAML, LibCST (AST-anchored edits), Hypothesis (laws of the interpreter), pytest, python-dotenv.
- **Tools:** Docker (builds and runs every image), Lean 4 v4.36.0 via elan (core only, no Mathlib), `python:3.12-slim` and uv (digest-pinned).
- **Build-time pinning is incomplete.** The base image and the uv image are pinned by digest, `git`, `ca-certificates` and `less` by exact apt version, and click's dependencies by its `uv.lock` with hashes. Two things are not: `flit_core`, click's build backend, is fetched at build time within `>=3.11,<4` (it is not in `uv.lock`), and apt reads the live Debian mirrors, so unpinned dependencies of the three packages can move and a withdrawn version breaks the build. The v1.6 build logs do not record which `flit_core` or apt dependency versions were used. Fix (roadmap): pin the build backend with a hash and use a snapshot mirror.
- **Dev only, not shipped:** Playwright and Pillow (screenshots), Google Stitch SDK (UI design references).
- **Not reused, ours:** the IR and interpreter, the case and mutant generators, the instruction renderer, the reference ladder, the Lean library `RepoForgeIR`, the packager and the validators.

## 4. Model choices (every model and tool used)

| What | Model or tool | Where it was used | Where it is recorded |
|---|---|---|---|
| Writing the factory's source, tests and documents | **Claude Code** (Anthropic; Claude Opus 5.5 and Claude Sonnet 5.5 by the commit trailers), under the owner's direction | the whole repository; the IR specs not generated by the pipeline | `DISCLOSURE.md` (AI use); `ARCHITECTURE_DECISIONS.md` |
| Step 3 drafting, cloud | **Gemini** (`gemini-3.8-flash`) | drafted the whole contract of 2 counted tasks (`format-test-result`, `missing-prerequisite-error`); then turned off (ADR-027) | `DISCLOSURE.md` (AI use table) |
| Step 3 drafting, cloud | **Claude Code CLI** (`claude-cli`, Opus), with Ollama | the spec and implementation roles of 1 counted task (`pass-meta-key-factory`) | same |
| Step 3b drafting, local | **Ollama** `gemma4:26b` (failover `gemma4:31b`) | the local flow drafted `format-help-list` | `docs/evidence/step3b/STEP3B_RESULTS.md` |
| Spec generation round 2, local | **Ollama** `gemma4:26b` | chose ids from code-made lists (72 calls in the counted run) for 3 counted tasks; code made every edit | `docs/research/specgen2/` and its decision logs |
| Advisor ranker (Phase 5) | **Ollama** `gemma4:26b` in research; the code ranker in the release | ranks candidate reference patches | `docs/release/DRIFT.md` |
| World context engine and tier promotion (research) | **Ollama** `gemma4:26b` / `gemma4:31b` | 536 and 4 calls; produced no counted task | `docs/research/world/`, `docs/research/promote/` |
| Agent evaluation (3 Dec 2026), **evaluation only** | Harbor 0.25.0's built-in **mini-SWE-agent 2.4.6** with local Ollama `qwen3-coder:30b`, `devstral-small-2:24b`, `gemma4:31b` | tried to solve 6 shipped tasks; built, drafted and changed **no** task | `docs/research/agents/AGENT_EVAL_RESULTS.md` |
| Intent synthesis (research, v1.8) | **Ollama** `gemma4:31b` | chose from code-made lists, ranked and wrote code; 5 accepted packages, none counted | `docs/research/intent/INTENT_RESULTS.md` |
| Agent evaluation round 2 and model smoke test (4 Dec) | **Ollama** `devstral-small-2:24b`, `gemma4:31b` | evaluation and testing only | `docs/research/agents/round2/` |
| The v1.6 release work | **no model** | rebuild, validation, summaries | every captured session records `model_calls: 0` (`DISCLOSURE.md`) |

Of the 6 tasks in the agent evaluation, **Gemini (`gemini-3.8-flash`) drafted `format-test-result`**, and `gemma4:26b` chose ids for `trim-value-min-size-value-regex` (spec generation round 2), the same model family as the evaluated `gemma4:31b`. Discarded set-up runs, not counted, also used `qwen2.5-coder:32b`, `qwen3.8:27b` and `gpt-oss:20b`; they are kept on the branch `research/agents`.

The tier of each counted task (8 deterministic, 6 hybrid, 4 model-led) says how much a model touched the work after its input; `tasks/SUBMISSION_SET.md` lists it per task. The deterministic tier means deterministic derivation: everything after the spec is produced by code. The input specs of the deterministic and hybrid tiers were written by Claude Code sessions (the three specgen tasks: chosen by gemma from code-made lists); their wording ships in the instructions. No API key is in any committed file.

**Model use and cost.** Rebuilding and validating the release makes no model calls and costs nothing. The pipeline's own models are local (gemma4 through Ollama). During development, Gemini's paid API (`gemini-3.8-flash`) drafted two model-led tasks (`format-test-result`, `missing-prerequisite-error`) and the `claude-cli` backend one (`pass-meta-key-factory`); agent evaluation used local models only.

## 5. Task variation strategy

- **Engineered, then measured.** The 18 counted tasks cover 12 behaviour families (types, option features, help formatting, environment variables, context and others), 2 task types (16 feature, 2 change), and 3 tiers.
- **Different rules and interactions.** A task combines operations (for example `trim-value-min-size-value-regex` adds three interacting rules to click's `Path` type: strip whitespace, a minimum size, and a pattern). In the spec-based tasks each wrong solution comes from one spec mutant (one patch is broader than its mutant, `LIMITATIONS.md`); in the model-led tasks the wrong solutions are model-written.
- **A strict gate against near-duplicates.** Two tasks are "strict-distinct" when the Jaccard overlap of their reference patches' functions and changed lines is below 0.5 (S_site). The nearest pair in the counted set scores at most 0.333. The gate measures sites only; one known caveat (`strip-value` behaves like an earlier strip task that is not shipped) is flagged in `tasks/SUBMISSION_SET.md`. 11 accepted contracts were excluded as duplicates or as not rebuildable.
- **Measured, not claimed.** `repoforge variation report` and `docs/variation/` give per-pair distances. The description is descriptive only; it is not a quality score.
- **What is not varied.** One repository; no bug-fix tasks; one language. The same IR spec also compiles to zod, shown as a portability demonstration in `examples/portability/zod/`, not part of the submission.

## What we tried and what it showed

Research results; none of it is counted.

- **IR loop, round 1: the catalogue is the bottleneck.** Asked for free-form specifications, the local model answered that it needed a new operation for all 30 of 30 ideas; the no-model enumerator got 1 candidate certified and nothing was built (`docs/research/ir-loop/IR_LOOP_RESULTS.md`).
- **The promotion gate refused what was not proved or did not generalise.** In round 1 a model-drafted operation was refused: its proofs did not compile and Gate A failed (`docs/research/ir-loop/evidence/05-promotion.txt`). Earlier, an operation whose laws were proved was refused because it reproduced 5 of 6 held-out cases (`docs/research/promote/PROMOTION_RESULTS.md`).
- **Intent synthesis: choosing from lists worked better than writing specs.** From one click pin, 30 ideas gave 16 specs, 11 Lean-certified and 5 Harbor-accepted packages; the enumerator and the free-form specs gave none. The five are single-rule new parameter types with misleading names, and the proposal lists were shaped on development results (`docs/research/intent/INTENT_RESULTS.md`). One model, one repository, one run per source.
