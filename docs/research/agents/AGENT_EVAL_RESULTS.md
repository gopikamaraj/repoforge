# Local coding agents on six RepoForge v1.6 tasks (3 Dec 2026)

## Result in short
- `gemma4:31b` fully solved 5 of 6 tasks (one attempt each). `devstral-small-2:24b` solved 5 of 12 attempts (4 of 6 tasks at least once). `qwen3-coder:30b` solved 0 of 12.
- Every one of the six tasks was fully solved by at least one counted run. These tasks do **not** defeat current local agents.
- The most common failure was damaging existing behaviour, not missing the feature.
- Repeat attempts disagreed for `devstral` on 3 of 6 tasks, so a single run is not a model's score.

## Setup
| Item | Value |
|---|---|
| Tasks | six packages from tag `v1.6-submission`, unchanged |
| Harness | Harbor 0.25.0, built-in `mini-swe-agent` 2.4.6, native tool calls, bash only |
| Provider | LiteLLM `ollama_chat` (Ollama `/api/chat`) |
| Limits | 60 steps; 20-minute agent cap (`--agent-timeout-multiplier 0.6667`) |
| Sampling | temperature 0, seed 20261201, `num_ctx` 32768 |
| Config | `config/mswea-native.yaml`, sha256 `de1d59e6cb8c43c86c695177463982c1fbfe1fdc9150126c5ade014890482f2d` |
| Models (digest) | `qwen3-coder:30b` 06c1097efce0; `devstral-small-2:24b` 24277f07f62d; `gemma4:31b` 6316f0629137 |
| Endpoint | one Ollama server, host hash 4b67dd84 (shared GPU) |
| Scoring | Harbor reward from each package's own `test.sh` |
| Counted runs | 30: 12 + 12 + 6; evidence in `evidence/runs/` |

`gemma4:31b` is a general-purpose model added at the user's request (AG-D16, AG-D17). It had one attempt; the other two had two.

**Calibration** on `max-uses`: reference solution 1.0, empty patch 0.0, shipped wrong solution `m4-drop-validate-tag-min` 0.6 (33/55), equal to its recorded v1.6 score. Evidence: `evidence/runs/calib-*`.

**Isolation:** the agent container held no `tests/` or `solution/` (`evidence/02-agent-container-contents.txt`). Across the 30 counted trajectories, a pattern search of every command found no network fetch or install, no access to `/tests` or `/solution`, no git history reading and no reading of an installed `click`.

## Results: reward (feature tests passed / total)
Reward: 0.0 if any existing test fails; 1.0 if every feature test passes; otherwise the share passing.

| Task | qwen3-coder:30b a1 | qwen3-coder:30b a2 | devstral-small-2:24b a1 | devstral-small-2:24b a2 | gemma4:31b a1 | task mean |
|---|---|---|---|---|---|---|
| max-uses | 0.00 (31/55) | 0.00 (31/55) | 1.00 (55/55) | 1.00 (55/55) | 0.00 (0/55) | 0.40 |
| envvar-first | 0.00 (0/63) | 0.00 (0/63) | 1.00 (63/63) | 0.00 (0/63) | 1.00 (63/63) | 0.40 |
| trim-value-min-size-value-regex | 0.00 (0/57) | 0.00 (0/57) | 0.00 (57/57) | 0.00 (0/57) | 1.00 (57/57) | 0.20 |
| variadic-min | 0.00 (0/53) | 0.00 (0/53) | 0.00 (0/53) | 1.00 (53/53) | 1.00 (53/53) | 0.40 |
| all-or-none | 0.00 (0/66) | 0.00 (0/66) | 0.17 (11/66) | 0.17 (11/66) | 1.00 (66/66) | 0.27 |
| format-test-result | 0.00 (10/10) | 0.00 (10/10) | 0.00 (10/10) | 1.00 (10/10) | 1.00 (10/10) | 0.40 |

| Model | runs | full solves | tasks solved at least once | mean reward | exits | largest request | runs over 30,000 tokens |
|---|---|---|---|---|---|---|---|
| qwen3-coder:30b | 12 | 0 | 0/6 | 0.00 | {'LimitsExceeded': 10, 'Submitted': 2} | 25344 | 0 |
| devstral-small-2:24b | 12 | 5 | 4/6 | 0.44 | {'Submitted': 3, 'RepeatedFormatError': 1, 'LimitsExceeded': 8} | 32747 | 9 |
| gemma4:31b | 6 | 5 | 5/6 | 0.83 | {'Submitted': 5, 'LimitsExceeded': 1} | 32684 | 2 |

## Failure classes (counted runs)
| Class | qwen3-coder:30b | devstral-small-2:24b | gemma4:31b |
|---|---|---|---|
| all feature tests pass, breaks existing tests | 2 | 2 | 0 |
| breaks the package (whole regression suite fails) | 8 | 3 | 1 |
| incomplete feature | 0 | 2 | 0 |
| incomplete feature and breaks existing tests | 2 | 0 | 0 |
| solved | 0 | 5 | 5 |

- "Breaks the package": all 2,434 existing tests failed, so the feature tests could not pass either.
- No run had a patch that failed to apply (patches are scored in place), and no counted run ended with an empty patch.
- Every patch edited the same source file as the reference solution, so none failed by editing the wrong file.
- "Did not finish": see the exits column above. `LimitsExceeded` means the 60-step cap; the work done by then was still scored, and some such runs scored 1.0. No run hit the time cap (longest agent time 6.7 minutes).

## Per-rule misses
Only runs whose package still loads and that did not fully pass the feature tests. 'k/n' = failed tagged tests / tagged tests; a test with two tags counts for both.

- all-or-none__devstral-small-2-24b__a1: */differential 1/1, proxy_group/alone 3/3, proxy_group/missing 3/3, proxy_group/non-explicit 6/6, tls_group/alone 2/2, tls_group/missing 2/2, tls_group/non-explicit 4/4
- all-or-none__devstral-small-2-24b__a2: */differential 1/1, proxy_group/alone 3/3, proxy_group/missing 3/3, proxy_group/non-explicit 6/6, tls_group/alone 2/2, tls_group/missing 2/2, tls_group/non-explicit 4/4
- max-uses__qwen3-coder-30b__a1: */differential 1/1, tag_min/min-n-1 1/1, tag_src/single-source 3/3, tag_src/source-pair 6/6, tag_uses/env-uses 1/3, tag_uses/max+1 1/1
- max-uses__qwen3-coder-30b__a2: */differential 1/1, tag_min/min-n-1 1/1, tag_src/single-source 3/3, tag_src/source-pair 6/6, tag_uses/env-uses 1/3, tag_uses/max+1 1/1

Reading of these:
- `all-or-none` (`devstral`, both attempts): the group rules failed when an option was given alone, was missing, or its value did not come from the command line.
- `max-uses` (`qwen3-coder`, both attempts): value-source precedence, and the boundaries one above the maximum and one below the minimum.
- The other failed runs either broke the package (no per-rule information) or passed every feature test.

## Which tasks were hardest
- Lowest mean reward: `trim-value-min-size-value-regex` (0.20; solved only by `gemma4`) and `all-or-none` (0.27; solved only by `gemma4`).
- The other four had a mean of 0.40.
- No task went unsolved.

## Follow-ups (exploratory, never counted)
Added during the day at the user's request (AG-D18, AG-D19). Runs were picked **because they failed** at the step cap, each ran once, so they cannot show that a longer limit caused any change.

### Follow-up: 120 steps, 32k (exploratory, not counted)

| Run | counted first attempt | follow-up | steps | exit | largest request |
|---|---|---|---|---|---|
| all-or-none / qwen3-coder:30b | 0.00 (0/66) | 0.00 (0/66) | 120 | LimitsExceeded | 32767 |
| envvar-first / qwen3-coder:30b | 0.00 (0/63) | 0.00 (0/63) | 120 | LimitsExceeded | 32738 |
| format-test-result / devstral-small-2:24b | 0.00 (10/10) | 1.00 (10/10) | 51 | Submitted | 26490 |
| max-uses / gemma4:31b | 0.00 (0/55) | 1.00 (55/55) | 74 | Submitted | 32684 |
| max-uses / qwen3-coder:30b | 0.00 (31/55) | 0.00 (31/55) | 120 | LimitsExceeded | 32746 |
| trim-value-min-size-value-regex / qwen3-coder:30b | 0.00 (0/57) | 0.00 (0/57) | 108 | Submitted | 31998 |
| variadic-min / devstral-small-2:24b | 0.00 (0/53) | 0.00 (0/53) | 120 | LimitsExceeded | 32764 |
| variadic-min / qwen3-coder:30b | 0.00 (0/53) | 0.00 (0/53) | 120 | LimitsExceeded | 29984 |

### Follow-up: 120 steps, 64k (exploratory, not counted)

| Run | counted first attempt | follow-up | steps | exit | largest request |
|---|---|---|---|---|---|
| max-uses / qwen3-coder:30b | 0.00 (31/55) | 0.00 (0/55) | 120 | LimitsExceeded | 33160 |

- Two of the eight 32k follow-ups were solved. `devstral` on `format-test-result` submitted at step 51, inside the original cap, so extra steps do not explain that one. `gemma4` on `max-uses` submitted at step 74.
- `qwen3-coder` solved none of its five at 120 steps, nor `max-uses` with 64k.

## Possible reasons `qwen3-coder` solved nothing (not tested)
It edited with `sed` substitutions over guessed line ranges, often left the package unable to load, and ran `pytest` in about 2% of its commands (`devstral` 5%, `gemma4` 4%, first attempts). The share of commands spent reading code was similar for all three (57% to 64%). A poor fit between this model and the harness is also possible.

## Limits
- Six tasks from one repository (`click`); 30 counted runs; local models only; one or two attempts each. **No significance claim and no model ranking.**
- Not deterministic despite temperature 0 and a fixed seed: `devstral` differed between attempts on `envvar-first`, `variadic-min` and `format-test-result`. The GPU server was shared with other users.
- Context: 9 of 12 `devstral` runs and 2 of 6 `gemma4` runs had a request above 30,000 tokens (limit 32,768). Older context was probably dropped, which may have lowered scores.
- The step cap ended most `qwen3-coder` and `devstral` runs.
- Edits outside `/app` were not observable.
- The harness was changed once, after the first text-mode results were seen (AG-D14, AG-D15): `devstral` could not follow the text format. The switch rule was whether tool calls parsed, not the score. All earlier runs are not counted. Their folder, `evidence/runs-superseded/` (5 MB), is **left out of the release**; it is kept on the branch `research/agents`.
- Task provenance: `format-test-result` was drafted by Gemini (`gemini-3.8-flash`). `trim-value-min-size-value-regex` came from spec generation in which a local model chose ids from code-made lists; the specgen2 records name `gemma4:26b`, the **same model family** as `gemma4:31b`, which solved that task. `devstral` ran the same tasks without that relation and did not solve it.
- Run times (`job s`) are whole Harbor jobs, including environment setup and scoring.

## Lines added to `PITCH_NUMBERS.md`
1. "Each of 6 sampled tasks was fully solved by at least one local agent that never saw the tests or reference solution (30 runs, 3 models)." Evidence: `docs/research/agents/evidence/runs/`, `evidence/04-analysis.md`.
2. "Full solves differed widely across agents on the same harness: 5/6 (`gemma4:31b`, one attempt), 5/12 (`devstral-small-2:24b`), 0/12 (`qwen3-coder:30b`); small sample, not a ranking." Evidence: `evidence/04-analysis.md`.
3. "In 4 of 30 runs the agent passed every feature test but broke existing behaviour, and the task scored it 0.0." Evidence: `evidence/04-analysis.md` (failure classes).

## Per-run record
| Run | reward | features | regressions failed | guards failed | steps | job s | tokens in/out | exit | patch bytes | files |
|---|---|---|---|---|---|---|---|---|---|---|
| all-or-none__devstral-small-2-24b__a1 | 0.17 | 11/66 | 0 | 0 | 60 | 483 | 1156478/15406 | Submitted | 4464 | src/click/core.py |
| all-or-none__devstral-small-2-24b__a2 | 0.17 | 11/66 | 0 | 0 | 58 | 488 | 1092648/15188 | RepeatedFormatError | 4462 | src/click/core.py |
| all-or-none__gemma4-31b__a1 | 1.00 | 66/66 | 0 | 0 | 38 | 438 | 481357/11679 | Submitted | 3585 | src/click/core.py |
| all-or-none__qwen3-coder-30b__a1 | 0.00 | 0/66 | 2434 | 3 | 60 | 233 | 833133/5661 | LimitsExceeded | 3341 | src/click/core.py |
| all-or-none__qwen3-coder-30b__a2 | 0.00 | 0/66 | 2434 | 3 | 60 | 269 | 833133/5661 | LimitsExceeded | 3341 | src/click/core.py |
| envvar-first__devstral-small-2-24b__a1 | 1.00 | 63/63 | 0 | 0 | 60 | 467 | 1212161/13049 | LimitsExceeded | 3531 | src/click/core.py |
| envvar-first__devstral-small-2-24b__a2 | 0.00 | 0/63 | 2434 | 0 | 60 | 304 | 1105501/6722 | LimitsExceeded | 2288 | src/click/core.py |
| envvar-first__gemma4-31b__a1 | 1.00 | 63/63 | 0 | 0 | 51 | 521 | 963758/13345 | Submitted | 3588 | src/click/core.py |
| envvar-first__qwen3-coder-30b__a1 | 0.00 | 0/63 | 2434 | 0 | 60 | 239 | 819731/4649 | LimitsExceeded | 15623 | src/click/core.py |
| envvar-first__qwen3-coder-30b__a2 | 0.00 | 0/63 | 2434 | 0 | 60 | 214 | 770903/4159 | LimitsExceeded | 4551 | src/click/core.py |
| format-test-result__devstral-small-2-24b__a1 | 0.00 | 10/10 | 3 | 0 | 60 | 298 | 848714/5808 | LimitsExceeded | 993 | src/click/testing.py |
| format-test-result__devstral-small-2-24b__a2 | 1.00 | 10/10 | 0 | 0 | 42 | 295 | 572737/6654 | Submitted | 910 | src/click/testing.py |
| format-test-result__gemma4-31b__a1 | 1.00 | 10/10 | 0 | 0 | 13 | 238 | 101825/4660 | Submitted | 1112 | src/click/testing.py |
| format-test-result__qwen3-coder-30b__a1 | 0.00 | 10/10 | 1 | 0 | 47 | 243 | 546699/5799 | Submitted | 1059 | src/click/testing.py |
| format-test-result__qwen3-coder-30b__a2 | 0.00 | 10/10 | 1 | 0 | 42 | 222 | 457737/4570 | Submitted | 1059 | src/click/testing.py |
| max-uses__devstral-small-2-24b__a1 | 1.00 | 55/55 | 0 | 0 | 60 | 359 | 1198289/7334 | LimitsExceeded | 3373 | src/click/core.py |
| max-uses__devstral-small-2-24b__a2 | 1.00 | 55/55 | 0 | 0 | 60 | 327 | 1198289/7334 | LimitsExceeded | 3373 | src/click/core.py |
| max-uses__gemma4-31b__a1 | 0.00 | 0/55 | 2434 | 3 | 60 | 500 | 1181321/12016 | LimitsExceeded | 3825 | src/click/core.py |
| max-uses__qwen3-coder-30b__a1 | 0.00 | 31/55 | 14 | 0 | 60 | 260 | 833031/6135 | LimitsExceeded | 2081 | src/click/core.py |
| max-uses__qwen3-coder-30b__a2 | 0.00 | 31/55 | 14 | 0 | 60 | 245 | 833031/6135 | LimitsExceeded | 2081 | src/click/core.py |
| trim-value-min-size-value-regex__devstral-small-2-24b__a1 | 0.00 | 57/57 | 1 | 0 | 57 | 408 | 972315/12190 | Submitted | 3896 | src/click/types.py |
| trim-value-min-size-value-regex__devstral-small-2-24b__a2 | 0.00 | 0/57 | 2434 | 4 | 60 | 341 | 1129285/9439 | LimitsExceeded | 3829 | src/click/types.py |
| trim-value-min-size-value-regex__gemma4-31b__a1 | 1.00 | 57/57 | 0 | 0 | 41 | 424 | 598332/10633 | Submitted | 2752 | src/click/types.py |
| trim-value-min-size-value-regex__qwen3-coder-30b__a1 | 0.00 | 0/57 | 2434 | 4 | 60 | 248 | 743169/6545 | LimitsExceeded | 1656 | src/click/types.py |
| trim-value-min-size-value-regex__qwen3-coder-30b__a2 | 0.00 | 0/57 | 2434 | 4 | 60 | 231 | 743169/6545 | LimitsExceeded | 1656 | src/click/types.py |
| variadic-min__devstral-small-2-24b__a1 | 0.00 | 0/53 | 2434 | 3 | 60 | 396 | 1229455/11129 | LimitsExceeded | 3142 | src/click/core.py |
| variadic-min__devstral-small-2-24b__a2 | 1.00 | 53/53 | 0 | 0 | 60 | 410 | 1183622/9551 | LimitsExceeded | 1833 | src/click/core.py |
| variadic-min__gemma4-31b__a1 | 1.00 | 53/53 | 0 | 0 | 42 | 358 | 601411/7929 | Submitted | 2482 | src/click/core.py |
| variadic-min__qwen3-coder-30b__a1 | 0.00 | 0/53 | 2434 | 3 | 60 | 253 | 869735/6311 | LimitsExceeded | 7587 | src/click/core.py |
| variadic-min__qwen3-coder-30b__a2 | 0.00 | 0/53 | 2434 | 3 | 60 | 248 | 869735/6311 | LimitsExceeded | 7587 | src/click/core.py |

## Offline suite
840 passed, 6 failed, 6 skipped, 29 deselected (`evidence/05-offline-suite.txt`). Six research test files were not run because `hypothesis` is not installed. Of the 6 failures, 5 are advisor tests and 1 is a stepper test; at least one error is `No module named 'libcst'`, and missing dependencies are the likely cause of the rest, which was not confirmed. This branch changes nothing outside `docs/research/agents/` and `scripts/agents/`.

## What the release contains
`evidence/runs/` (the 30 counted runs and the calibrations), the analysis, the follow-ups, the smoke test and the demo run. `evidence/runs-superseded/` is only on `research/agents`; `DECISIONS.md`, `PROGRESS.md` and `BLOCKERS.md` mention it and the branch history as they were during the run.

## Secret scan before release (3 Dec 2026)
`scripts/release/secret_scan.py tree` over `docs/research/agents/` and `scripts/agents/`: 0 tunnel URLs, 0 tokens, 0 secret assignments; 42 `personal_path` matches, all `/home/agent`, the user inside the task container. Extra searches for the endpoint host names and the owner's account name: 0.
