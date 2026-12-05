# Stage 5: in-family work from the new dev set

The dev set is now Phase 1's 44 plus B1's 6 (opened in Stage 3). Each non-encodable commit at the start of Stage 5, with its blocker:

| commit | blocker (class) | Stage 5 action | result |
|---|---|---|---|
| 985ca165 (B1) show help text with invalid default | binding gap (2 sites) | two-site template `help:lenient-default` (Parameter.get_default tolerates a failed cast under resilient parsing; the help record reads the default resiliently). Edits now resolve an overloaded method to its implementation (the last definition) | **encodable** |
| 684b3f5b Add help parameter to arguments | binding gap | three-anchor template `argument:help` (keyword, stored help, Argument.get_help_record) | still **faithful-only**: 16 of 17 upstream f2p fail. They also check the deprecation label on argument help, `to_info_dict` and a new "Positional arguments" help-page section in `Command` (4+ anchors, page layout outside the oracle, P1-D10) |
| 405a5481 Move common `help` argument to `Parameter` | – | not a gap: its observable change is `to_info_dict` on custom `Parameter` subclasses, outside the fixture model | not counted |
| 94cc293e (B1) default=tuple with multiple=True | binding gap (type inference from a default, `types.convert_type`) | none: one commit, needs a type-inference template | faithful-only |
| d314f45b (B1) non-flag option without value | binding gap (> 3 anchors: parser mechanism) | none | faithful-only |
| 9caedb92 envvar/default/flag_value reconciliation | binding gap (about 6 sites) | none | faithful-only |
| 1c20dc6e defer UNSET normalisation | spec error + merge-policy library entry | none: the policy unblocks 1 commit (stopping rule) | not-yet |
| c53d3732 / 1a4d8c1b | spec error + IR gap (envvar list; metavar from choice types) | none: each library entry unblocks 1 commit (stopping rule) | not-yet |
| 3d029e03 count help | IR gap (count value domain), 1 commit | none (Stage 7 candidate) | not-yet |
| b64ea071 absence vs value of absence | whole-suite rewrite (903 f2p) | none | faithful-only |

## Missing ops that now clear the stopping rule (ordered by dev commits unblocked)

| op family | dev commits | decision |
|---|---|---|
| **prompts** | a6e0d293, 607316f9 (2) | **added**: `prompt` op (catalogue P2-11) |
| callable values | 28082793 (a callable default's own `__str__` in help), 546f2851 (class-valued `flag_value` with `UNPROCESSED` not instantiated) | **not added**: the two need different capabilities (help rendering of a callable default; object-valued flags and their reprs), so one library entry unblocks one commit. 28082793 is a Stage 7 candidate |
| filesystem predicates | 06b15883 (1; f40631ba is behaviour-preserving) | not added (Stage 7 candidate) |
| nargs | 3d3ea9c6 (B1) (1) | not added |
| declarations over option strings / command-level | e389b5ee (B1), ffebd597: different checks (a name without dashes; two options with one name) | not added |
| ctx.invoke, introspection, type inference, eager callback output | 1 each | not added |

### The prompt model (`PromptOp`, interpreter `_prompt`, `prompt_text`)
- A parameter with `prompt` in its attributes asks for its value when the command line and the environment give none. An empty answer takes the default, and the source is `PROMPT`. The answers are `Invocation.input`, and each prompt line (prompt plus the echoed answer) is part of the expected output.
- The prompt line is `<text>[ (<choices>)][ [<default>]]: `.
- Two era rules came from failing laws:
  - `prompt_show_default`: `always` before 8.2.0 (Option.show_default is ignored), `bool` from 8.2.0, `string` from 8.3.3;
  - `prompt_config`: before 8.3.0 a `default_map` value **skips** the prompt; from 8.3.0 it is the prompt's **offered default**.
- Law `specs/click/era-probe/era-prompt.ir.yaml`: **56/56 at 15 releases** (7.1.2 to 8.5.1). Rounds 1–2 are kept in `05/era-prompt-r1`, `-r2`. Round 1 also found two deriver bugs: an invalid typed answer for a `Choice`, and sample values that ignored a `Choice` type without a `one_of` op. Round 2 found the `default_map` rule.
- Bindings (`prompt_units`): `prompt:show-default-bool` (1 site: the `prompt(...)` call in `Option.prompt_for_value` gains `show_default` for bool settings) and `prompt:show-default-string` (2 sites: the test widens to `is not None`; `termui._build_prompt` shows a string as `(<string>)`). `termui.py` is now in the compile file set.

## Replays (`05/replay/`, `05/replay-all/`; logs alongside)

| commit | verdict |
|---|---|
| 985ca165 | **encodable** |
| a6e0d293 Hide default value when show_default is False (prompt) | **encodable** |
| 607316f9 Support show_default string in prompts | **encodable** |
| 684b3f5b | faithful-only (`fail-to-pass-tests-fail`, see above) |

**Whole dev set after Stage 5** (`05/replay-all.log`, every spec replayed on the Stage 5 code): **25 encodable** of 34 replayed specs, and no previously encodable commit regressed. Over the dev set (Phase 1's 44 + B1's 6 = 50 commits, 4 behaviour-preserving), that is **25/46 = 54%** encodable, against 14/26 (Phase 1 dev) and 1/14 (Phase 1 held-out) at the end of Phase 1.

## Stopping on an op family (Stage 5.3)
B1 (Stage 3) did not move held-out coverage through any op family: its three in-family commits were all binding gaps. No op family was extended because of B1; Stage 5's bindings (985ca165) target B1's binding gaps.
