# Factory generate report (2026-11-25 01:19 UTC)

Run `20261125T011903Z-generate-c862cb`, chain `ollama`, seed 0, target 1 accepted in at most 1 attempts.

**0 of 1 attempts ACCEPTED** (acceptance rate 0%). Total wall time 0.5 min; paid model cost $0.0000.

Every verdict below is the unchanged Step 2 validator's (Harbor oracle, nop, drafted wrong patches, oracle repeat). Models only drafted.

| Attempt | Planned cell (type / area / rule kind / surface / rules) | Task | Verdict | Stage | Repairs | Weak-test feedback | Wrong caught / drafted | Calls (ok / all) | Backend | Cost | Draft min | Local min | Build min | Validate min | Total min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| a01 | feature / decorators / state / new-function / 2 | `stateful-execution-guard` | **REJECTED** | local | implement 1, tests 1 | - | 0 / 0 | 5 / 5 | ollama | $0.0000 | 0.2 | 0.1 | 0.0 | 0.0 | 0.5 |

## Totals

- Acceptance: 0/1.
- Cost per accepted task: n/a (none accepted) (paid spend $0.0000 in total; Ollama calls cost $0).
- Minutes per accepted task: n/a (0.5 min spent)
- Fallback calls: 0.

### Per backend

| Backend | Attempts drafted | Accepted | Calls ok / all | Tokens in / out | Cost | Call minutes |
|---|---|---|---|---|---|---|
| ollama | 1 | 0 | 5 / 5 | 21501 / 4101 | $0.0000 | 0.3 |

## Reasons

- **a01** (local): local: reference fails its own tests after repairs: test_ensure_state_allows_execution_with_args_when_predicate_is_true, test_ensure_state_executes_command_when_predicate_is_true, test_ensure_state_executes_command_when_predicate_returns_truthy, test_ensure_state_prevents_execution_even_if_command_has_args, test_ensure_state_raises_click_exception_when_predicate_is_false, test_ensure_state_raises_click_exception_when_predicate_returns_none, test_ensure_state_returns_command_return_value, test_ensure_state_with_complex_predicate

## Where things are

- a01: drafts `drafts/dev/20261125T011903Z-generate-c862cb/a01`, contract `-`, package `-`, validation `-`
