# Trace UI results: every step of every run

Branch `tools/trace-ui` (worktree `../repoforge-trace`, from `research/phase3` 4bfae6c). The tool is a local,
read-only web app over a trace of all past runs (imported from disk) and of future runs (live tracing, off by default).
Every number below was produced by `repoforge trace findings` over the index built by `repoforge trace import --all`;
the full output, including one row per run, is in [FINDINGS.md](FINDINGS.md). UI routes are given as `#/...`
(open `http://127.0.0.1:8765/` first).

## What exists now

| | |
|---|---|
| runs in the index | **88**: Step 1 (1), Step 2 (1), Step 3 direct flow (18, incl. dev and aborted starts), local flow 3b (14), local flow 3c (5), Phase 0 (2), Phase 1 (7), Phase 2 (20), Phase 3 (19), Wave 1 (1, in progress when imported) |
| units / step events | 1,442 / 4,633 |
| model calls | 3,500; 2,992 with full prompt and response. The rest are 487 Wave 1 agent turns (prompts live inside trajectories) and 21 other calls with metadata only |
| artefacts (content-addressed) | 5,053 |
| failures | 777 step failures, **0 unclassified** (the rule table reached 0 after five rounds; the first pass was 6.4%) |
| redactions | 29 secret-like values replaced by `[redacted]` (Step 3 run 1: 9, run 3: 11, others 1–2) |

## 1. What each run could be reconstructed to

Completeness = the share of expected step records that exist, times a cap for what the flow never saved
(INVENTORY.md). Per-run values and the named gaps are in FINDINGS.md → "Reconstruction per run".

| flow | runs | completeness | units | model calls | what is missing |
|---|---|---|---|---|---|
| step1 | 1 | 0.38 | 1 task, 16 Harbor runs | 0 | authoring history of the hand-made task; the v2 driver log has no reward |
| step2 | 1 | 0.55 | 5 tasks, every validation attempt | 0 | contract authoring (person); only final files |
| step3 (direct) | 18 | 0.53–0.67 | 63 attempts | 320 | oracle (expectations live inside the model-written test module); instruction text per attempt |
| localflow (3b) | 14 | 0.68–0.90 | 114 attempts + ideas | 1,139 | rendered tests and reference of ideas that stopped before the contract |
| localflow-tuned (3c) | 5 | 0.90 | 66 | 933 | same |
| phase0–2 | 29 | 0.75 | 662 specs, commits, mutants | 0 | individual search tries; per-step timings |
| phase3 | 19 | 0.50–0.85 | 462 | 568 | same, plus step context for 79 calls not linkable to a unit (model checks, reproducibility re-runs) |
| wave1 | 1 | 0.60 | 69 | 540 | agent prompts/responses per turn (inside `trajectory.json.gz`) |

Phase 3 model calls were linked to their unit by prompt SHA-256: 489 of 568 calls attach to the exact replay,
pipeline or mutant whose `llm.prompt_sha256` list names them, with that round's verdict (accepted, tests failed,
malformed, did not apply).

## 2. First findings

### Top three failure reasons per step (`#/breaks`)

A cell (unit × step) counts once, under its first failing event. Re-runs of the same commit in different evidence
folders count again here; the unlock list below de-duplicates by commit.

| step | entered | passed | failed | top reasons |
|---|---|---|---|---|
| spec | 682 | 574 | 89 | `ir_gap` 63, `signature_invalid` 8, `binding_missing` 6 |
| oracle | 172 | 118 | 54 | `non_literal_expectation` 11, `missing_kind` 10, `schema_invalid` 7 |
| tests | 190 | 132 | 57 | `pin_passes` 21, `public_case_fail` 12, `arbitration_limit` 9 |
| code | 513 | 353 | 160 | `binding_missing` 52, `public_case_fail` 39, `rounds_exhausted` 31 |
| mutants | 615 | 404 | 166 | `mutant_no_binding` 88, `rounds_exhausted` 28, `mutant_survived` 27 |
| build | 32 | 25 | 7 | `mutant_survived` 6, `public_case_fail` 1 |
| validate | 25 | 23 | 2 | `wrong_patch_pass` 1 (a Step 1 v1 tamper run: KL-1), `not_attempted` 1 |
| replay | 327 | 201 | 126 | `binding_missing` 80, `spec_unfaithful` 30, `spec_incomplete` 12 |
| agents | 11 | 1 | 10 | `agent_fail` 5, `timeout` 5 |

Repo, study, plan, idea and instruction never failed a unit.

**Reading.** The deterministic layer breaks at the **binding** (code 52, mutants 88, replay 80); the model layer
breaks at **writing code that passes the oracle** (`public_case_fail`, `rounds_exhausted`) and, in the local
flow, at **writing literal, well-formed cases** (oracle step).

### Code vs model per step (`#/breaks`, lower table)

Passed / produced step events, by rung.

| step | code | search | model | person |
|---|---|---|---|---|
| spec | – | – | 278/292 (95%) | 407/501 (81%) |
| oracle | 66/74 (89%) | – | 252/300 (84%) | – |
| tests | 112/194 (58%) | – | 147/173 (85%) | 6/6 |
| code | 167/227 (74%) | **95/95 (100%)** | **92/201 (46%)** | 6/6 |
| mutants | 309/432 (72%) | 104/115 (90%) | **56/165 (34%)** | 6/6 |
| replay | 437/589 (74%) | 37/37 (100%) | 24/28 (86%) | – |

When a binding exists, search never failed to fill its holes (95/95). The model rung lands about half of
reference patches and a third of wrong patches.

### Model calls: output-cap hits and acceptance per step (`#/calls?cap=1`)

| step | calls | cap-hit rate | acceptance (code accepted the answer) |
|---|---|---|---|
| idea | 432 | 4% | 77% |
| spec | 340 | 6% | 83% |
| oracle | 478 | 0% | 58% |
| tests | 353 | 1% | 92% |
| code | 992 | 5% | **19%** |
| mutants | 338 | **22%** | **17%** |

The cap problem Phase 3 reported is concentrated in the **mutant prompts** (22% of calls), not reference patches (5%).

### Acceptance per prompt template (`#/templates`)

Template = role + system prompt + field tags + answer-format text. A selection (full table in FINDINGS.md):

| role (step) | template | calls | acceptance | cap-hit |
|---|---|---|---|---|
| B-idea (idea), main version | `04362675c4` | 421 | 77% | 4% |
| C1-api (spec) | `6992373134` | 135 | 82% | 0% |
| C2-rules (spec) | `e23f39690d` | 139 | 78% | **14%** |
| C3-cases (oracle), 3b | `cee5c24561` | 161 | 48% | 0% |
| C3a-pattern (oracle), 3c | `174562beb3` | 82 | 83% | 0% |
| C3b-values (oracle), 3c | `44c67f7d3a` | 100 | 52% | 0% |
| D-reference (code), 3b | `16094f1f00` | 440 | **12%** | 0% |
| D-body (code), 3c | `23f97721b2` | 211 | 19% | 1% |
| E3-arbitrate (tests) | `2ba98c28ac` | 227 | 93% | 0% |
| patch (code), Phase 3 edit format 1 | `9a1a6a376a` | 67 | 21% | 9% |
| patch (code), Phase 3 edit format 2 | `f48e646d77` | 164 | 19% | 19% |
| patch (mutants), format 2 | `f48e646d77` | 310 | 15% | **24%** |
| implement (code), Step 3 main | `eb5a636fb3` | 100 | 56% | 3% |

Splitting C3 into pattern + values (3c) raised the first half from 48% to 83% per call, but values sit at 52%.
D-body (3c) is better than D-reference (3b) per call (19% vs 12%) but still the lowest-acceptance model step. Edit
format 2 did not raise per-call acceptance over format 1 and raised cap hits (9% → 19%).

### Model-call rejection reasons (from `#/calls`)

- local flow: `public_case_fail` 436, `schema_invalid` 131, `import_error` 67, `patch_not_applied` 66,
  `non_literal_expectation` 34.
- Phase 3: `public_case_fail` 155, `parse_error` 119, `patch_not_applied` 97, `output_cap` 30.

In Phase 3, format problems (parse + did not apply + cap: 246) outnumber wrong code (155).

### What would unlock most: top ten (`#/coverage`)

Distinct non-encodable commits naming each missing op or binding (latest record per commit across all research
runs; 123 commits replayed or classified).

| # | kind | item | commits blocked |
|---|---|---|---|
| 1 | missing op | `help-render` (help output / formatting) | 19 |
| 2 | missing binding | no binding, and the model rung also failed | 6 |
| 3 | missing op | `nargs` / variadic | 5 |
| 4 | missing op | `callback` | 3 |
| 5 | missing op | `flag-activation` | 3 |
| 6 | missing op | `path-type` | 3 |
| 7 | missing op | `prompt` | 3 |
| 8 | missing binding | `help-render` (help moved to `Parameter`) | 2 |
| 9 | missing op | `declaration-check` | 2 |
| 10 | missing op | `float-range` | 2 |

`help-render` alone blocks as many commits as items 2–7 together. Item 2 (3d3ea9c6, 83af9bb5, 94cc293e, 9caedb92,
d314f45b, 81930b58) is the set where neither a binding nor the model closed the gap: multi-site and parser-level
changes. Caveat: missing-op names come from the RQ1 `missing` labels and from normalising free-text notes
(`GAP_KEYS` in `importers/research.py`), so items 3–10 are approximate groupings.

## 3. Step mapping and reason vocabulary

- **Steps:** `repo, study, plan, idea, spec, oracle, tests, code, mutants, instruction, build, validate, variety,
  replay, agents`. Each flow's own names are kept in `substep`. The mapping, with code references, is in
  [STEPS.md](STEPS.md). In short: local flow A→study, B→idea, C1/C2→spec, C3*/C3a/C3b→oracle, D*→code,
  E1/E2/E3/E4→tests, F→mutants, C4→instruction, contract/G-build→build, G-validate→validate.
- **Reason codes** (`src/repoforge/trace/reasons.py`): the 30 starting codes plus 26 added because the evidence
  needed them: `not_recorded, expr_invalid, missing_cli, pin_passes, mocks_target, missing_kind, extra_slot,
  signature_invalid, rules_invalid, patch_not_applied, import_error, collection_error, regression, ir_gap,
  repeated_prompt, budget_refused, context_overflow, unsupported_cell, no_idea, contract_error, stopped,
  behaviour_preserving, not_attempted, agent_fail, rounds_exhausted, nop_wrong_failure`. The rule table maps free
  text to codes; unmatched text becomes `unclassified` and keeps its text (now 0 of 777 step failures, and 11 of 1,389
  rejected model calls).

## 4. Live tracing (Stage 5)

- **One wrapper for every model call:** `Drafter._write` (`drafting/chain.py`) calls `trace.live.drafter_record`
  right after writing each call record. That emits a `model_call` with system prompt, user prompt and response
  (redacted), parameters, tokens, cap hit, and the record file linked by hash. Phase 3's `llm_patch.py` and the
  local flow both use this drafter.
- **Round verdicts:** `llm_patch.run_rung` now wraps `_run_rung` and, when tracing, attaches each sent round's
  outcome to its call by prompt hash (plus one `code`/`mutants` step event per round).
- **Step boundaries:** `scripts/research/pipeline.py` and `scripts/research/replay.py` open a trace run and unit.
  Right after they write `pipeline.json` / `<sha>.json` (and the compiled patch), they convert that record with the
  same code the backfill uses, so live and backfilled runs look identical and artefacts are linked, not re-derived.
- **Not instrumented:** the local flow's step boundaries. `local_flow` is not on this base (it lives on
  `step3c-localflow-tuning`, which forked before Phase 0), and I did not merge branches. Its model calls are traced
  through the drafter as soon as the branches meet.
- **Tracing does not change outputs:** `max-uses` was built four times (pipeline + `task build`), tracing off, off,
  on, on. All 9 contract files and 14 of 15 package files are byte-identical across the four builds. The 15th,
  `repoforge-build.json`, is the build record (build id, timestamps, Docker image ids, durations, paths) and differs
  between the two untraced builds in the same way. Each traced build wrote 42 trace events; the untraced builds wrote
  none. Hashes: [evidence/byte-identity.md](evidence/byte-identity.md). The rebuilt contract differs from the one
  committed in Phase 0 in all four builds alike: that's earlier generator drift, not tracing. The committed files
  were restored.
- **Traced localflow attempt (5.4): skipped.** No Ollama answers on `127.0.0.1:11434`, and the local flow is not on
  this base.

## 5. Verification

- Unit tests: `tests/unit/test_trace.py` (JSONL round-trip, redaction, dedupe, no-op default, identical rebuild),
  `test_trace_import_ui.py` (importers on trimmed fixtures of real artefacts; every API endpoint; GET-only; path
  safety; no `innerHTML`), `test_trace_live.py` (drafter hook, round verdicts, byte-identical drafter output, no-op
  when off).
- Suite without Docker/network-marked tests: **602 passed, 1 skipped, 27 deselected**. That run was before the last
  importer and template changes. Afterwards the 88 trace, drafter and code-rung tests were run five times: one run
  (just before the second commit) reported 1 failed / 87 passed, and the failing test's name was not captured. The
  next four runs passed 88/88, so one of these tests is intermittent and not yet identified. The Docker-marked
  tests were not run, to avoid loading Docker while Wave 1's agent runs were in progress.
- UI on the real index: every view's endpoint returned data for `localflow-20261125T153113Z-generate-0bb11d`,
  `phase2-05-replay-all` and `phase3-02-replay`, with no errors. Screenshots at 1280 px (all views), plus trace and
  breaks at 800 px and in dark mode, are in [screens/](screens/). No browser console errors.
- Docker note: the four builds ran while Wave 1's agent block was running. Wave 1's runner treats `research-*`
  containers as foreign and waits for them, so it may have logged short waits in `docker-waits.log` during roughly
  07:35–08:05 UTC on 2026-11-27.

## 6. Known gaps, and what future runs will record

- Past local-flow ideas that stopped before the contract have no rendered test module or reference patch. Live runs
  would keep each step's outputs, but only once the local flow carries step hooks (it is not on this base).
- Step timings inside research pipelines and replays were never recorded. Live runs record `t_start` and
  `duration_ms` per round step and per model call.
- Search tries are summarised in the past (count + chosen filling). Live tracing does not add per-try events yet.
  That would be the next hook (in `compile_feature`).
- Wave 1 agent turns: metadata only. Prompts are in each run's `trajectory.json.gz`. An importer for trajectories
  would add them.
- The op × repository matrix credits every op of a spec with the rung that compiled the spec, because bindings
  record units, not ops. Two rows show repository `?` (specs without an `adapter` line).
- Template identity is a heuristic (system prompt + field tags + answer-format text). Optional sections that are not
  named error/previous/result would split a template.

## How to use it

```
# from the repoforge-trace worktree
repoforge trace import --all          # backfill every flow from the worktrees named in docs/trace/INVENTORY.md
repoforge trace import --flow phase3 --root ../repoforge-research-p2   # one flow
repoforge trace findings --out docs/trace/FINDINGS.md                 # the numbers in this report
repoforge ui --port 8765              # http://127.0.0.1:8765/  (read-only, 127.0.0.1 only)

REPOFORGE_TRACE=1 python scripts/research/pipeline.py specs/click/new/max-uses.ir.yaml   # a live, traced run
REPOFORGE_TRACE=1 python scripts/research/replay.py <spec.ir.yaml> --model               # traced replay
```

Traces live in `.repoforge/traces/` (gitignored): `<run>/events.jsonl`, `_artifacts/<sha256>`, `index.sqlite`.
`REPOFORGE_TRACE_DIR` moves them, `REPOFORGE_TRACE_FLOW` names the flow of a live run, and `repoforge trace index`
rebuilds the index from the JSONL.
