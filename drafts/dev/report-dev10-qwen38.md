# Factory generate report (2026-11-25 01:37 UTC)

Run `20261125T013344Z-generate-dc4962`, chain `ollama`, seed 0, target 4 accepted in at most 4 attempts.

**0 of 4 attempts ACCEPTED** (acceptance rate 0%). Total wall time 3.9 min; paid model cost $0.0000.

Every verdict below is the unchanged Step 2 validator's (Harbor oracle, nop, drafted wrong patches, oracle repeat). Models only drafted.

| Attempt | Planned cell (type / area / rule kind / surface / rules) | Task | Verdict | Stage | Repairs | Weak-test feedback | Wrong caught / drafted | Calls (ok / all) | Backend | Cost | Draft min | Local min | Build min | Validate min | Total min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| a01 | feature / decorators / state / new-function / 2 | `pass-ctx-attr` | **REJECTED** | local | tests 1 | - | 0 / 0 | 4 / 4 | ollama | $0.0000 | 0.5 | 0.1 | 0.0 | 0.0 | 0.7 |
| a02 | change / termui / output-format / new-parameter / 1 | `prompt-echo-prefix` | **REJECTED** | tests | 0 | - | 0 / 0 | 1 / 3 | ollama | $0.0000 | 0.1 | 0.0 | 0.0 | 0.0 | 2.0 |
| a03 | change / shell-completion / cross-parameter / new-parameter / 1 | `shell-completion-quiet` | **REJECTED** | local | tests 1 | - | 0 / 0 | 4 / 4 | ollama | $0.0000 | 0.4 | 0.1 | 0.0 | 0.0 | 0.7 |
| a04 | feature / testing / parsing / new-function / 2 | `result-stderr-only` | **REJECTED** | local | tests 1 | - | 0 / 0 | 4 / 4 | ollama | $0.0000 | 0.2 | 0.1 | 0.0 | 0.0 | 0.5 |

## Totals

- Acceptance: 0/4.
- Cost per accepted task: n/a (none accepted) (paid spend $0.0000 in total; Ollama calls cost $0).
- Minutes per accepted task: n/a (3.9 min spent)
- Fallback calls: 0.

### Per backend

| Backend | Attempts drafted | Accepted | Calls ok / all | Tokens in / out | Cost | Call minutes |
|---|---|---|---|---|---|---|
| ollama | 4 | 0 | 13 / 15 | 33077 / 36808 | $0.0000 | 3.5 |

## Reasons

- **a01** (local): local: the test module fails to collect or run: collection failure
- **a02** (tests): tests: DRAFTING_FAILED: Every backend in the chain failed for this call {'role': 'tests', 'attempt': 'a02', 'failures': ['ollama try 1: output failed schema validation', 'ollama try 2: output failed schema validation']}
- **a03** (local): local: the test module fails to collect or run: collection failure; collection failure
- **a04** (local): local: on the unchanged repository (feature missing) these tests fail with an error that is neither an assertion nor a missing name/keyword (they should fail cleanly): test_stderr_only_interacts_with_stderr_method: TypeError: 'str' object is not callable; test_stderr_only_interacts_with_stderr_method_consistency: TypeError: 'str' object is not callable; test_stderr_only_interacts_with_stderr_method_order: TypeError: 'str' object is not callable

## Where things are

- a01: drafts `drafts/dev/20261125T013344Z-generate-dc4962/a01`, contract `-`, package `-`, validation `-`
- a02: drafts `drafts/dev/20261125T013344Z-generate-dc4962/a02`, contract `-`, package `-`, validation `-`
- a03: drafts `drafts/dev/20261125T013344Z-generate-dc4962/a03`, contract `-`, package `-`, validation `-`
- a04: drafts `drafts/dev/20261125T013344Z-generate-dc4962/a04`, contract `-`, package `-`, validation `-`
