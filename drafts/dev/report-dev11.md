# Factory generate report (2026-11-25 01:42 UTC)

Run `20261125T013840Z-generate-8ec925`, chain `ollama`, seed 0, target 4 accepted in at most 4 attempts.

**0 of 4 attempts ACCEPTED** (acceptance rate 0%). Total wall time 3.7 min; paid model cost $0.0000.

Every verdict below is the unchanged Step 2 validator's (Harbor oracle, nop, drafted wrong patches, oracle repeat). Models only drafted.

| Attempt | Planned cell (type / area / rule kind / surface / rules) | Task | Verdict | Stage | Repairs | Weak-test feedback | Wrong caught / drafted | Calls (ok / all) | Backend | Cost | Draft min | Local min | Build min | Validate min | Total min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| a01 | feature / decorators / state / new-function / 2 | `stateful-execution-guard` | **REJECTED** | local | implement 1, tests 1 | - | 0 / 0 | 5 / 5 | ollama | $0.0000 | 0.4 | 0.2 | 0.0 | 0.0 | 0.7 |
| a02 | change / termui / output-format / new-parameter / 1 | `termui-secho-strip-ansi` | **REJECTED** | local | tests 1 | - | 0 / 0 | 4 / 4 | ollama | $0.0000 | 0.2 | 0.1 | 0.0 | 0.0 | 0.4 |
| a03 | change / shell-completion / cross-parameter / new-parameter / 1 | `shell-completion-filtering` | **REJECTED** | local | implement 1, tests 1 | R1, R1, R1 | 0 / 3 | 7 / 7 | ollama | $0.0000 | 0.6 | 0.6 | 0.0 | 0.0 | 1.2 |
| a04 | feature / testing / parsing / new-function / 2 | `cli-runner-arg-parsing-mode` | **BUILT** | build | adversary 1, implement 1, tests 1 | - | 3 / 3 | 7 / 7 | ollama | $0.0000 | 0.5 | 0.3 | 0.5 | 0.0 | 1.3 |

## Totals

- Acceptance: 0/4.
- Cost per accepted task: n/a (none accepted) (paid spend $0.0000 in total; Ollama calls cost $0).
- Minutes per accepted task: n/a (3.7 min spent)
- Fallback calls: 0.

### Per backend

| Backend | Attempts drafted | Accepted | Calls ok / all | Tokens in / out | Cost | Call minutes |
|---|---|---|---|---|---|---|
| ollama | 4 | 0 | 23 / 23 | 61637 / 24026 | $0.0000 | 1.8 |

## Reasons

- **a01** (local): local: reference fails its own tests after repairs: test_ensure_state_with_arguments, test_ensure_state_with_context_access
- **a02** (local): local: guard tests must pass on the unchanged repository but fail there: ['test_secho_default_behavior_no_strip']
test_secho_default_behavior_no_strip: FAILED (ASSERTION): AssertionError: assert '\x1b[31mhello\x1b[0m' in 'hello\n'
test_secho_strip_ansi_empty_string: FAILED (MISSING_API): TypeError: style() got an unexpected keyword argument 'strip_ansi'
test_secho_strip_ansi_with_bold: FAILED (MISSING_API): TypeError: style() got an unexpected keyword argument 'strip_ansi'
test_secho_strip_ansi_with_color_true: FAILED (MISSING_API): TypeError: style() got an unexpected keyword argument 'strip_
- **a03** (local): local: on the unchanged repository (feature missing) these tests fail with an error that is neither an assertion nor a missing name/keyword (they should fail cleanly): test_shell_complete_filters_items_correctly: UnboundLocalError: cannot access local variable 'click' where it is not associated with a value; test_shell_complete_suppress_help_only: UnboundLocalError: cannot access local variable 'click' where it is not associated with a value; test_shell_complete_filter_only: UnboundLocalError: cannot access local variable 'click' where it is not associated with a value
- **a04** (build): 

## Where things are

- a01: drafts `drafts/dev/20261125T013840Z-generate-8ec925/a01`, contract `-`, package `-`, validation `-`
- a02: drafts `drafts/dev/20261125T013840Z-generate-8ec925/a02`, contract `-`, package `-`, validation `-`
- a03: drafts `drafts/dev/20261125T013840Z-generate-8ec925/a03`, contract `-`, package `-`, validation `-`
- a04: drafts `drafts/dev/20261125T013840Z-generate-8ec925/a04`, contract `drafts/dev/20261125T013840Z-generate-8ec925/a04/contract`, package `drafts/dev/20261125T013840Z-generate-8ec925/a04/package`, validation `-`
