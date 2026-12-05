# Factory generate report (2026-11-25 01:22 UTC)

Run `20261125T012143Z-generate-fde733`, chain `ollama`, seed 0, target 1 accepted in at most 1 attempts.

**0 of 1 attempts ACCEPTED** (acceptance rate 0%). Total wall time 0.4 min; paid model cost $0.0000.

Every verdict below is the unchanged Step 2 validator's (Harbor oracle, nop, drafted wrong patches, oracle repeat). Models only drafted.

| Attempt | Planned cell (type / area / rule kind / surface / rules) | Task | Verdict | Stage | Repairs | Weak-test feedback | Wrong caught / drafted | Calls (ok / all) | Backend | Cost | Draft min | Local min | Build min | Validate min | Total min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| a01 | feature / decorators / state / new-function / 2 | `stateful-execution-guard` | **REJECTED** | local | implement 1, tests 1 | - | 0 / 0 | 5 / 5 | ollama | $0.0000 | 0.2 | 0.1 | 0.0 | 0.0 | 0.4 |

## Totals

- Acceptance: 0/1.
- Cost per accepted task: n/a (none accepted) (paid spend $0.0000 in total; Ollama calls cost $0).
- Minutes per accepted task: n/a (0.4 min spent)
- Fallback calls: 0.

### Per backend

| Backend | Attempts drafted | Accepted | Calls ok / all | Tokens in / out | Cost | Call minutes |
|---|---|---|---|---|---|---|
| ollama | 1 | 0 | 5 / 5 | 21137 / 3768 | $0.0000 | 0.3 |

## Reasons

- **a01** (local): local: reference fails its own tests after repairs: test_ensure_state_returns_command_return_value
  - a01 exports added by code: from .decorators import ensure_state as ensure_state

## Where things are

- a01: drafts `drafts/dev/20261125T012143Z-generate-fde733/a01`, contract `-`, package `-`, validation `-`
