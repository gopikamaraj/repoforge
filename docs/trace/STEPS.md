# Step mapping: each flow's own steps onto the canonical 15

The canonical steps (`src/repoforge/trace/steps.py`) are:

`repo, study, plan, idea, spec, oracle, tests, code, mutants, instruction, build, validate, variety, replay, agents`

Every trace event keeps the flow's own name in `substep`. The tables below are read from the code that ran each
flow, not guessed. Line numbers refer to the files at the commit named in each heading.

## Local flow (Steps 3b and 3c)

Source: `src/repoforge/drafting/local_flow/flow.py` on `step3c-localflow-tuning` (bd64bf2), `_attempt` and `_realise`.
The 3b code (`step3b-local-flow`) has the same stages without C3a/C3b/D-body.

| flow step (`res.stage` or drafter role) | what the code does there | canonical | rung |
|---|---|---|---|
| A (`build_pack`, line 192) | context pack: API facts, anchors, style examples, written to `context-pack.md` | study | code |
| brief / `plan.json` | the planner's grid cell for the attempt | plan | code |
| B, role `B-idea` (line 203, `_ideas`) | best-of-N ideas; code filters (tags, anchors, novelty, duplicates) | idea | model (+ code checks) |
| C1, role `C1-api` (line 269) | API signatures, checked by `api_problems` | spec | model |
| C2, role `C2-rules` (line 281) | numbered rules, checked by `rules_problems` | spec | model |
| C3, roles `C3-cases`, `C3-guards` (line 292) | typed cases per rule with literal expectations, checked by `cases_problems` | oracle | model |
| C3 structured (3c), roles `C3a-pattern`, `C3b-values`, `C3b-fill`, `C3b-one` (lines 449–539) | pattern per rule, then values; boundary cases by code; single-case repairs | oracle | model |
| pin check (3c "Stage 2.2", `_pin_check`, line 549) | each case run at the pin; failures sent back to C3b | oracle | code |
| `C3-gap` | gap-fill case after a surviving wrong patch | oracle | model |
| D, roles `D-reference`, `D-body` (line 333, `_first_reference`) | reference drafts and repairs against public cases | code | model |
| D arbitration (`_first_reference`, line 642) | stalled public cases arbitrated once | code | model |
| E (line 346, `_settle`) | render tests, nop/reference runs, regression suite | tests | code |
| E1, role `E1-setup` (line 811) | repair a case's broken setup | tests | model |
| E2 (raised at lines 725–762) | test module does not collect / reference breaks existing tests | tests | code |
| E3, role `E3-arbitrate` (line 825, `_arbitrate`) | majority-of-3 verdict on a disputed case: fix reference, correct or drop the case | tests | model |
| F, role `F1-wrong` (line 353, `_wrong`) + code mutants | one targeted wrong patch per rule; gap fills when one survives | mutants | model / code |
| C4 (line 365, `render_instruction` + `instruction_leaks`) | instruction from final cases; leak check | instruction | code |
| contract (line 360) | `write_contract` + `load_contract` | build | code |
| G-build (line 403) | `build_package` | build | code |
| G-validate (line 415) | `validate_package` (Harbor) | validate | harbor |

Where an idea stopped is `attempt.json` → `tried[].step` with `tried[].reason`; the importer attaches that reason to
the last failing event of that stage, or adds a stop event when no model answer explains it.

## Direct flow (Step 3 runs 1–4)

Source: `src/repoforge/generation/` on `step3-drafting` (c06205d); `attempt.json` `stage` values seen on disk:
`spec, tests, implement, local, adversary, build, validate`.

| flow step | canonical | rung |
|---|---|---|
| role `spec` (writes the spec and instruction) | spec | model |
| role `tests` (writes the whole test module, expectations included) | tests | model |
| role `implement` | code | model |
| stage `local` (nop / reference local runs) | tests | code |
| role `adversary` (wrong patches) | mutants | model |
| `build` | build | code |
| `validate` | validate | harbor |

No separate oracle or instruction artefact exists per attempt in this flow; the importer records those as
`skip / not_recorded`.

## Spec-compiled pipeline (Phases 0–3)

Source: `scripts/research/pipeline.py`, `src/repoforge/synth/{compile,cases,mutants,instruction,replay,llm_patch}.py`
on `research/phase3` (4bfae6c).

| pipeline section | canonical | rung |
|---|---|---|
| spec `*.ir.yaml` (human-authored) | spec | person |
| 1. reference: `compile_feature` ladder binding → search → llm | code | code / search / model (the ladder's rung) |
| `llm_patch.run_rung` rounds (Phase 3) | code (or mutants when compiling a mutant) | model |
| 2. tests: `derive_cases`, `differential_rows` | oracle | code |
| `render_module` + 3. Docker sanity (pin / reference) | tests | code |
| 4. spec mutants (`mutants`, `equivalent`, `compile_feature`, `llm_mutant.mutant_patch`) | mutants (one child unit per mutant) | code / search / model |
| 5. instruction: `render_instruction` + `instruction_leaks` | instruction | code |
| 6. contract (`contract.toml`) and `repoforge task build` | build | code |
| `repoforge task validate` | validate | harbor |
| replay (`synth/replay.py`): faithful (spec tests fail at parent, pass at commit) | replay | code |
| replay: complete (compiled patch passes upstream fail-to-pass, no regressions) | replay | the compile rung |
| D7 / novelty checks | variety | code |

## Other runs

| run | flow step | canonical | rung |
|---|---|---|---|
| Step 1 | hand-made task files (task.toml, solution, tests, wrong patches) | spec, code, tests, mutants, instruction | person |
| Step 1 | Harbor runs (oracle, nop, wrong, tamper) | validate | harbor |
| Step 2 | hand-written contracts → `task build` → `task validate` attempts | spec … mutants (person), build (code), validate (harbor) | |
| Wave 1 | terminus-2 agent run | agents | model |
| Wave 1 | T1 cheats (deterministic and model-written) against each task's tests | mutants | code / model |
