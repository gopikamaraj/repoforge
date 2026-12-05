# Factory generate report (2026-11-25 01:33 UTC)

Run `20261125T012955Z-generate-236668`, chain `ollama`, seed 0, target 4 accepted in at most 4 attempts.

**0 of 4 attempts ACCEPTED** (acceptance rate 0%). Total wall time 3.4 min; paid model cost $0.0000.

Every verdict below is the unchanged Step 2 validator's (Harbor oracle, nop, drafted wrong patches, oracle repeat). Models only drafted.

| Attempt | Planned cell (type / area / rule kind / surface / rules) | Task | Verdict | Stage | Repairs | Weak-test feedback | Wrong caught / drafted | Calls (ok / all) | Backend | Cost | Draft min | Local min | Build min | Validate min | Total min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| a01 | feature / decorators / state / new-function / 2 | `stateful-execution-guard` | **REJECTED** | local | implement 1, tests 1 | R2 | 0 / 3 | 7 / 7 | ollama | $0.0000 | 0.4 | 0.6 | 0.0 | 0.0 | 1.1 |
| a02 | change / termui / output-format / new-parameter / 1 | `termui-secho-plain-mode` | **REJECTED** | local | implement 1, tests 1 | - | 0 / 0 | 5 / 5 | ollama | $0.0000 | 0.2 | 0.2 | 0.0 | 0.0 | 0.4 |
| a03 | change / shell-completion / cross-parameter / new-parameter / 1 | `shell-completion-filtering` | **REJECTED** | implement | 0 | - | 0 / 0 | 2 / 4 | ollama | $0.0000 | 0.2 | 0.0 | 0.0 | 0.0 | 1.4 |
| a04 | feature / testing / parsing / new-function / 2 | `cli-runner-arg-parsing-mode` | **REJECTED** | tests | implement 1, tests 1 | - | 0 / 0 | 5 / 5 | ollama | $0.0000 | 0.3 | 0.1 | 0.0 | 0.0 | 0.4 |

## Totals

- Acceptance: 0/4.
- Cost per accepted task: n/a (none accepted) (paid spend $0.0000 in total; Ollama calls cost $0).
- Minutes per accepted task: n/a (3.4 min spent)
- Fallback calls: 0.

### Per backend

| Backend | Attempts drafted | Accepted | Calls ok / all | Tokens in / out | Cost | Call minutes |
|---|---|---|---|---|---|---|
| ollama | 4 | 0 | 19 / 21 | 56300 / 41447 | $0.0000 | 2.4 |

## Reasons

- **a01** (local): local: reference fails its own tests after repairs: test_ensure_state_returns_callback_return_value, test_ensure_state_with_complex_context
  - a01 disputed tests removed (the independent reference failed them after both repairs): test_ensure_state_returns_callback_value_via_invoke
- **a02** (local): local: guard tests must pass on the unchanged repository but fail there: ['test_secho_default_behavior_no_plain_text']
test_secho_default_behavior_no_plain_text: FAILED (MISSING_API): TypeError: style() got an unexpected keyword argument 'stream'
test_secho_plain_text_equivalence_to_echo: FAILED (MISSING_API): TypeError: style() got an unexpected keyword argument 'plain_text'
test_secho_plain_text_true_empty_message: FAILED (MISSING_API): TypeError: style() got an unexpected keyword argument 'plain_text'
test_secho_plain_text_true_only_plain_text_arg: FAILED (MISSING_API): TypeError: style() g
- **a03** (implement): implement: DRAFTING_FAILED: Every backend in the chain failed for this call {'role': 'implement', 'attempt': 'a03', 'failures': ['ollama try 1: output failed schema validation', 'ollama try 2: output failed schema validation']}
- **a04** (tests): tests: the test module does not parse: expected an indented block after function definition on line 70 at line 76

## Where things are

- a01: drafts `drafts/dev/20261125T012955Z-generate-236668/a01`, contract `-`, package `-`, validation `-`
- a02: drafts `drafts/dev/20261125T012955Z-generate-236668/a02`, contract `-`, package `-`, validation `-`
- a03: drafts `drafts/dev/20261125T012955Z-generate-236668/a03`, contract `-`, package `-`, validation `-`
- a04: drafts `drafts/dev/20261125T012955Z-generate-236668/a04`, contract `-`, package `-`, validation `-`
