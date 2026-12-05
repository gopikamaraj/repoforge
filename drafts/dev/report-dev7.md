# Factory generate report (2026-11-25 01:23 UTC)

Run `20261125T012222Z-generate-989181`, chain `ollama`, seed 0, target 4 accepted in at most 4 attempts.

**0 of 4 attempts ACCEPTED** (acceptance rate 0%). Total wall time 1.3 min; paid model cost $0.0000.

Every verdict below is the unchanged Step 2 validator's (Harbor oracle, nop, drafted wrong patches, oracle repeat). Models only drafted.

| Attempt | Planned cell (type / area / rule kind / surface / rules) | Task | Verdict | Stage | Repairs | Weak-test feedback | Wrong caught / drafted | Calls (ok / all) | Backend | Cost | Draft min | Local min | Build min | Validate min | Total min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| a01 | feature / decorators / state / new-function / 2 | `stateful-execution-guard` | **REJECTED** | adversary | adversary 1, implement 1, tests 1 | - | 0 / 0 | 7 / 7 | ollama | $0.0000 | 0.3 | 0.2 | 0.0 | 0.0 | 0.6 |
| a02 | change / termui / output-format / new-parameter / 1 | `termui-secho-strip-ansi` | **REJECTED** | tests | implement 1, tests 1 | - | 0 / 0 | 5 / 5 | ollama | $0.0000 | 0.2 | 0.1 | 0.0 | 0.0 | 0.3 |
| a03 | change / shell-completion / cross-parameter / new-parameter / 1 | `shell-completion-filtering` | **REJECTED** | implement | implement 1 | - | 0 / 0 | 4 / 4 | ollama | $0.0000 | 0.2 | 0.0 | 0.0 | 0.0 | 0.3 |
| a04 | feature / testing / parsing / new-function / 2 | `-` | **REJECTED** | spec | spec 1 | - | 0 / 0 | 2 / 2 | ollama | $0.0000 | 0.0 | 0.0 | 0.0 | 0.0 | 0.1 |

## Totals

- Acceptance: 0/4.
- Cost per accepted task: n/a (none accepted) (paid spend $0.0000 in total; Ollama calls cost $0).
- Minutes per accepted task: n/a (1.3 min spent)
- Fallback calls: 0.

### Per backend

| Backend | Attempts drafted | Accepted | Calls ok / all | Tokens in / out | Cost | Call minutes |
|---|---|---|---|---|---|---|
| ollama | 4 | 0 | 18 / 18 | 48653 / 14250 | $0.0000 | 1.0 |

## Reasons

- **a01** (adversary): adversary: only 0 drafted wrong patch(es) are caught by the tests (need 2); dropped: ["wrong patch wrong1: edit 1 (replace_text src/click/decorators.py): 'old' is required", "wrong patch wrong2: edit 1 (replace_text src/click/decorators.py): 'old' is required", "wrong patch wrong3: edit 1 (replace_text src/click/decorators.py): 'old' is required"]
  - a01 wrong patches dropped: wrong patch wrong1: edit 1 (replace_text src/click/decorators.py): 'old' is required; wrong patch wrong2: edit 1 (replace_text src/click/decorators.py): 'old' is required; wrong patch wrong3: edit 1 (replace_text src/click/decorators.py): 'old' is required
  - a01 disputed tests removed (the independent reference failed them after both repairs): test_ensure_state_raises_exception_type
  - a01 exports added by code: from .decorators import ensure_state as ensure_state
- **a02** (tests): tests: import from 'harness' is not allowed
- **a03** (implement): implement: edits do not apply: edit 1 (replace_symbol src/click/shell_completion.py shell_complete): result does not compile: from __future__ imports must occur at the beginning of the file at line 19: 
- **a04** (spec): spec: click.testing.CliRunner.invoke(parsing_mode=): not one of the forms 'click.Name', 'click.Class.member', 'click.Callable(param=)'

## Where things are

- a01: drafts `drafts/dev/20261125T012222Z-generate-989181/a01`, contract `-`, package `-`, validation `-`
- a02: drafts `drafts/dev/20261125T012222Z-generate-989181/a02`, contract `-`, package `-`, validation `-`
- a03: drafts `drafts/dev/20261125T012222Z-generate-989181/a03`, contract `-`, package `-`, validation `-`
- a04: drafts `drafts/dev/20261125T012222Z-generate-989181/a04`, contract `-`, package `-`, validation `-`
