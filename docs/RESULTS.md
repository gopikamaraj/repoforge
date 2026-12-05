# Results, one section per track

Each section gives the track's question, its headline result (met and missed targets alike), and the file that holds the evidence. Every number comes from a run whose output is committed. The current submission set and its validation are at the end.

## Hackathon flow (LLM-first)

### Step 1: one hand-made Harbor task
- **Question:** what does a correct, hard-to-shortcut Harbor task on click look like?
- **Result:** `click-conflicts-with` v1.1.0 got oracle 1, nop 0, and every wrong patch 0.
  - The tamper runs found KL-1: in-process report forgery (Tb) scored reward 1 under v1.0.0.
  - Since v1.1.0, `score.py`'s exit-code cross-check rejects it.
- **Evidence:** `docs/evidence/step1/STEP1_RESULTS.md`.

### Step 2: the factory
- **Question:** can contracts become validated packages with one command?
- **Result:** `repoforge factory run` built and validated **5 of 5** click contracts in 34.3 min, with all 27 Harbor runs succeeding on the first try. The tasks include two bugfix tasks and one change task.
- **Evidence:** `docs/evidence/step2/STEP2_RESULTS.md`.

### Step 3: models draft contracts
- **Question:** can models draft whole contracts that pass Harbor?
- **Result:** 3 ACCEPTED.
  - **Run 3**, with Gemini: format-test-result and missing-prerequisite-error. It was stopped on cost.
  - **Run 4**, with claude-cli and Ollama: pass-meta-key-factory.
- **Since then:** paid backends are off by default (ADR-027).
- **Evidence:** `docs/evidence/step3/runs/README.md`, `docs/evidence/step3/cost-reconciliation.md`.

### Step 3b and 3c: local models only
- **Question:** can a local model (Ollama `gemma4:26b`) do it, if code owns every decision?
- **Result:**
  - **Step 3b:** 1 of 15 attempts ACCEPTED (`click-format-help-list`), against a target of 4, using 709 calls.
  - **Step 3c tuning:** removed five of six mechanical fault types, but accepted the same 1 task, at 529 calls against 475 for Step 3b.
- **Evidence:** `docs/evidence/step3b/STEP3B_RESULTS.md`, `docs/evidence/step3c/STEP3C_RESULTS.md`.

## Research track (spec-compiled, deterministic first)

### Phase 0: a feature IR with a spec interpreter deciding expected outcomes
- **Result:** 3 new tasks ACCEPTED with 100% determinism and no model call. The interpreter matched hand-written code on 172 of 172 tests, and 95% of compiled spec mutants were killed.
- **Missed:** only 2 of 46 real click commits were fully encodable (RQ1 failed).
- **Evidence:** `docs/research/phase0/PHASE0_RESULTS.md`.

### Phase 1: grow the catalogue to cover real work
- **Result:** 4 of 4 new tasks ACCEPTED.
- **Missed:** dev coverage was 14 of 26, against a target of 75%. Held-out coverage was 1 of 14, against 60%.
- **Evidence:** `docs/research/phase1/PHASE1_RESULTS.md`.

### Phase 2: generalise to unseen commits
- **Result:** the semantics generalise. Every in-family blind commit was specified correctly from its message alone.
- **Missed:** the bindings do not generalise. Held-out coverage was 0 of 6 in each of three blind batches.
- **Evidence:** `docs/research/phase2/PHASE2_RESULTS.md`.

### Phase 3: a model writes the code
- **Result:** a local model writing patches reached 10 of 27 on calibration, against a target of 70%, and 3 of 6 factory tasks ACCEPTED, two of them with model-written references.
- **Missed:** every target. Output was not reproducible on long prompts.
- **Evidence:** `docs/research/phase3/PHASE3_RESULTS.md`.

### Phase 4: the model only answers typed questions
- **Result:**
  - site recall 88.9% held-out;
  - 0 of 865 calls hit the output cap, against 22% in Phase 3;
  - decision-log replay 21 of 21 byte-identical;
  - the 11 tasks re-validated 11 of 11.
- **Missed:** acceptance (2 of 9 held-out), and new tasks from the advisor (0).
- **Evidence:** `docs/research/phase4/PHASE4_RESULTS.md`.

### Phase 5: edits that create code, stacking, a strict gate
- **Result:** 3 new ACCEPTED tasks (variadic-min, count-cap, value-pattern), whose references were built by the bundle rung. All three score below 0.5 on both duplicate measures against the 22 existing tasks.
- **Evidence:** `docs/research/phase5/PHASE5_RESULTS.md`.

### Lean: certificates for the IR
- **Result:**
  - Lean's kernel checks every expected test outcome of 12 tasks and proves each shipped wrong patch's mutant differs from the spec;
  - 7 laws are proved for all inputs;
  - 9 of 11 accepted tasks were fully certified at the time.
- **Limit:** Lean proves nothing about click's own code.
- **Evidence:** `docs/research/lean/LEAN_RESULTS.md`.

### Spec generation, round 1
- **Result:** with no human-written spec, 6 specs went through the pipeline and 5 were ACCEPTED and Lean-certified.
- **Missed:** **0 counted**, because all five duplicate an existing task at the function level. Shape recall was 0 of 27.
- **Evidence:** `docs/research/specgen/SPECGEN_RESULTS.md`.

### Spec generation, round 2
- **Result:** **3 counted generated tasks**: a Path keyword with 3 interacting rules, a Choice keyword, and a Context setting. Each is ACCEPTED, Lean-certified, strict-distinct, built twice identically, and replayed from its log.
- **Disclosure:** the counted run as it happened counted 2; three generator fixes were followed by re-runs from the logs.
- **Missed:** the pre-registered duplicate measure failed calibration, and the changelog range is 0 of 27.
- **Evidence:** `docs/research/specgen2/SPECGEN2_RESULTS.md`.

### World context engine (merged after v1.0)
- **Inventory:** **12 domains, 64 libraries** (in 11 languages), each checked to exist, with its licence and cached docs. It was built before any target was looked at.
- **Capabilities:** **551**, with **663 of 663 quotes verified** verbatim against the cache.
- **Fits:** **3 repositories** fitted with no repository-specific code: click, zod, and a **blind** C# repository chosen by seed.
- **Gaps:** **13 varied click gaps**; **0 mapped** onto the IR catalogue, so **0 new tasks**. The catalogue, not the source of ideas, is the bottleneck.
- **Realism back-test:** recall of click's 27 real 8.x features is **2/27 at 30**, against **1/27** for a seeded random order and 0 for the enumerator. After the leakage filter it is **0**, because peers' docs are undated.
- **Replay:** the whole engine rebuilt byte-identically (36 of 36 files) with no model and no network on its branch.
  - On the merged tree, the zod and blind-repository gap stages and click's inventory and fit replay byte for byte.
  - Click's gap stage no longer does, because the release changed click's contracts, which its ranking reads (`docs/release/evidence/final/05-world-replay.txt`).
- **Cost:** 536 local model calls (206 `gemma4:26b`, 330 `gemma4:31b`).
- **Evidence:** `docs/research/world/WORLD_RESULTS.md`, ADR-R9.

### Tier promotion (merged after v1.0)
- **Group:** a deterministic demand score over 15 items chose **2 Harbor-accepted model-led tasks** for one behaviour (wrapped, bulleted lists).
- **Operation:** `wrap_bulleted_list`, built as an extension package with laws, a deriver and mutants.
  - **Lean:** its **6 laws are proved ∀** with standard axioms.
  - **Cross-check:** **0 disagreements on 2,016 inputs** between Lean and Python.
- **Gate A:**
  - calibration **10/10** (4/10 before one fix);
  - frozen, the held-out task reproduced **5/6**;
  - **FAIL**, so nothing was promoted.
- **Re-run on the merged tree:** `repoforge promote calibrate --group g:text-layout:call` reproduces the FAIL verdict, with exit code 1 (`docs/release/evidence/final/04-promote-calibrate.txt`).
- **Cost:** 4 local model calls (`gemma4:31b`).
- **Evidence:** `docs/research/promote/PROMOTION_RESULTS.md`, ADR-R10.

## Tooling

- **Step debugger and complete capture:** every run is a session that can be re-run step by step. The 11 tasks rebuild byte for byte with capture on (`docs/debugger/DEBUGGER_RESULTS.md`, `docs/debugger/CAPTURE_RESULTS.md`).
- **UI:** Code Factory and Research pages computed from committed evidence, with a static export (`docs/ui/UI_REVAMP_RESULTS.md`).
- **Wave 1** (agent runs against the tasks) is not merged: its results file was not committed (`docs/release/MERGE_NOTES.md`).

## The release: the submission set re-validated

- **Set:** `tasks/SUBMISSION_SET.md`
- **Validation:** `evidence/VALIDATION_SUMMARY.md`
- **Contract drift fixed:** `docs/release/DRIFT.md`
- **Report:** `docs/release/RELEASE_REPORT.md`

- **23 of 23 shipped packages ACCEPTED** by Harbor on this branch: oracle 1, nop 0, every wrong patch 0, oracle repeat 1. The baseline passed click's own 2,434 tests for every task.
- **23 of 23 built twice identically.** Both builds matched on package files, image file trees and Harbor rewards (`evidence/repeatability.md`).
- **18 counted tasks:**
  - 4 generated by the LLM-first flow;
  - 8 spec-compiled;
  - 3 from Phase 5's advisor;
  - 3 from round 2 of spec generation.
- **5 reference examples** are shipped but not counted.
- **Every counted task is strict-distinct:** each one's nearest task scores at most S_site 0.333, against a gate of 0.5.
- **14 of the 18 counted references contain no model-written code**, and the release itself made 0 model calls.
- **Lean:** 11 of the 14 IR-spec tasks are fully certified and 3 are partial. That covers 808 of 877 cases and 34 of 40 mutants.
- **Drift from rebuilding every task from its source:** recorded in `docs/release/DRIFT.md`. No artefact was edited by hand.

## v1.1: the final merge

- **Merged:** the world engine and tier promotion (`research/promote`), with no change to how any existing flow behaves (`docs/release/MERGE_NOTES.md`).
- **Tiers:** every shipped package now has a tier computed from its provenance. The 18 counted tasks are **8 deterministic, 6 hybrid and 4 model-led**, plus 5 reference examples (`tasks/SUBMISSION_SET.md`).
- **Secret-echo fix:** the Path task no longer echoes a `--token` value. It was regenerated from its decision log after a policy filter removed its template choice, then re-validated (`docs/release/FINAL_REPORT.md`).
- **Report:** `docs/release/FINAL_REPORT.md`.

## v1.5: the variety run (7 bugfix tasks on click, 4 tasks on zod)

Full report: `docs/research/variety/VARIETY_RESULTS.md`. **11 new tasks were ACCEPTED through the full Harbor matrix** (oracle 1 twice, nop 0, every wrong solution 0) with 0 model calls: 7 bugfix tasks on click's existing code and 4 zod tasks, 2 of which share a byte-identical IR spec and an unchanged Lean certificate with a click task. Not achieved: change tasks, new click families, full Lean coverage of the bugfix tasks (0 of 7; 2 partial).

| | before (v1.3) | after (v1.5) |
|---|---|---|
| counted tasks | 18 | **29** (27 distinct specs) |
| repositories | 1 (click) | 2 (click, zod) |
| click feature / change / bugfix | 16 / 2 / 0 | 16 / 2 / **7** |
| zod feature | 0 | **4** |
| behaviour families | 12 | **15** |
| occupied (family, type, repository) cells | 12 | **19** |
| median / minimum IR-structure distance (descriptive) | 0.60 / 0.167 | 0.75 / **0.0** |

Grid of the 29 counted tasks, family by repository and type (`docs/variation/VARIATION_CARDS.md`):

| behaviour family | click bugfix | click change | click feature | zod feature | total |
|---|---|---|---|---|---|
| accumulation | . | . | 1 | . | 1 |
| computed default | . | 1 | . | . | 1 |
| context state | . | 1 | . | . | 1 |
| cross-parameter | . | . | 1 | 1 | 2 |
| declaration check | . | . | 2 | . | 2 |
| diagnostic output | . | . | 1 | . | 1 |
| error reporting | . | . | 1 | . | 1 |
| flag activation | 2 | . | . | . | 2 |
| help | . | . | 2 | . | 2 |
| parsing | . | . | 1 | 1 | 2 |
| prompt | 2 | . | . | . | 2 |
| shared-destination merge | 2 | . | . | . | 2 |
| text layout | . | . | 1 | . | 1 |
| transform | . | . | 1 | . | 1 |
| validation | 1 | . | 5 | 2 | 8 |
| **total** | **7** | **2** | **16** | **4** | **29** |
