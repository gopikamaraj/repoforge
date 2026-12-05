## 2026-11-26 03:36 UTC — 20261126T032520Z-generate-1fed44 a01: **REJECTED**

- Cell: feature / help-formatting / state / new-function / 2 rule(s)
- Distinct ideas passing the filters: 8 (candidates rejected by code: 0); tried: `indent-lines` (stopped at D), `indent-block` (stopped at E3), `format-kv` (stopped at D)
- Ended at: D — D: no reference passes every public case: R1-normal-1: AssertionError: expected "'  k1: v1\\n  k2: v2'", got 'k1: v1\nk2: v2'
assert 'k1: v1\nk2: v2' == "'  k1: v1\\n  k2: v2'"
  
  - '  k1: v1\n  k2: v2'
  + k1: v1
  + k2: v2
- Arbitrations: 7; gap fills: 0; wrong patches: 0 targeted caught, 0 mechanical killed
- Model calls: 97; wall time 11.0 min

## 2026-11-26 03:44 UTC — 20261126T032520Z-generate-1fed44 a02: **REJECTED**

- Cell: change / types / cross-command / changed-behaviour / 1 rule(s)
- Distinct ideas passing the filters: 7 (candidates rejected by code: 0); tried: `tuple-ctx-removal` (stopped at C3), `file-close-on-existing` (stopped at D), `datetime-iso-only` (stopped at E3)
- Ended at: E3 — E3: dropping G-guard-2 (guard fails at the pin: AssertionError: message "'2023/10/27' does not match the formats '%Y-%m-%d', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S'." does not contain 'Invalid datetime forma) would drop more than 20% of 5 cases
- Arbitrations: 1; gap fills: 0; wrong patches: 0 targeted caught, 0 mechanical killed
- Model calls: 71; wall time 8.0 min

