counted runs: 30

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

## Per run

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

## Failure classes (counted runs)

| Class | qwen3-coder:30b | devstral-small-2:24b | gemma4:31b |
|---|---|---|---|
| all feature tests pass, breaks existing tests | 2 | 2 | 0 |
| breaks the package (whole regression suite fails) | 8 | 3 | 1 |
| incomplete feature | 0 | 2 | 0 |
| incomplete feature and breaks existing tests | 2 | 0 | 0 |
| solved | 0 | 5 | 5 |

## Per-rule misses

Only runs whose package still loads and that did not fully pass the feature tests. 'k/n' = failed tagged tests / tagged tests; a test with two tags counts for both.

- all-or-none__devstral-small-2-24b__a1: */differential 1/1, proxy_group/alone 3/3, proxy_group/missing 3/3, proxy_group/non-explicit 6/6, tls_group/alone 2/2, tls_group/missing 2/2, tls_group/non-explicit 4/4
- all-or-none__devstral-small-2-24b__a2: */differential 1/1, proxy_group/alone 3/3, proxy_group/missing 3/3, proxy_group/non-explicit 6/6, tls_group/alone 2/2, tls_group/missing 2/2, tls_group/non-explicit 4/4
- max-uses__qwen3-coder-30b__a1: */differential 1/1, tag_min/min-n-1 1/1, tag_src/single-source 3/3, tag_src/source-pair 6/6, tag_uses/env-uses 1/3, tag_uses/max+1 1/1
- max-uses__qwen3-coder-30b__a2: */differential 1/1, tag_min/min-n-1 1/1, tag_src/single-source 3/3, tag_src/source-pair 6/6, tag_uses/env-uses 1/3, tag_uses/max+1 1/1

## Follow-up: 120 steps, 32k (exploratory, not counted)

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

## Follow-up: 120 steps, 64k (exploratory, not counted)

| Run | counted first attempt | follow-up | steps | exit | largest request |
|---|---|---|---|---|---|
| max-uses / qwen3-coder:30b | 0.00 (31/55) | 0.00 (0/55) | 120 | LimitsExceeded | 33160 |
