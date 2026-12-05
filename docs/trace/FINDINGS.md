```
{
 "runs": 88,
 "units": 1442,
 "steps": 4633,
 "model_calls": 3500,
 "artifacts": 5053,
 "facts": 2219,
 "failures": 777,
 "unclassified": 0,
 "redactions": 29,
 "runs_by_flow": {
  "localflow": 14,
  "localflow-tuned": 5,
  "phase0": 2,
  "phase1": 7,
  "phase2": 20,
  "phase3": 19,
  "step1": 1,
  "step2": 1,
  "step3": 18,
  "wave1": 1
 }
}
```

## Reconstruction per run

| run | flow | units | model calls | accepted | completeness | what is missing |
|---|---|---|---|---|---|---|
| `localflow-20261125T055603Z-generate-624c45-stopped-dev1` | localflow | 5 | 27 | 0 | 0.90 | - |
| `localflow-20261125T060530Z-generate-ce9c6c-stopped-dev2` | localflow | 5 | 28 | 0 | 0.90 | - |
| `localflow-20261125T062621Z-generate-8e4b14-stopped-dev3` | localflow | 3 | 27 | 0 | 0.90 | - |
| `localflow-20261125T065651Z-generate-fe13b0` | localflow | 8 | 121 | 0 | 0.90 | rendered tests and reference of ideas that stopped before the contract |
| `localflow-20261125T134016Z-generate-f57f6f-superseded-novelty` | localflow | 1 | 4 | 0 | 0.90 | - |
| `localflow-20261125T134653Z-generate-846628-superseded-arbitration` | localflow | 6 | 36 | 0 | 0.90 | rendered tests and reference of ideas that stopped before the contract |
| `localflow-20261125T140625Z-generate-267c97-superseded-imports` | localflow | 4 | 23 | 0 | 0.90 | - |
| `localflow-20261125T142235Z-generate-d52c2b-superseded-streams` | localflow | 5 | 54 | 0 | 0.90 | - |
| `localflow-20261125T145120Z-generate-ef464d-superseded-imports-submodule` | localflow | 9 | 86 | 0 | 0.90 | rendered tests and reference of ideas that stopped before the contract |
| `localflow-20261125T153113Z-generate-0bb11d` | localflow | 60 | 709 | 1 | 0.90 | rendered tests and reference of ideas that stopped before the contract |
| `localflow-20261126T025221Z-d-side-test-gemma4_26b-a04` | localflow | 2 | 4 | 0 | 0.68 | - |
| `localflow-20261126T025221Z-d-side-test-gemma4_26b-a13` | localflow | 2 | 6 | 0 | 0.68 | - |
| `localflow-20261126T025221Z-d-side-test-qwen2.5-coder_32b-a04` | localflow | 2 | 8 | 0 | 0.68 | - |
| `localflow-20261126T025221Z-d-side-test-qwen2.5-coder_32b-a13` | localflow | 2 | 6 | 0 | 0.68 | - |
| `localflow-tuned-20261126T031633Z-generate-720d9d-stopped-thinkcap` | localflow-tuned | 1 | 7 | 0 | 0.90 | - |
| `localflow-tuned-20261126T031910Z-generate-9688ad-stopped-bodyindent` | localflow-tuned | 4 | 33 | 0 | 0.90 | - |
| `localflow-tuned-20261126T032520Z-generate-1fed44` | localflow-tuned | 8 | 168 | 0 | 0.90 | rendered tests and reference of ideas that stopped before the contract |
| `localflow-tuned-20261126T124106Z-generate-92c8bf-superseded-tuples` | localflow-tuned | 9 | 193 | 0 | 0.90 | rendered tests and reference of ideas that stopped before the contract |
| `localflow-tuned-20261126T132954Z-generate-079ead` | localflow-tuned | 44 | 532 | 1 | 0.90 | rendered tests and reference of ideas that stopped before the contract |
| `phase0-06` | phase0 | 54 | 0 | 4 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase0-07` | phase0 | 50 | 0 | 0 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase1-02-regression-06` | phase1 | 54 | 0 | 0 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase1-04-retrofit-06` | phase1 | 10 | 0 | 0 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase1-07` | phase1 | 34 | 0 | 4 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase1-07-attempt1` | phase1 | 18 | 0 | 0 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase1-07-attempt2` | phase1 | 9 | 0 | 0 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase1-10-regression-06` | phase1 | 54 | 0 | 0 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase1-replay` | phase1 | 26 | 0 | 15 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase2-00-baseline-replay` | phase2 | 17 | 0 | 14 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase2-02-regression-06` | phase2 | 54 | 0 | 0 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase2-02-replay-dev-migrated` | phase2 | 17 | 0 | 13 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase2-02-replay-dev-r2` | phase2 | 17 | 0 | 15 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase2-02-replay-p2dev-r1` | phase2 | 9 | 0 | 1 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase2-02-replay-p2dev-r2` | phase2 | 9 | 0 | 4 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase2-03-b1` | phase2 | 6 | 0 | 0 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase2-03-era` | phase2 | 8 | 0 | 0 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase2-04-replay` | phase2 | 3 | 0 | 3 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase2-05-replay` | phase2 | 4 | 0 | 3 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase2-05-replay-all` | phase2 | 34 | 0 | 25 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase2-06-b2` | phase2 | 6 | 0 | 0 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase2-06-p2-d12` | phase2 | 2 | 0 | 0 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase2-07-replay` | phase2 | 2 | 0 | 2 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase2-07-tasks` | phase2 | 11 | 0 | 2 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase2-08-b3` | phase2 | 6 | 0 | 0 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase2-10-regression-phase0-06` | phase2 | 54 | 0 | 0 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase2-10-regression-phase1` | phase2 | 34 | 0 | 0 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase2-10-regression-replay-all` | phase2 | 35 | 0 | 27 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase2-dev-set` | phase2 | 25 | 0 | 0 | 0.75 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase3-00-baseline-replay` | phase3 | 35 | 0 | 27 | 0.85 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase3-01-trial` | phase3 | 1 | 1 | 1 | 0.85 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase3-02-format1-replay` | phase3 | 27 | 65 | 9 | 0.85 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase3-02-format1-replay-attempt1` | phase3 | 1 | 1 | 1 | 0.85 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase3-02-replay` | phase3 | 27 | 76 | 10 | 0.85 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase3-02-replay-271effb3-rerun` | phase3 | 1 | 4 | 0 | 0.85 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase3-03-dev` | phase3 | 20 | 27 | 0 | 0.85 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase3-03-tasks` | phase3 | 95 | 195 | 0 | 0.85 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase3-04-replay` | phase3 | 7 | 17 | 3 | 0.85 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase3-04-replay-p3d17` | phase3 | 1 | 4 | 0 | 0.85 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase3-06-replay` | phase3 | 5 | 12 | 1 | 0.85 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase3-06-replay-first` | phase3 | 2 | 8 | 0 | 0.85 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase3-07` | phase3 | 12 | 22 | 1 | 0.77 | derived cases not recorded (pipeline stopped before tests); individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase3-07-retry1` | phase3 | 9 | 27 | 0 | 0.75 | derived cases not recorded (pipeline stopped before tests); individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase3-07-retry2` | phase3 | 14 | 30 | 2 | 0.80 | derived cases not recorded (pipeline stopped before tests); individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase3-09-regression-phase0-06` | phase3 | 54 | 0 | 0 | 0.85 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase3-09-regression-phase12` | phase3 | 45 | 0 | 0 | 0.85 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase3-09-regression-replay-all` | phase3 | 40 | 0 | 27 | 0.85 | individual search tries (only counts and the chosen fillings); per-step timings inside a pipeline or replay |
| `phase3-model-calls` | phase3 | 66 | 79 | 0 | 0.50 | step context of these calls |
| `step1` | step1 | 1 | 0 | 0 | 0.38 | authoring history of the hand-made task (only the final files exist); step1v2-driver.log: no result.json reward |
| `step2-factory` | step2 | 5 | 0 | 5 | 0.55 | contract authoring (written by a person, only final files) |
| `step3-20261125T011513Z-generate-fd5d62` | step3 | 1 | 4 | 0 | 0.64 | direct flow: expectations live inside the model-written test module |
| `step3-20261125T011653Z-generate-038b0c` | step3 | 1 | 5 | 0 | 0.64 | direct flow: expectations live inside the model-written test module |
| `step3-20261125T011755Z-generate-c60817` | step3 | 1 | 5 | 0 | 0.67 | direct flow: expectations live inside the model-written test module |
| `step3-20261125T011903Z-generate-c862cb` | step3 | 1 | 5 | 0 | 0.67 | direct flow: expectations live inside the model-written test module |
| `step3-20261125T012021Z-generate-f1d39c` | step3 | 1 | 5 | 0 | 0.67 | direct flow: expectations live inside the model-written test module |
| `step3-20261125T012143Z-generate-fde733` | step3 | 1 | 5 | 0 | 0.67 | direct flow: expectations live inside the model-written test module |
| `step3-20261125T012222Z-generate-989181` | step3 | 4 | 16 | 0 | 0.63 | direct flow: expectations live inside the model-written test module |
| `step3-20261125T012551Z-generate-accd55` | step3 | 4 | 22 | 0 | 0.67 | direct flow: expectations live inside the model-written test module |
| `step3-20261125T012955Z-generate-236668` | step3 | 4 | 18 | 0 | 0.65 | direct flow: expectations live inside the model-written test module |
| `step3-20261125T013344Z-generate-dc4962` | step3 | 4 | 15 | 0 | 0.66 | direct flow: expectations live inside the model-written test module |
| `step3-20261125T013840Z-generate-8ec925` | step3 | 4 | 22 | 0 | 0.66 | direct flow: expectations live inside the model-written test module; direct flow: instruction text not saved per attempt |
| `step3-20261125T014250Z-generate-0d5916` | step3 | 10 | 51 | 0 | 0.66 | direct flow: expectations live inside the model-written test module |
| `step3-20261125T020056Z-generate-a43f24` | step3 | 10 | 47 | 0 | 0.66 | direct flow: expectations live inside the model-written test module |
| `step3-20261125T020716Z-generate-3d589b-aborted-max-tokens` | step3 | 1 | 1 | 0 | 0.53 | direct flow: expectations live inside the model-written test module |
| `step3-20261125T021008Z-generate-f81179` | step3 | 10 | 63 | 2 | 0.66 | direct flow: expectations live inside the model-written test module; direct flow: instruction text not saved per attempt |
| `step3-20261125T044632Z-generate-8a6eef` | step3 | 1 | 9 | 0 | 0.67 | direct flow: expectations live inside the model-written test module |
| `step3-20261125T051754Z-generate-caf886-superseded-parse-fallback` | step3 | 2 | 10 | 0 | 0.62 | direct flow: expectations live inside the model-written test module |
| `step3-20261125T052259Z-generate-2ab076` | step3 | 3 | 17 | 1 | 0.63 | direct flow: expectations live inside the model-written test module; direct flow: instruction text not saved per attempt |
| `wave1` | wave1 | 69 | 540 | 1 | 0.60 | agent prompts/responses (inside trajectory.json.gz, not split per call) |

## Top three failure reasons per step

A cell (unit x step) counts once, under the reason of its first failing event. UI: `#/breaks`.

| step | units entered | passed | failed | top reasons (units) |
|---|---|---|---|---|
| repo | 116 | 116 | 0 | - |
| study | 49 | 49 | 0 | - |
| plan | 116 | 116 | 0 | - |
| idea | 175 | 174 | 0 | - |
| spec | 682 | 574 | 89 | `ir_gap` 63, `signature_invalid` 8, `binding_missing` 6 |
| oracle | 172 | 118 | 54 | `non_literal_expectation` 11, `missing_kind` 10, `schema_invalid` 7 |
| tests | 190 | 132 | 57 | `pin_passes` 21, `public_case_fail` 12, `arbitration_limit` 9 |
| code | 513 | 353 | 160 | `binding_missing` 52, `public_case_fail` 39, `rounds_exhausted` 31 |
| mutants | 615 | 404 | 166 | `mutant_no_binding` 88, `rounds_exhausted` 28, `mutant_survived` 27 |
| instruction | 72 | 72 | 0 | - |
| build | 32 | 25 | 7 | `mutant_survived` 6, `public_case_fail` 1 |
| validate | 25 | 23 | 2 | `wrong_patch_pass` 1, `not_attempted` 1 |
| replay | 327 | 201 | 126 | `binding_missing` 80, `spec_unfaithful` 30, `spec_incomplete` 12 |
| agents | 11 | 1 | 10 | `agent_fail` 5, `timeout` 5 |

## Code vs model per step

Step events by rung: passed / produced. UI: `#/breaks` (lower table).

| step | code | search | model | person | harbor | model share of events |
|---|---|---|---|---|---|---|
| repo | 116/116 (100%) | - | - | - | - | 0% |
| study | 49/49 (100%) | - | - | - | - | 0% |
| plan | 116/116 (100%) | - | - | - | - | 0% |
| idea | - | - | 460/472 (97%) | - | - | 100% |
| spec | - | - | 278/292 (95%) | 407/501 (81%) | - | 37% |
| oracle | 66/74 (89%) | - | 252/300 (84%) | - | - | 80% |
| tests | 112/194 (58%) | - | 147/173 (85%) | 6/6 (100%) | - | 46% |
| code | 167/227 (74%) | 95/95 (100%) | 92/201 (46%) | 6/6 (100%) | - | 38% |
| mutants | 309/432 (72%) | 104/115 (90%) | 56/165 (34%) | 6/6 (100%) | - | 23% |
| instruction | 66/66 (100%) | - | - | 6/6 (100%) | - | 0% |
| build | 42/49 (86%) | - | - | - | - | 0% |
| validate | - | - | - | - | 180/184 (98%) | 0% |
| replay | 437/589 (74%) | 37/37 (100%) | 24/28 (86%) | - | - | 4% |
| agents | - | - | 1/11 (9%) | - | - | 100% |

## Model calls per step: output-cap hits and acceptance

Cap = the answer ran into `num_predict` (done_reason `length` or tokens_out >= the cap). Accepted = code accepted the answer. UI: `#/calls?step=...&cap=1`.

| step | calls | cap known | cap hits | cap-hit rate | verdict known | accepted | acceptance |
|---|---|---|---|---|---|---|---|
| idea | 432 | 416 | 15 | 4% | 432 | 333 | 77% |
| spec | 340 | 336 | 20 | 6% | 336 | 278 | 83% |
| oracle | 478 | 478 | 0 | 0% | 478 | 278 | 58% |
| tests | 353 | 352 | 2 | 1% | 288 | 264 | 92% |
| code | 992 | 974 | 45 | 5% | 954 | 179 | 19% |
| mutants | 338 | 338 | 73 | 22% | 281 | 49 | 17% |
| agents | 487 | 487 | 2 | 0% | 0 | None | - |
| ? | 80 | 79 | 18 | 23% | 1 | 0 | 0% |

## Acceptance per prompt template

Template = role + system prompt + the user prompt's field tags + its answer-format text, so a template edit starts a new row. Only templates with at least one judged call. UI: `#/templates`.

| role | step | template | flows | calls | acceptance | cap-hit | mean tokens in / out | first seen |
|---|---|---|---|---|---|---|---|---|
| B-idea | idea | `e86cdbce67` | localflow | 9 | 89% (8/9) | 0% | 3750 / 7976 | 2026-11-25T05:56 |
| B-idea | idea | `3e8f94c2d4` | localflow | 2 | 0% (0/2) | 0% | 3490 / 7359 | 2026-11-25T06:03 |
| B-idea | idea | `04362675c4` | localflow,localflow-tuned | 421 | 77% (325/421) | 4% | 4837 / 5027 | 2026-11-25T06:05 |
| C1-api | spec | `6992373134` | localflow,localflow-tuned | 135 | 82% (111/135) | 0% | 1672 / 126 | 2026-11-25T06:00 |
| C2-rules | spec | `e23f39690d` | localflow,localflow-tuned | 139 | 78% (108/139) | 14% | 1093 / 4138 | 2026-11-25T06:00 |
| C3-cases | oracle | `747696c30c` | localflow | 9 | 0% (0/9) | 0% | 2110 / 610 | 2026-11-25T06:01 |
| C3-cases | oracle | `d1d7453ac0` | localflow | 5 | 20% (1/5) | 0% | 2049 / 417 | 2026-11-25T06:19 |
| C3-cases | oracle | `cee5c24561` | localflow | 161 | 48% (78/161) | 0% | 2109 / 470 | 2026-11-25T06:24 |
| C3-cases | oracle | `dedbb0a808` | localflow | 5 | 40% (2/5) | 0% | 1634 / 268 | 2026-11-25T18:30 |
| C3-gap | oracle | `cebdef1e4b` | localflow | 3 | 100% (3/3) | 0% | 1549 / 126 | 2026-11-25T16:45 |
| C3-guards | oracle | `56e43f988a` | localflow | 9 | 33% (3/9) | 0% | 1302 / 237 | 2026-11-25T06:32 |
| C3-guards | oracle | `df0cd394be` | localflow | 32 | 56% (18/32) | 0% | 1391 / 288 | 2026-11-25T13:59 |
| C3-guards | oracle | `f000bab44b` | localflow | 5 | 20% (1/5) | 0% | 988 / 224 | 2026-11-25T18:30 |
| C3a-pattern | oracle | `174562beb3` | localflow-tuned | 82 | 83% (68/82) | 0% | 1755 / 151 | 2026-11-26T03:23 |
| C3b-fill | oracle | `540c27d555` | localflow-tuned | 5 | 100% (5/5) | 0% | 528 / 84 | 2026-11-26T03:35 |
| C3b-one | oracle | `71498d2b3e` | localflow-tuned | 62 | 76% (47/62) | 0% | 1884 / 132 | 2026-11-26T03:33 |
| C3b-values | oracle | `44c67f7d3a` | localflow-tuned | 100 | 52% (52/100) | 0% | 1832 / 317 | 2026-11-26T03:23 |
| D-body | code | `23f97721b2` | localflow,localflow-tuned | 211 | 19% (41/211) | 1% | 3301 / 467 | 2026-11-26T02:52 |
| D-reference | code | `16094f1f00` | localflow,localflow-tuned | 440 | 12% (53/440) | 0% | 3140 / 837 | 2026-11-25T06:32 |
| E3-arbitrate | tests | `2ba98c28ac` | localflow,localflow-tuned | 227 | 93% (211/227) | 0% | 386 / 68 | 2026-11-25T07:03 |
| F1-wrong | mutants | `822410363e` | localflow,localflow-tuned | 4 | 100% (4/4) | 0% | 602 / 489 | 2026-11-25T16:28 |
| F1-wrong | mutants | `14eb663fc0` | localflow | 6 | 17% (1/6) | 0% | 564 / 317 | 2026-11-25T16:45 |
| adversary | mutants | `4e3f533b76` | step3 | 17 | 33% (4/12) | 0% | 1552 / 1989 | 2026-11-25T01:22 |
| adversary | mutants | `bc17409674` | step3 | 1 | 100% (1/1) | 0% | 2618 / 2009 | 2026-11-25T05:28 |
| implement | code | `0eb49cd580` | step3 | 2 | 0% (0/1) | 0% | 8056 / 586 | 2026-11-25T01:15 |
| implement | code | `eb5a636fb3` | step3 | 100 | 56% (37/66) | 3% | 5598 / 3206 | 2026-11-25T01:17 |
| implement | code | `c18298f817` | step3 | 8 | 60% (3/5) | 12% | 8637 / 3142 | 2026-11-25T04:47 |
| patch | code | `9a1a6a376a` | phase3 | 67 | 21% (14/67) | 9% | 17370 / 1316 | 2026-11-26T13:21 |
| patch | mutants | `f48e646d77` | phase3,wave1 | 310 | 15% (39/258) | 24% | 19080 / 2072 | 2026-11-26T14:07 |
| patch | code | `f48e646d77` | phase3 | 164 | 19% (31/164) | 19% | 17149 / 1667 | 2026-11-26T14:08 |
| patch | ? | `f48e646d77` | phase3 | 11 | 0% (0/1) | 0% | 18903 / 1903 | 2026-11-26T14:47 |
| spec | spec | `ad685f8688` | step3 | 1 | 100% (1/1) | 0% | 2321 / 483 | 2026-11-25T01:15 |
| spec | spec | `68b7afd9c3` | step3 | 60 | 95% (53/56) | 0% | 2609 / 3631 | 2026-11-25T01:16 |
| spec | spec | `dd52f8bf74` | step3 | 5 | 100% (5/5) | 0% | 7204 / 4669 | 2026-11-25T04:46 |
| tests | tests | `d25d7da527` | step3 | 1 | 100% (1/1) | 0% | 1104 / 1140 | 2026-11-25T01:15 |
| tests | tests | `9678621e7f` | step3 | 15 | 88% (7/8) | 0% | 1326 / 1356 | 2026-11-25T01:16 |
| tests | tests | `88fe86e233` | step3 | 26 | 69% (9/13) | 8% | 1312 / 2193 | 2026-11-25T01:25 |
| tests | tests | `caed81a915` | step3 | 29 | 87% (13/15) | 0% | 1529 / 1422 | 2026-11-25T01:38 |
| tests | tests | `7e0482c115` | step3 | 33 | 100% (19/19) | 0% | 3184 / 4306 | 2026-11-25T02:01 |
| tests | tests | `0fec6b8b94` | step3 | 22 | 80% (4/5) | 0% | 4157 / 2445 | 2026-11-25T04:46 |

## What would unlock most (top ten)

Missing ops and bindings ranked by the distinct non-encodable commits that name them (latest record per commit across all research runs). UI: `#/coverage`.

| # | kind | item | commits blocked | examples |
|---|---|---|---|---|
| 1 | missing op | `help-render` | 19 | 00393594, 047adef2, 0b7a9acc, 144f3701, 1a4d8c1b, 1ac1fb35 |
| 2 | missing binding | `no binding (model rung also failed)` | 6 | 3d3ea9c6, 81930b58, 83af9bb5, 94cc293e, 9caedb92, d314f45b |
| 3 | missing op | `nargs` | 5 | 25a88794, 2e8354a8, 3d3ea9c6, 83af9bb5, f7c124ed |
| 4 | missing op | `callback` | 3 | 05c38db2, 5381d65d, 9f9b149e |
| 5 | missing op | `flag-activation` | 3 | 546f2851, 8f300853, 9caedb92 |
| 6 | missing op | `path-type` | 3 | 06b15883, 662a30e4, 6d64ca5d |
| 7 | missing op | `prompt` | 3 | 02ea9ee7, 607316f9, a6e0d293 |
| 8 | missing binding | `help-render` | 2 | 405a5481, 684b3f5b |
| 9 | missing op | `declaration-check` | 2 | daa2d8e4, ffebd597 |
| 10 | missing op | `float-range` | 2 | 2be59231, 75b708a1 |

Replayed or classified commits (latest record each): 123; verdicts: encodable 29, no spec 29, not encodable 29, partially 15, faithful-only 10, not-yet 5, no behaviour change 4, encodable (hand label) 2.

### Ops x repository

| op | repo | best rung | deterministic | search | model | none | tasks | commits |
|---|---|---|---|---|---|---|---|---|
| declare_check | ? | model | 0 | 0 | 1 | 3 | 0 | 2 |
| parse | ? | search | 0 | 12 | 0 | 0 | 2 | 0 |
| accumulate | click | deterministic | 8 | 8 | 0 | 4 | 0 | 2 |
| activate | click | deterministic | 44 | 17 | 2 | 22 | 2 | 8 |
| declare_check | click | search | 0 | 16 | 3 | 0 | 2 | 1 |
| extension | click | deterministic | 4 | 0 | 3 | 3 | 0 | 1 |
| format_error | click | deterministic | 23 | 3 | 2 | 9 | 1 | 4 |
| help_fragment | click | deterministic | 50 | 29 | 12 | 30 | 2 | 12 |
| merge | click | deterministic | 15 | 0 | 0 | 2 | 0 | 2 |
| read_source | click | deterministic | 125 | 45 | 16 | 64 | 4 | 25 |
| resolve_precedence | click | deterministic | 125 | 45 | 16 | 64 | 4 | 25 |
| validate | click | deterministic | 23 | 3 | 2 | 9 | 1 | 4 |
