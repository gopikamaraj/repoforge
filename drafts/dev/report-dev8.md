# Factory generate report (2026-11-25 01:29 UTC)

Run `20261125T012551Z-generate-accd55`, chain `ollama`, seed 0, target 4 accepted in at most 4 attempts.

**0 of 4 attempts ACCEPTED** (acceptance rate 0%). Total wall time 3.3 min; paid model cost $0.0000.

Every verdict below is the unchanged Step 2 validator's (Harbor oracle, nop, drafted wrong patches, oracle repeat). Models only drafted.

| Attempt | Planned cell (type / area / rule kind / surface / rules) | Task | Verdict | Stage | Repairs | Weak-test feedback | Wrong caught / drafted | Calls (ok / all) | Backend | Cost | Draft min | Local min | Build min | Validate min | Total min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| a01 | feature / decorators / state / new-function / 2 | `stateful-execution-guard` | **REJECTED** | adversary | implement 1, tests 1 | R1, R2 | 1 / 3 | 7 / 7 | ollama | $0.0000 | 0.3 | 0.5 | 0.0 | 0.0 | 1.0 |
| a02 | change / termui / output-format / new-parameter / 1 | `termui-secho-plain-mode` | **REJECTED** | local | implement 1, tests 1 | - | 0 / 0 | 5 / 5 | ollama | $0.0000 | 0.2 | 0.2 | 0.0 | 0.0 | 0.5 |
| a03 | change / shell-completion / cross-parameter / new-parameter / 1 | `shell-completion-filtering` | **REJECTED** | tests | tests 1 | - | 0 / 0 | 3 / 3 | ollama | $0.0000 | 0.1 | 0.0 | 0.0 | 0.0 | 0.2 |
| a04 | feature / testing / parsing / new-function / 2 | `cli-runner-arg-parsing-mode` | **REJECTED** | build | implement 1, tests 1 | R2 | 2 / 3 | 7 / 7 | ollama | $0.0000 | 0.4 | 0.4 | 0.6 | 0.0 | 1.6 |

## Totals

- Acceptance: 0/4.
- Cost per accepted task: n/a (none accepted) (paid spend $0.0000 in total; Ollama calls cost $0).
- Minutes per accepted task: n/a (3.3 min spent)
- Fallback calls: 0.

### Per backend

| Backend | Attempts drafted | Accepted | Calls ok / all | Tokens in / out | Cost | Call minutes |
|---|---|---|---|---|---|---|
| ollama | 4 | 0 | 22 / 22 | 55892 / 20506 | $0.0000 | 1.4 |

## Reasons

- **a01** (adversary): adversary: only 1 drafted wrong patch(es) are caught by the tests (need 2); dropped: ['w1-wrong1 (R1): passes every feature test', 'w2-wrong2 (R2): passes every feature test']
  - a01 wrong patches dropped: w1-wrong1 (R1): passes every feature test; w2-wrong2 (R2): passes every feature test
  - a01 disputed tests removed (the independent reference failed them after both repairs): test_ensure_state_raises_click_exception_not_runtime_error, test_ensure_state_returns_callback_return_value
- **a02** (local): local: guard tests must pass on the unchanged repository but fail there: ['test_secho_default_behavior_no_plain_text', 'test_secho_plain_text_false_is_default']
test_secho_default_behavior_no_plain_text: FAILED (ASSERTION): AssertionError: assert '\x1b' in 'hello\n'
 +  where 'hello\n' = CaptureResult(out='hello\n', err='').out
test_secho_plain_text_false_is_default: FAILED (MISSING_API): TypeError: style() got an unexpected keyword argument 'plain_text'
test_secho_plain_text_true_empty_string: FAILED (MISSING_API): TypeError: style() got an unexpected keyword argument 'plain_text'
test_secho_
- **a03** (tests): tests: duplicate function names: ['rule']
- **a04** (build): build: PACKAGE_BUILD_FAILED: The reference patch breaks baseline-passing tests {"tests": ["tests.test_basic::test_float_option[--f=23.5-F:[23.5]]", "tests.test_basic::test_float_option[--f=x-Error: Invalid value for '--f': 'x' is not a valid float.]", "tests.test_commands::test_unknown_command", "tests.test_formatting::test_formatting_custom_type_metavar", "tests.test_testing::test_args[--foo \"one two\"-one two\\n]", "tests.test_testing::test_args[-bar\\n]"], "logs": "<HOME>\\Desktop\\AIML\\Hackathons\\Innodata\\repo-forge\\repoforge-data\\builds\\click-cli-runner-arg-parsing
  - a04 wrong patches dropped: w2-wrong2: fails only by crashing, not by an assertion; w3-wrong3 (R2): passes every feature test

## Where things are

- a01: drafts `drafts/dev/20261125T012551Z-generate-accd55/a01`, contract `-`, package `-`, validation `-`
- a02: drafts `drafts/dev/20261125T012551Z-generate-accd55/a02`, contract `-`, package `-`, validation `-`
- a03: drafts `drafts/dev/20261125T012551Z-generate-accd55/a03`, contract `-`, package `-`, validation `-`
- a04: drafts `drafts/dev/20261125T012551Z-generate-accd55/a04`, contract `drafts/dev/20261125T012551Z-generate-accd55/a04/contract`, package `-`, validation `-`
