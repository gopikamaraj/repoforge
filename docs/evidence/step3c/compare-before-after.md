## Before and after on the same cells

| Run | Attempts | ACCEPTED | Model calls | Calls per accepted | Minutes | Minutes per accepted | Accepted tasks |
|---|---|---|---|---|---|---|---|
| Step 3b a01-a11 (`20261125T153113Z-generate-0bb11d`) | 11 | **1** | 475 | 475 | 125.5 | 126 | `format-help-list` |
| Step 3c all a01-a11 (`20261126T132954Z-generate-079ead`) | 11 | **1** | 529 | 529 | 162.8 | 163 | `format-help-list` |
| Step 3b all 15 (`20261125T153113Z-generate-0bb11d`) | 15 | **1** | 709 | 709 | 181.1 | 181 | `format-help-list` |

## Where ideas stopped

| Stopped at | Step 3b a01-a11 | Step 3c all a01-a11 | Step 3b all 15 |
|---|---|---|---|
| C1 | 2 | 5 | 2 |
| C2 | 0 | 2 | 1 |
| C3 | 13 | 15 | 17 |
| D | 7 | 7 | 12 |
| E3 | 8 | 2 | 10 |
| F | 2 | 0 | 2 |
| ACCEPTED | 1 | 1 | 1 |

## The Step 3b C3 fault types (failed C3 checks, all retries)

| Fault | Step 3b a01-a11 | Step 3c all a01-a11 | Step 3b all 15 |
|---|---|---|---|
| non-literal expected value | 13 | 0 | 27 |
| call case without expr | 19 | 0 | 27 |
| TypeError the pin also raises | 21 | 12 | 21 |
| duplicate inputs (rejected) | 15 | 0 | 21 |
| cli case without a cli command | 18 | 0 | 18 |
| mocks the code under test | 7 | 0 | 13 |

## Calls, loading, thinking

| | Step 3b a01-a11 | Step 3c all a01-a11 | Step 3b all 15 |
|---|---|---|---|
| model-load seconds (total) | 49.5 | 1261.8 | 60.5 |
| thinking runaways (retried without) | 17 | 16 | 21 |
| of which stopped by the thinking cap | 0 | 13 | 0 |
| infrastructure re-sends | 0 | 0 | 0 |
| calls per server | primary 431, secondary 44 | primary 480, secondary 49 | primary 663, secondary 46 |

## Case handling

| | Step 3b a01-a11 | Step 3c all a01-a11 | Step 3b all 15 |
|---|---|---|---|
| arbitrations | 9 | 16 | 17 |
| gap fills | 3 | 0 | 3 |
| dropped cases | 2 | 2 | 3 |
| duplicates dropped by code | 0 | 1 | 0 |
| boundary inputs by code | 0 | 9 | 0 |
| pin-check repairs | 0 | 20 | 0 |
| E3 replacements | 0 | 7 | 0 |

## Per step: Step 3b a01-a11

| Step | Calls | Gaps | First-try pass | Pass after retries | Avg tries per gap | Avg context use | Avg latency s | of which model load s | Infra retries |
|---|---|---|---|---|---|---|---|---|---|
| B-idea | 106 | 88 | 75/88 (85%) | 88/88 (100%) | 1.20 | 15.2% | 30.3 | 0.1 | 0 |
| C1-api | 37 | 33 | 31/33 (94%) | 31/33 (94%) | 1.12 | 2.7% | 2.2 | 0.0 | 0 |
| C2-rules | 39 | 31 | 24/31 (77%) | 31/31 (100%) | 1.26 | 8.4% | 19.5 | 0.2 | 0 |
| C3-cases | 74 | 44 | 27/44 (61%) | 33/44 (75%) | 1.68 | 3.8% | 4.0 | 0.3 | 0 |
| C3-guards | 19 | 13 | 9/13 (69%) | 11/13 (85%) | 1.46 | 2.6% | 3.3 | 0.1 | 0 |
| C3-gap | 3 | 3 | 3/3 (100%) | 3/3 (100%) | 1.00 | 2.6% | 1.2 | 0.0 | 0 |
| D-reference | 151 | 63 | 35/63 (56%) | 40/63 (63%) | 2.40 | 5.0% | 4.0 | 0.0 | 0 |
| E3-arbitrate | 38 | 33 | 29/33 (88%) | 32/33 (97%) | 1.15 | 0.8% | 2.5 | 0.0 | 0 |
| F1-wrong | 8 | 6 | 2/6 (33%) | 3/6 (50%) | 1.33 | 1.4% | 2.0 | 0.0 | 0 |

## Per step: Step 3c all a01-a11

| Step | Calls | Gaps | First-try pass | Pass after retries | Avg tries per gap | Avg context use | Avg latency s | of which model load s | Infra retries |
|---|---|---|---|---|---|---|---|---|---|
| B-idea | 117 | 88 | 69/88 (78%) | 86/88 (98%) | 1.33 | 15.1% | 45.1 | 0.9 | 0 |
| C1-api | 45 | 32 | 24/32 (75%) | 27/32 (84%) | 1.41 | 2.9% | 2.2 | 0.3 | 0 |
| C2-rules | 35 | 27 | 21/27 (78%) | 25/27 (93%) | 1.30 | 6.8% | 25.1 | 1.6 | 0 |
| D-reference | 49 | 30 | 0/30 (0%) | 0/30 (0%) | 1.63 | 6.5% | 7.9 | 1.9 | 0 |
| E3-arbitrate | 57 | 54 | 52/54 (96%) | 54/54 (100%) | 1.06 | 0.7% | 7.4 | 5.5 | 0 |
| F1-wrong | 2 | 2 | 2/2 (100%) | 2/2 (100%) | 1.00 | 1.8% | 27.0 | 18.7 | 0 |
| C3a-pattern | 52 | 44 | 38/44 (86%) | 42/44 (95%) | 1.18 | 2.9% | 2.5 | 0.5 | 0 |
| C3b-fill | 4 | 4 | 4/4 (100%) | 4/4 (100%) | 1.00 | 0.9% | 4.1 | 2.4 | 0 |
| C3b-one | 35 | 27 | 23/27 (85%) | 23/27 (85%) | 1.30 | 3.0% | 4.4 | 2.0 | 0 |
| C3b-values | 71 | 42 | 26/42 (62%) | 29/42 (69%) | 1.69 | 3.3% | 3.9 | 1.2 | 0 |
| D-body | 62 | 48 | 24/48 (50%) | 24/48 (50%) | 1.29 | 5.0% | 11.3 | 7.3 | 0 |

## Per step: Step 3b all 15

| Step | Calls | Gaps | First-try pass | Pass after retries | Avg tries per gap | Avg context use | Avg latency s | of which model load s | Infra retries |
|---|---|---|---|---|---|---|---|---|---|
| B-idea | 139 | 120 | 106/120 (88%) | 120/120 (100%) | 1.16 | 15.6% | 28.9 | 0.1 | 0 |
| C1-api | 49 | 45 | 43/45 (96%) | 43/45 (96%) | 1.09 | 2.7% | 2.0 | 0.0 | 0 |
| C2-rules | 56 | 43 | 32/43 (74%) | 42/43 (98%) | 1.30 | 8.4% | 19.3 | 0.2 | 0 |
| C3-cases | 104 | 63 | 39/63 (62%) | 49/63 (78%) | 1.65 | 3.9% | 3.5 | 0.2 | 0 |
| C3-guards | 24 | 15 | 9/15 (60%) | 12/15 (80%) | 1.60 | 2.4% | 2.9 | 0.1 | 0 |
| C3-gap | 3 | 3 | 3/3 (100%) | 3/3 (100%) | 1.00 | 2.6% | 1.2 | 0.0 | 0 |
| D-reference | 262 | 84 | 35/84 (42%) | 40/84 (48%) | 3.12 | 5.9% | 4.3 | 0.0 | 0 |
| E3-arbitrate | 64 | 57 | 51/57 (89%) | 56/57 (98%) | 1.12 | 0.7% | 1.9 | 0.0 | 0 |
| F1-wrong | 8 | 6 | 2/6 (33%) | 3/6 (50%) | 1.33 | 1.4% | 2.0 | 0.0 | 0 |

## Per attempt

**Step 3b a01-a11**

| Attempt | Cell | Verdict | Ended at | Ideas tried | Minutes |
|---|---|---|---|---|---|
| a01 | change/termui/cross-command/new-parameter/2 | REJECTED | C3 | 3 | 18.2 |
| a02 | feature/shell-completion/parsing/new-function/2 | REJECTED | E3 | 3 | 17.0 |
| a03 | change/types/cross-command/changed-behaviour/1 | REJECTED | D | 3 | 14.3 |
| a04 | feature/help-formatting/state/new-function/2 | ACCEPTED | G-validate | 3 | 18.6 |
| a05 | change/testing/compatibility/new-parameter/1 | REJECTED | E3 | 3 | 7.2 |
| a06 | feature/termui/boundary/new-type/2 | REJECTED | C3 | 3 | 16.1 |
| a07 | change/core-context/cross-parameter/changed-behaviour/1 | REJECTED | E3 | 3 | 7.2 |
| a08 | feature/core-parsing/parsing/new-type/3 | REJECTED | C3 | 3 | 10.3 |
| a09 | change/decorators/output-format/new-parameter/2 | REJECTED | C3 | 3 | 6.2 |
| a10 | feature/shell-completion/boundary/new-function/1 | REJECTED | F | 3 | 4.8 |
| a11 | change/core-parsing/parsing/new-parameter/1 | REJECTED | C3 | 3 | 5.5 |

**Step 3c all a01-a11**

| Attempt | Cell | Verdict | Ended at | Ideas tried | Minutes |
|---|---|---|---|---|---|
| a01 | change/termui/cross-command/new-parameter/2 | REJECTED | C3 | 3 | 17.8 |
| a02 | feature/shell-completion/parsing/new-function/2 | REJECTED | D | 3 | 19.0 |
| a03 | change/types/cross-command/changed-behaviour/1 | REJECTED | D | 3 | 27.7 |
| a04 | feature/help-formatting/state/new-function/2 | ACCEPTED | G-validate | 2 | 28.9 |
| a05 | change/testing/compatibility/new-parameter/1 | REJECTED | C1 | 3 | 11.1 |
| a06 | feature/termui/boundary/new-type/2 | REJECTED | D | 3 | 14.5 |
| a07 | change/core-context/cross-parameter/changed-behaviour/1 | REJECTED | C3 | 3 | 15.5 |
| a08 | feature/core-parsing/parsing/new-type/3 | REJECTED | C3 | 3 | 8.8 |
| a09 | change/decorators/output-format/new-parameter/2 | REJECTED | D | 3 | 6.6 |
| a10 | feature/shell-completion/boundary/new-function/1 | REJECTED | C3 | 3 | 3.0 |
| a11 | change/core-parsing/parsing/new-parameter/1 | REJECTED | C1 | 3 | 9.8 |

**Step 3b all 15**

| Attempt | Cell | Verdict | Ended at | Ideas tried | Minutes |
|---|---|---|---|---|---|
| a01 | change/termui/cross-command/new-parameter/2 | REJECTED | C3 | 3 | 18.2 |
| a02 | feature/shell-completion/parsing/new-function/2 | REJECTED | E3 | 3 | 17.0 |
| a03 | change/types/cross-command/changed-behaviour/1 | REJECTED | D | 3 | 14.3 |
| a04 | feature/help-formatting/state/new-function/2 | ACCEPTED | G-validate | 3 | 18.6 |
| a05 | change/testing/compatibility/new-parameter/1 | REJECTED | E3 | 3 | 7.2 |
| a06 | feature/termui/boundary/new-type/2 | REJECTED | C3 | 3 | 16.1 |
| a07 | change/core-context/cross-parameter/changed-behaviour/1 | REJECTED | E3 | 3 | 7.2 |
| a08 | feature/core-parsing/parsing/new-type/3 | REJECTED | C3 | 3 | 10.3 |
| a09 | change/decorators/output-format/new-parameter/2 | REJECTED | C3 | 3 | 6.2 |
| a10 | feature/shell-completion/boundary/new-function/1 | REJECTED | F | 3 | 4.8 |
| a11 | change/core-parsing/parsing/new-parameter/1 | REJECTED | C3 | 3 | 5.5 |
| a12 | change/shell-completion/cross-command/changed-behaviour/3 | REJECTED | C3 | 3 | 5.9 |
| a13 | feature/termui/compatibility/new-type/2 | REJECTED | D | 3 | 22.9 |
| a14 | feature/testing/cross-parameter/new-function/2 | REJECTED | D | 3 | 20.9 |
| a15 | change/error-reporting/ordering/changed-behaviour/1 | REJECTED | C3 | 3 | 5.8 |

