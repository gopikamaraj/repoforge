# Stage 7: the replay-verified extension protocol

**Result: 2 provisional extensions, `count_value` and `callable_default`.** Each passes its Hypothesis laws. Each motivating commit replays **encodable**. Each has one new task **ACCEPTED** through Harbor at 100% determinism and below the D7 threshold against every existing task. Confirmation is measured on B3 in Stage 8 (`08-b3.md`).

## The mechanism (P2-D13)
- **One core op, `extension` (`ext`, `param`, `args`).** The named package validates `args` against its own schema when the feature is built.
- **Registry:** `repoforge.ir.extensions` (`NAMES`). Each package sits in `src/repoforge/ir/extensions/<name>/`:
  - `schema.py`;
  - `semantics.py`;
  - `deriver.py`;
  - `mutants.py`;
  - `laws.py`;
  - `PROPOSAL.md`.
- **Click binding:** `src/repoforge/adapters/click_bindings/extensions/<name>.py`, which holds `units`, the renderer `PREAMBLE` and `default_literal`.
- **Core hooks.** Every hook defaults to "no change", so features without the op behave exactly as before. The core consumers that call them:
  - the interpreter (`raw`, `convert`);
  - the help oracle (`help_items`, `owns_default`/`default_text`);
  - the deriver (`samples`, `cli`, `derive`);
  - the plain feature (it keeps extension ops);
  - the mutants (`mutations`; `LIBRARY_RULES` args change on every op at once);
  - the instruction (`rule_line`);
  - the renderer and the declaration probe (`PREAMBLE`, `default_literal`);
  - `units_for`.
- **Guard test:** `tests/research/test_extensions.py` checks that every package has every part and that no file under `ir/extensions/` imports click.
- **Provenance:** human-authored. This session was the proposer and called no model.

## Choice (cap 4; 2 used)
The prompt asks for singletons of the new dev set, preferring capabilities whose message suggests they recur in other projects (prompts, filesystem predicates, callable defaults, count values).
- **Prompts** were already added as a catalogue op in Stage 5.
- **Count values (3d029e03)** and **callable defaults (28082793)** were taken. Both are IR-gap singletons.
- **Filesystem predicates (06b15883)** were not taken. Its diff also rewrites three error messages, and a third Harbor task did not fit the time box.

Disclosure: B3's messages were read in Stage 1 (scope marking). The choice follows the prompt's list, not B3's content.

## Acceptance evidence
| | `count_value` | `callable_default` |
|---|---|---|
| models | count options' value domain (IntRange(min=0) conversion, occurrence counts); help range item `x>=0` (shown / hidden / per-option keyword) | callable declared defaults: called value, the `pass_ctx` rule, help rendering of functions `(dynamic)` vs objects (`__str__`, the `help_object` rule) |
| laws (Hypothesis, `tests/research/test_extensions.py`) | occurrences → value (60 examples); default-map int/digit text → int, below the command line (60); range item iff the rule, before `required` (16 parametrised); both mutation operators observable | value with/without context per rule (80); command line and overrides win (40); help text per form and rule (60); mutation operators observable (3 fixtures) |
| law run | `tests/research`: 199 passed (the last run before the tasks) | same run |
| motivating commit | **3d029e03 encodable** (was Phase 1 not-yet, IR gap): faithful (C 40/40, P 2 fail), f2p 1/1, 0 regressions (`07/replay/3d029e03.json`) | **28082793 encodable** (was not attempted, IR gap): faithful (C 31/31, P 4 fail), f2p 1/1, 0 regressions (`07/replay/28082793.json`) |
| new task | `count-range`: `click.Option(show_count_range=True)` shows `x>=0` for a count option | `default-context`: a callable default that accepts exactly one positional parameter is called with the context |
| Harbor (`repoforge task validate`, Harbor 0.25.0) | **ACCEPTED**: oracle 1, nop 0, 2 wrong 0, repeat 1; regression 2434/0 | **ACCEPTED**: oracle 1, nop 0, 2 wrong 0, repeat 1; regression 2434/0 |
| determinism | 100% (2 holes, both deterministic; 1 try) | 100% (1 hole, deterministic; 1 try) |
| feature tests | 70 behaviour + 1 guard | 40 behaviour + 27 guard |
| spec mutants | 4 generated: 2 killed (`flip-range-help`, `drop-keyword-effect`), 2 no binding (native help extras); 0 survived | 5 generated: 2 killed (`alter-pass-ctx` → one-param-functions, → any-param), 3 no binding (flip-precedence without a keyword); 0 survived |
| D7 (function level, `07/overlap.json`) | {Option.__init__, Option.get_help_extra}; max 0.333 (env-presence) | {Option.get_default}; max 0.0 |
| D7 (changed-line level, P2-D14, `09/d7.json`) | max 0.25 (env-presence) | 0.0 against every task |
| novelty (`07/novelty.txt`) | `show_count_range` exists neither at the pin nor upstream | upstream `main` still calls callable defaults with no arguments (same two sites as the pin) |
| status | **provisional** | **provisional** |

Pipeline records, reference patches, instructions, mutant runs and the build/validate transcripts are in `07/tasks/<id>/`. Contracts are in `contracts/research-ir/<id>/` and task packages in `tasks/research-ir/click-<id>/`, all generated with no hand edits, so `MANUAL_EDITS.md` needs no entry. Docker etiquette: no foreign containers at any check (`07/tasks/docker-waits.log`). One Harbor job ran at a time.

## Attempts
Both tasks were ACCEPTED on the first pipeline run. Two causes were fixed beforehand, both in the generators or bindings, never in the evidence:
1. **The declaration probe** did not include the extension's helper preamble, so the 28082793 spec first came out faithful-only with `NameError: _CallableDefault0`.
2. **A library-wide rule was bound once per op**, so the count reference first did not render: `AnchorError` on the second unit. Both bindings now bind once, for the first op, and refuse ops that disagree. For the same reason, `LIBRARY_RULES` mutations change every op together. The first law run caught this: a per-op flip was equivalent.

## Recurrence, before B3
The era-stress commit **1ac1fb35** (2018) is "Better handling of help text for dynamic default option values". It is the commit that introduced `(dynamic)` for function defaults, the same capability as `callable_default`. It is opened (dev) and can only count as message-level evidence. It was not replayed: its parent shows the function's repr, a state the binding has no template for, and it needs the pre-2.0 renderer (B2's P2-D12 note on 81930b58).
