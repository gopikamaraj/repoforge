# Agent evaluation, round 2: sealed instances and the full task set (4 Dec 2026)

## Result in short

- All 36 main runs finished (stage 1: 12, stage 2: 24). No infrastructure errors. Stage 3 was skipped on the owner's instruction.
- **Memorisation: no conclusion.** `gemma4:31b` fully solved 3 of 4 instance runs against 2 of 4 parent runs on the same day. `devstral-small-2:24b` solved 0 of 4 instance runs against 4 of 6 parent runs over both rounds. The two models point in opposite directions.
- **Difficulty:** 15 of the 18 counted tasks were fully solved by at least one of the two models. `count-cap`, `env-presence` and `value-pattern` were not, but their results are affected by a slower endpoint (see Limits).

## Setup

As round 1 (`../AGENT_EVAL_RESULTS.md`): mini-swe-agent 2.4.6 under Harbor 0.25.0, `config/mswea-native.yaml` (same SHA-256), temperature 0, seed 20261201, `num_ctx` 32768, 60 steps, 20-minute agent cap, same endpoint host (hash 4b67dd84), same model digests (`evidence/00-setup.txt`, `evidence/00-setup-resume.txt`). `qwen3-coder:30b` was dropped (AG2-D1). One attempt per cell.

The first run was made on 4 Dec at about 02:05 IST; the other 35 between 10:48 and about 17:30 IST the same day (AG2-D8).

**Isolation:** the agent images of `max-uses-i101` and of the parent `max-uses` held no tests, solution files or task keywords, and `/app` was one clean commit (`evidence/01-isolation.txt`). Round 1's pattern search over trajectory commands was not repeated.

## Instances against parents

Reward (feature tests passed / total) and class.

| family | model | parent, round 1 | parent, round 2 | instance i101 | instance i202 |
|---|---|---|---|---|---|
| max-uses | gemma4:31b | 0.00 (0/55) breaks the package (whole regression suite fails) | 0.00 (0/55) breaks the package (whole regression suite fails) | 1.00 (56/56) solved | 0.00 (0/56) breaks the package (whole regression suite fails) |
| max-uses | devstral-small-2:24b | 1.00 (55/55) solved; 1.00 (55/55) solved | 1.00 (55/55) solved | 0.00 (54/56) incomplete feature and breaks existing tests | 0.38 (21/56) incomplete feature |
| envvar-first | gemma4:31b | 1.00 (63/63) solved | 1.00 (63/63) solved | 1.00 (63/63) solved | 1.00 (63/63) solved |
| envvar-first | devstral-small-2:24b | 1.00 (63/63) solved; 0.00 (0/63) breaks the package (whole regression suite fails) | 0.00 (0/63) breaks the package (whole regression suite fails) | 0.00 (0/63) breaks the package (whole regression suite fails) | 0.00 (59/63) incomplete feature and breaks existing tests |

**What it shows**
- A freshly generated instance can be solved: `gemma4` solved both `envvar-first` instances and one `max-uses` instance.
- `devstral` solved no instance, including `max-uses`, whose parent it solved in all three runs. On `envvar-first` it also failed the parent in 2 of 3 runs.

**What it does not show**
- It does not show memorisation, and it does not rule it out. Each instance cell is one run; `gemma4` did *better* on `max-uses-i101` than on its parent; the gap is not consistent across models.
- The three `max-uses` parent runs of `devstral` produced the same patch and token counts (so did `gemma4`'s two). They are one outcome repeated, not independent samples.
- An instance changes names and limits, and `max-uses` instances have one more feature test (56 against 55). A failure may come from that sensitivity as much as from anything remembered.

## Difficulty map of the 18 counted tasks

Full solves / runs, mean reward. Sorted hardest first by the mean over `devstral` and `gemma4`. Tasks have 2 to 5 runs of these two models, so ties and small differences mean nothing.

Sorted by the mean over the two round-2 models. Tasks with no run are listed last.

| task | qwen3-coder:30b | devstral-small-2:24b | gemma4:31b | mean (devstral, gemma4) |
|---|---|---|---|---|
| count-cap | - | 0/1, 0.00 | 0/1, 0.00 | 0.00 |
| value-pattern | - | 0/1, 0.00 | 0/1, 0.00 | 0.00 |
| trim-value-min-size-value-regex | 0/2, 0.00 | 0/2, 0.00 | 1/1, 1.00 | 0.33 |
| env-presence | - | 0/1, 0.83 | 0/1, 0.00 | 0.42 |
| all-or-none | 0/2, 0.00 | 0/2, 0.17 | 1/1, 1.00 | 0.44 |
| default-context | - | 0/1, 0.00 | 1/1, 1.00 | 0.50 |
| format-help-list | - | 0/1, 0.00 | 1/1, 1.00 | 0.50 |
| key-value | - | 1/1, 1.00 | 0/1, 0.00 | 0.50 |
| option-example | - | 0/1, 0.00 | 1/1, 1.00 | 0.50 |
| strip-value | - | 0/1, 0.00 | 1/1, 1.00 | 0.50 |
| trim-whitespace | - | 0/1, 0.00 | 1/1, 1.00 | 0.50 |
| envvar-first | 0/2, 0.00 | 1/3, 0.33 | 2/2, 1.00 | 0.60 |
| max-uses | 0/2, 0.00 | 3/3, 1.00 | 0/2, 0.00 | 0.60 |
| format-test-result | 0/2, 0.00 | 1/2, 0.50 | 1/1, 1.00 | 0.67 |
| variadic-min | 0/2, 0.00 | 1/2, 0.50 | 1/1, 1.00 | 0.67 |
| count-range | - | 1/1, 1.00 | 1/1, 1.00 | 1.00 |
| missing-prerequisite-error | - | 1/1, 1.00 | 1/1, 1.00 | 1.00 |
| pass-meta-key-factory | - | 1/1, 1.00 | 1/1, 1.00 | 1.00 |

**Full solves per model**

| set | model | runs | full solves | mean reward |
|---|---|---|---|---|
| stage 2 (12 tasks) | devstral-small-2:24b | 12 | 4 | 0.40 |
| stage 2 (12 tasks) | gemma4:31b | 12 | 8 | 0.67 |
| 18 counted tasks, rounds 1 and 2 | devstral-small-2:24b | 26 | 10 | 0.43 |
| 18 counted tasks, rounds 1 and 2 | gemma4:31b | 20 | 14 | 0.70 |

stage 2 (12 tasks): tasks fully solved by at least one of the two models: 9 of 12; not solved: count-cap, env-presence, value-pattern

18 counted tasks, rounds 1 and 2: tasks fully solved by at least one of the two models: 15 of 18; not solved: count-cap, env-presence, value-pattern

- Hardest: `count-cap` and `value-pattern` (0.00), then `trim-value-min-size-value-regex` (0.33).
- Easiest: `count-range`, `missing-prerequisite-error` and `pass-meta-key-factory` (both models solved them).
- Tasks fully solved at least once: `gemma4` 13 of 18, `devstral` 8 of 18.
- `qwen3-coder:30b` (round 1 only): 0 of 12 runs.

## Failure classes (round 2)

| Class | devstral-small-2:24b | gemma4:31b |
|---|---|---|
| all feature tests pass, breaks existing tests | 2 | 0 |
| breaks the package (whole regression suite fails) | 3 | 4 |
| incomplete feature | 3 | 1 |
| incomplete feature and breaks existing tests | 3 | 1 |
| no patch | 2 | 0 |
| solved | 5 | 12 |

- 13 of 36 runs ended at the 60-step cap (`LimitsExceeded`); their work was still scored and some solved the task.
- In `value-pattern__devstral-small-2-24b__a1` the agent also edited an existing test file (`tests/test_info_dict.py`). The run scored 0.0.
- Round 1's classes are unchanged (`../evidence/04-analysis.md`).

## Per-rule misses (round 2)

Only runs whose package still loads, has a patch and did not pass all feature tests. 'k/n' = failed tagged tests / tagged tests.

Same selection as round 1: package still loads, patch not empty, feature tests not all passed.

- count-cap__devstral-small-2-24b__a1: */differential 1/1, q_count/count 1/6, v_count/count 1/6, v_count/guard 1/1, v_max/max-n+1 1/1, v_src/single-source 1/3, v_src/source-pair 2/3
- env-presence__devstral-small-2-24b__a1: */differential 1/1, presence_needs_envvar/declaration 1/3, shout_act/activation-env 1/3, shout_src/single-source 1/4, shout_src/source-pair 1/3, upper_act/activation-env 1/3, upper_src/single-source 1/4, upper_src/source-pair 1/3
- env-presence__gemma4-31b__a1: */differential 1/1, presence_needs_envvar/declaration 1/3, quiet_src/single-source 4/4, quiet_src/source-pair 3/3, shout_act/activation 2/2, shout_act/activation-env 3/3, shout_src/single-source 4/4, shout_src/source-pair 3/3, upper_act/activation 2/2, upper_act/activation-env 3/3, upper_src/single-source 4/4, upper_src/source-pair 3/3
- envvar-first-i202__devstral-small-2-24b__a1: */differential 1/1, code_region_src/source-pair 1/6
- key-value__gemma4-31b__a1: */differential 1/1, def_pair/invalid 4/4, def_pair/valid 4/4, def_split/env-list 5/5, def_src/single-source 3/3, def_src/source-pair 6/6, def_state/state 4/4
- max-uses-i101__devstral-small-2-24b__a1: path_file_uses/env-uses 1/3, path_file_uses/max+1 1/1
- max-uses-i202__devstral-small-2-24b__a1: */differential 1/1, tag_file_min/min-n-1 1/1, tag_file_src/single-source 3/3, tag_file_src/source-pair 6/6, tag_file_uses/env-uses 1/3, tag_file_uses/max+1 1/1
- option-example__devstral-small-2-24b__a1: */differential 1/1, help_names/help 12/12, help_names/help-direct 3/4, mode_choice/member 2/2, mode_choice/outsider 1/1, mode_src/single-source 4/4, mode_src/source-pair 6/6, plain_src/single-source 3/3, plain_src/source-pair 3/3, timeout_src/single-source 3/3, timeout_src/source-pair 3/3, user_src/single-source 3/3, user_src/source-pair 3/3

## Limits

- **Slower endpoint than round 1.** Median job seconds per step: `gemma4` 15.9 against 10.3, `devstral` 9.1 against 6.7. Four runs hit the 20-minute cap (`count-cap` both models, `env-presence` and `value-pattern` with `gemma4`); round 1 had none. These are scored as the rules require, but all three unsolved tasks include such a run, so "hardest" partly reflects the endpoint. They were not re-run.
- Context: 9 of 18 `gemma4` and 10 of 18 `devstral` runs had a request above 30,000 tokens (limit 32,768); older context was probably dropped.
- One repository (`click`), two local models, mostly one attempt per cell. Repeats can differ (round 1). **No significance claim and no model ranking.**
- Each run was its own process, watched from the foreground (AG2-D9).
- Run times are whole Harbor jobs, including environment setup and scoring.

## Suggested lines for `PITCH_NUMBERS.md` (not applied)

1. "15 of 18 counted tasks were fully solved by at least one of two local agents; 3 were not (one repository, mostly one attempt, slow endpoint on those three)." Evidence: `docs/research/agents/round2/evidence/04-analysis.md`.
2. "A local agent solved 3 of 4 runs on freshly generated sealed instances without seeing their tests or solutions; a second solved 0 of 4. Too small to measure memorisation." Evidence: `docs/research/agents/round2/evidence/runs/`, `docs/research/agents/round2/evidence/04-analysis.md`.
3. "Full solves on the 12 tasks first run in round 2: 8 (`gemma4:31b`) and 4 (`devstral-small-2:24b`), one attempt each; not a ranking." Evidence: `docs/research/agents/round2/evidence/04-analysis.md`.

Per-run record: `evidence/04-analysis.md` (`python scripts/agents/analyse.py --round2`). Round 1's tables are byte-identical after the script change.
