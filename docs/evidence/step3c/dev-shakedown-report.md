# Local flow report (2026-11-26 03:44 UTC)

Run `20261126T032520Z-generate-1fed44`, chain `ollama`, seed 5, target 2 ACCEPTED in at most 2 attempts. No paid model calls (the local flow refuses other backends).

**0 of 2 attempts ACCEPTED.** Wall time 19.0 min; model calls 168.

| Attempt | Cell | Task | Verdict | Ended at | Ideas ok / tried | Arbitrations | Gap fills | Wrong (targeted / mechanical) | Calls | Min |
|---|---|---|---|---|---|---|---|---|---|---|
| a01 | feature/help-formatting/state/new-function/2 | `format-kv` | **REJECTED** | D | 8 / 3 | 7 | 0 | 0 / 0 | 97 | 11.0 |
| a02 | change/types/cross-command/changed-behaviour/1 | `datetime-iso-only` | **REJECTED** | E3 | 7 / 3 | 1 | 0 | 0 / 0 | 71 | 8.0 |

## Per step

| Step | Calls | Gaps | First-try pass | Pass after retries | Avg tries per gap | Avg context use | Avg latency s | of which model load s | Infra retries |
|---|---|---|---|---|---|---|---|---|---|
| B-idea | 22 | 16 | 11/16 (69%) | 16/16 (100%) | 1.38 | 14.4% | 22.3 | 0.0 | 0 |
| C1-api | 6 | 6 | 6/6 (100%) | 6/6 (100%) | 1.00 | 2.7% | 1.1 | 0.0 | 0 |
| C2-rules | 8 | 6 | 4/6 (67%) | 6/6 (100%) | 1.33 | 10.0% | 17.8 | 0.0 | 0 |
| D-reference | 6 | 6 | 4/6 (67%) | 4/6 (67%) | 1.00 | 5.4% | 3.6 | 0.0 | 0 |
| E3-arbitrate | 29 | 27 | 25/27 (93%) | 27/27 (100%) | 1.07 | 0.7% | 1.0 | 0.0 | 0 |
| C3a-pattern | 11 | 11 | 11/11 (100%) | 11/11 (100%) | 1.00 | 2.9% | 1.4 | 0.0 | 0 |
| C3b-fill | 1 | 1 | 1/1 (100%) | 1/1 (100%) | 1.00 | 1.0% | 0.7 | 0.0 | 0 |
| C3b-one | 14 | 12 | 10/12 (83%) | 12/12 (100%) | 1.17 | 3.1% | 1.4 | 0.0 | 0 |
| C3b-values | 13 | 11 | 10/11 (91%) | 10/11 (91%) | 1.18 | 3.2% | 1.8 | 0.0 | 0 |
| D-body | 58 | 42 | 2/42 (5%) | 3/42 (7%) | 1.38 | 6.6% | 3.1 | 0.0 | 0 |

## Reasons

- **a01** (D): D: no reference passes every public case: R1-normal-1: AssertionError: expected "'  k1: v1\\n  k2: v2'", got 'k1: v1\nk2: v2'
assert 'k1: v1\nk2: v2' == "'  k1: v1\\n  k2: v2'"
  
  - '  k1: v1\n  k2: v2'
  + k1: v1
  + k2: v2
  - idea `indent-lines` stopped at D: no reference passes every public case; arbitration kept the cases: R1-normal-1: AssertionError: expected '  line1\n\n  line2', got '"  ""line1\\n\\nline2"'
assert '"  ""line1\\n\\nline2"' == '  line1\n\n  line2'
  
  + "  ""line1\n\nline2"
  -   line1
  - 
  -   line2
  - idea `indent-block` stopped at E3: dropping R2-invalid-1 (arbitration: ambiguous) would leave (R2, invalid) uncovered
  - idea `format-kv` stopped at D: no reference passes every public case: R1-normal-1: AssertionError: expected "'  k1: v1\\n  k2: v2'", got 'k1: v1\nk2: v2'
assert 'k1: v1\nk2: v2' == "'  k1: v1\\n  k2: v2'"
  
  - '  k1: v1\n  k2: v2'
  + k1: v1
  + k2: v2
- **a02** (E3): E3: dropping G-guard-2 (guard fails at the pin: AssertionError: message "'2023/10/27' does not match the formats '%Y-%m-%d', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S'." does not contain 'Invalid datetime forma) would drop more than 20% of 5 cases
  - idea `tuple-ctx-removal` stopped at C3: R1 values: cover every required kind for R1: missing ['boundary']
  - idea `file-close-on-existing` stopped at D: no reference passes every public case: R1-normal-1: TypeError: Command.__init__() missing 1 required positional argument: 'name'
  - idea `datetime-iso-only` stopped at E3: dropping G-guard-2 (guard fails at the pin: AssertionError: message "'2023/10/27' does not match the formats '%Y-%m-%d', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S'." does not contain 'Invalid datetime forma) would drop more than 20% of 5 cases
