counted round 2 runs: 36

## Instances beside parents

| family | model | parent, round 1 | parent, round 2 | instance i101 | instance i202 |
|---|---|---|---|---|---|
| max-uses | gemma4:31b | 0.00 (0/55) breaks the package (whole regression suite fails) | 0.00 (0/55) breaks the package (whole regression suite fails) | 1.00 (56/56) solved | 0.00 (0/56) breaks the package (whole regression suite fails) |
| max-uses | devstral-small-2:24b | 1.00 (55/55) solved; 1.00 (55/55) solved | 1.00 (55/55) solved | 0.00 (54/56) incomplete feature and breaks existing tests | 0.38 (21/56) incomplete feature |
| envvar-first | gemma4:31b | 1.00 (63/63) solved | 1.00 (63/63) solved | 1.00 (63/63) solved | 1.00 (63/63) solved |
| envvar-first | devstral-small-2:24b | 1.00 (63/63) solved; 0.00 (0/63) breaks the package (whole regression suite fails) | 0.00 (0/63) breaks the package (whole regression suite fails) | 0.00 (0/63) breaks the package (whole regression suite fails) | 0.00 (59/63) incomplete feature and breaks existing tests |

## All counted tasks, rounds 1 and 2 (full solves / runs, mean reward), hardest first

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

## Round 2 runs

| run | reward | features | regressions failed | guards failed | steps | job s | tokens in/out | largest request | exit | class |
|---|---|---|---|---|---|---|---|---|---|---|
| count-cap__devstral-small-2-24b__a1 | 0.00 | 28/58 | 4 | 1 | 53 | 1338 | 892725/4481 | 24500 | AgentTimeoutError | incomplete feature and breaks existing tests |
| count-cap__gemma4-31b__a1 | 0.00 | 20/58 | 2434 | 1 | 25 | 1332 | 326774/5393 | 21637 | AgentTimeoutError | breaks the package (whole regression suite fails) |
| count-range__devstral-small-2-24b__a1 | 1.00 | 70/70 | 0 | 0 | 60 | 602 | 1106015/8260 | 32760 | LimitsExceeded | solved |
| count-range__gemma4-31b__a1 | 1.00 | 70/70 | 0 | 0 | 25 | 574 | 329665/5694 | 21493 | Submitted | solved |
| default-context__devstral-small-2-24b__a1 | 0.00 | 0/40 | 0 | 0 | 60 | 604 | 956719/9115 | 25022 | LimitsExceeded | no patch |
| default-context__gemma4-31b__a1 | 1.00 | 40/40 | 0 | 0 | 33 | 377 | 335782/6991 | 17950 | Submitted | solved |
| env-presence__devstral-small-2-24b__a1 | 0.83 | 55/66 | 0 | 0 | 47 | 770 | 828239/8424 | 32723 | RepeatedFormatError | incomplete feature |
| env-presence__gemma4-31b__a1 | 0.00 | 2/66 | 382 | 0 | 59 | 1322 | 1212158/13711 | 32692 | AgentTimeoutError | incomplete feature and breaks existing tests |
| envvar-first-i101__devstral-small-2-24b__a1 | 0.00 | 0/63 | 2434 | 0 | 60 | 338 | 1188151/7312 | 29849 | LimitsExceeded | breaks the package (whole regression suite fails) |
| envvar-first-i101__gemma4-31b__a1 | 1.00 | 63/63 | 0 | 0 | 49 | 532 | 1006745/12069 | 32640 | Submitted | solved |
| envvar-first-i202__devstral-small-2-24b__a1 | 0.00 | 59/63 | 7 | 0 | 52 | 421 | 1016701/13944 | 32545 | RepeatedFormatError | incomplete feature and breaks existing tests |
| envvar-first-i202__gemma4-31b__a1 | 1.00 | 63/63 | 0 | 0 | 32 | 403 | 489581/9639 | 27869 | Submitted | solved |
| envvar-first__devstral-small-2-24b__a1 | 0.00 | 0/63 | 2434 | 0 | 60 | 363 | 1334828/8779 | 32756 | LimitsExceeded | breaks the package (whole regression suite fails) |
| envvar-first__gemma4-31b__a1 | 1.00 | 63/63 | 0 | 0 | 50 | 547 | 935685/13220 | 32567 | Submitted | solved |
| format-help-list__devstral-small-2-24b__a1 | 0.00 | 0/6 | 0 | 0 | 20 | 182 | 132290/2026 | 9876 | RepeatedFormatError | no patch |
| format-help-list__gemma4-31b__a1 | 1.00 | 6/6 | 0 | 0 | 16 | 263 | 175659/5652 | 15749 | Submitted | solved |
| key-value__devstral-small-2-24b__a1 | 1.00 | 64/64 | 0 | 0 | 60 | 367 | 941842/10479 | 30384 | LimitsExceeded | solved |
| key-value__gemma4-31b__a1 | 0.00 | 0/64 | 0 | 0 | 36 | 404 | 446242/11007 | 19832 | Submitted | incomplete feature |
| max-uses-i101__devstral-small-2-24b__a1 | 0.00 | 54/56 | 83 | 0 | 60 | 432 | 1294297/6918 | 32729 | LimitsExceeded | incomplete feature and breaks existing tests |
| max-uses-i101__gemma4-31b__a1 | 1.00 | 56/56 | 0 | 0 | 59 | 524 | 1175444/10409 | 32625 | Submitted | solved |
| max-uses-i202__devstral-small-2-24b__a1 | 0.38 | 21/56 | 0 | 0 | 45 | 341 | 882305/9920 | 31877 | RepeatedFormatError | incomplete feature |
| max-uses-i202__gemma4-31b__a1 | 0.00 | 0/56 | 2434 | 3 | 60 | 628 | 1403396/11612 | 32734 | Submitted | breaks the package (whole regression suite fails) |
| max-uses__devstral-small-2-24b__a1 | 1.00 | 55/55 | 0 | 0 | 60 | 370 | 1198289/7334 | 32162 | LimitsExceeded | solved |
| max-uses__gemma4-31b__a1 | 0.00 | 0/55 | 2434 | 3 | 60 | 503 | 1181321/12016 | 32684 | LimitsExceeded | breaks the package (whole regression suite fails) |
| missing-prerequisite-error__devstral-small-2-24b__a1 | 1.00 | 17/17 | 0 | 0 | 60 | 938 | 967892/10197 | 25481 | LimitsExceeded | solved |
| missing-prerequisite-error__gemma4-31b__a1 | 1.00 | 17/17 | 0 | 0 | 15 | 283 | 136536/6071 | 15557 | Submitted | solved |
| option-example__devstral-small-2-24b__a1 | 0.00 | 0/85 | 0 | 0 | 60 | 816 | 919026/2950 | 22205 | LimitsExceeded | incomplete feature |
| option-example__gemma4-31b__a1 | 1.00 | 85/85 | 0 | 0 | 48 | 1117 | 895830/13854 | 31421 | Submitted | solved |
| pass-meta-key-factory__devstral-small-2-24b__a1 | 1.00 | 5/5 | 0 | 0 | 60 | 466 | 1122033/14310 | 32730 | LimitsExceeded | solved |
| pass-meta-key-factory__gemma4-31b__a1 | 1.00 | 5/5 | 0 | 0 | 18 | 340 | 162796/9270 | 17857 | Submitted | solved |
| strip-value__devstral-small-2-24b__a1 | 0.00 | 0/51 | 2434 | 1 | 60 | 1046 | 984507/3287 | 23907 | LimitsExceeded | breaks the package (whole regression suite fails) |
| strip-value__gemma4-31b__a1 | 1.00 | 51/51 | 0 | 0 | 55 | 916 | 1302410/9920 | 32761 | Submitted | solved |
| trim-whitespace__devstral-small-2-24b__a1 | 0.00 | 55/55 | 1 | 0 | 39 | 352 | 446160/10408 | 27696 | Submitted | all feature tests pass, breaks existing tests |
| trim-whitespace__gemma4-31b__a1 | 1.00 | 55/55 | 0 | 0 | 36 | 552 | 594156/10749 | 31947 | Submitted | solved |
| value-pattern__devstral-small-2-24b__a1 | 0.00 | 51/51 | 7 | 0 | 60 | 1035 | 1105122/8478 | 32672 | LimitsExceeded | all feature tests pass, breaks existing tests |
| value-pattern__gemma4-31b__a1 | 0.00 | 0/51 | 2434 | 1 | 31 | 1326 | 363607/5185 | 20445 | AgentTimeoutError | breaks the package (whole regression suite fails) |

## Models

| set | model | runs | full solves | mean reward |
|---|---|---|---|---|
| stage 2 (12 tasks) | devstral-small-2:24b | 12 | 4 | 0.40 |
| stage 2 (12 tasks) | gemma4:31b | 12 | 8 | 0.67 |
| 18 counted tasks, rounds 1 and 2 | devstral-small-2:24b | 26 | 10 | 0.43 |
| 18 counted tasks, rounds 1 and 2 | gemma4:31b | 20 | 14 | 0.70 |

stage 2 (12 tasks): tasks fully solved by at least one of the two models: 9 of 12; not solved: count-cap, env-presence, value-pattern

18 counted tasks, rounds 1 and 2: tasks fully solved by at least one of the two models: 15 of 18; not solved: count-cap, env-presence, value-pattern

## Failure classes, round 2 runs

| Class | devstral-small-2:24b | gemma4:31b |
|---|---|---|
| all feature tests pass, breaks existing tests | 2 | 0 |
| breaks the package (whole regression suite fails) | 3 | 4 |
| incomplete feature | 3 | 1 |
| incomplete feature and breaks existing tests | 3 | 1 |
| no patch | 2 | 0 |
| solved | 5 | 12 |

## Per-rule misses, round 2

Same selection as round 1: package still loads, patch not empty, feature tests not all passed.

- count-cap__devstral-small-2-24b__a1: */differential 1/1, q_count/count 1/6, v_count/count 1/6, v_count/guard 1/1, v_max/max-n+1 1/1, v_src/single-source 1/3, v_src/source-pair 2/3
- env-presence__devstral-small-2-24b__a1: */differential 1/1, presence_needs_envvar/declaration 1/3, shout_act/activation-env 1/3, shout_src/single-source 1/4, shout_src/source-pair 1/3, upper_act/activation-env 1/3, upper_src/single-source 1/4, upper_src/source-pair 1/3
- env-presence__gemma4-31b__a1: */differential 1/1, presence_needs_envvar/declaration 1/3, quiet_src/single-source 4/4, quiet_src/source-pair 3/3, shout_act/activation 2/2, shout_act/activation-env 3/3, shout_src/single-source 4/4, shout_src/source-pair 3/3, upper_act/activation 2/2, upper_act/activation-env 3/3, upper_src/single-source 4/4, upper_src/source-pair 3/3
- envvar-first-i202__devstral-small-2-24b__a1: */differential 1/1, code_region_src/source-pair 1/6
- key-value__gemma4-31b__a1: */differential 1/1, def_pair/invalid 4/4, def_pair/valid 4/4, def_split/env-list 5/5, def_src/single-source 3/3, def_src/source-pair 6/6, def_state/state 4/4
- max-uses-i101__devstral-small-2-24b__a1: path_file_uses/env-uses 1/3, path_file_uses/max+1 1/1
- max-uses-i202__devstral-small-2-24b__a1: */differential 1/1, tag_file_min/min-n-1 1/1, tag_file_src/single-source 3/3, tag_file_src/source-pair 6/6, tag_file_uses/env-uses 1/3, tag_file_uses/max+1 1/1
- option-example__devstral-small-2-24b__a1: */differential 1/1, help_names/help 12/12, help_names/help-direct 3/4, mode_choice/member 2/2, mode_choice/outsider 1/1, mode_src/single-source 4/4, mode_src/source-pair 6/6, plain_src/single-source 3/3, plain_src/source-pair 3/3, timeout_src/single-source 3/3, timeout_src/source-pair 3/3, user_src/single-source 3/3, user_src/source-pair 3/3
