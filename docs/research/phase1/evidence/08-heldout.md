# Stage 8: held-out replay

## Protocol (as run)
1. **Specs written before the freeze, from the message and CHANGES entry only.** `scripts/research/p1_heldout_read.py` printed each held-out commit's message and CHANGES hunk into `08/read/<sha>.txt`. Nothing else of the commit was read: no diff, no tests. From those records, `scripts/research/p1_specs_heldout.py` wrote 9 specs (`specs/click/heldout/`). Five commits got no spec; the reasons, written at the same time, are in `specs/click/heldout/NOT_WRITTEN.json`. These were committed in a6e89e8, before the freeze.
2. **Freeze.** The catalogue, interpreter and bindings were frozen at **079af8b** (`08/FROZEN`). The regression at the freeze is in `10-regression/README.md`: 172/172, synthesis 27/27 and 27/29, 0 no-binding mutants.
3. **Replay on the frozen code.** The run's output is `08/heldout-replays.log`, and the records are `replay/<sha>.json`. The verdicts were committed in **094b9b3** before any held-out diff or test was opened.
4. **Then classification.** Only after step 3 were the diffs opened (`git show <sha> -- src/`), together with the failing spec tests at C, to classify each non-encodable commit.

The held-out rule (no held-out diff or test opened before Stage 8) was kept for the whole phase.

## Result
**Held-out encodable: 1/14 = 7.1%** (target ≥ 60%: **missed**). Faithful-or-better: 3/14. None of the 14 is behaviour-preserving, so the denominator is 14.

| commit | subject | verdict | class | evidence |
|---|---|---|---|---|
| `bb7be1f6` | Revert "Use `default=True` as a sentinel for non-boolean flags" | **encodable** | – | spec faithful (C 30/30, P 13 failed); compiled patch, 0 regressions |
| `06847da9` | Support legacy case of default aligning to flag_value for flag whose default=True | faithful-only | **binding gap** | spec faithful (C 33/33, P 26 failed). The `activate` sentinel binding rewrites click's `value is True and self.is_flag` test, but that test does not exist at this parent: the commit adds the alignment in `Option.__init__` instead |
| `8967b81b` | don't show empty multiple=True default | faithful-only | **binding gap** | spec faithful (C 38/38, P 4 failed). The help binding refused the spec's show_default setting order (the same one-site limitation as dev 144f3701). The commit itself is a one-line `if default_string:` guard, which no template covers |
| `2cc7244b` | show_default doesn't show False default for single boolean flag | not-yet | **spec error** (+ binding gap) | 12 spec tests fail at C: `color=False` vs `True`. The parent is click 8.0, where a flag without `flag_value` activates to `not default`; the spec used the pin's rule (`unset_flag_value: true`). The help part also hits the show_default-precedence binding gap |
| `1a4d8c1b` | Fix metavar for Choice options when show_choices=False | not-yet | **spec error** (+ IR gap) | the spec expected `[apple|pear]`; C gives `[TEXT]` (the commit renders the choices' type names when show_choices=False). The message was misread. Even when read correctly, the help oracle has no "metavar from the choices' types" rendering (IR gap) |
| `c53d3732` | Fix `show_envvar` output for a sequence or an empty `envvar` | not-yet | **spec error** (+ IR gap) | 4 help tests fail at C: the spec omitted the `required` extra for a required option. The change itself (an error hint for a *sequence* of envvars, autoenv when the envvar is empty) needs `envvar` as a list, which `ParamSpec.envvar` (a string) cannot hold (IR gap) |
| `3d029e03` | count help doesn't show default range type | not-yet | **IR gap** | 18 spec tests fail at C with `'alpha' is not a valid integer range`: the case generator and interpreter treat a `count` option's default_map / default values as text. Count options' value domain is not modelled. The help change (no range for `count` with min 0) is in reach of `help_fragment` |
| `9caedb92` | Fix reconciliation of envvar with default, flag_value and type parameters for flag options | not-yet | **IR gap** | 18 spec tests fail at C. The commit's rule is `flag_value = default if default else True`, with the envvar read raw and reconciled later. `activate.unset_flag_value` has only `true` and `not_default` |
| `1c20dc6e` | Fix default handling to defer UNSET normalization | not-yet | **spec error** (+ binding gap) | 1 differential row fails at C (`level='high'` vs the spec's `False`: the spec's merge policy for the flag+option pair is wrong for that row). The compiled `merge` patch passes the upstream f2p (1/1), but 70 of P's own tests regress: the binding's arbitration rewrite is too broad at this parent |
| `607316f9` | Support show_default string in prompts | no spec | **IR gap** | prompts are not modelled (Stage 6 stretch not built) |
| `06b15883` | add an ability to check that a Path has an executable bit set | no spec | **IR gap** | no filesystem predicates (P1-D9) |
| `28082793` | Allow a callable default to have its own string representation | no spec | **IR gap** | the value domain has no callable objects |
| `662a30e4` | invoke type casts default values | no spec | **IR gap** | there is no `ctx.invoke` path in the invocation model |
| `ffebd597` | clarify duplicate option name error | no spec | **IR gap** | a command-level declaration check (two options with one name). `declare_check` is per option, and the new message was not in the message or CHANGES |

## Failures by class (13 non-encodable)
| class | primary | commits |
|---|---|---|
| IR gap | 7 | 3d029e03, 9caedb92, 607316f9, 06b15883, 28082793, 662a30e4, ffebd597 |
| spec error | 4 | 2cc7244b, 1a4d8c1b, c53d3732, 1c20dc6e |
| binding gap | 2 | 06847da9, 8967b81b |

Secondary causes behind the spec errors: IR gaps in 1a4d8c1b and c53d3732, binding gaps in 2cc7244b and 1c20dc6e. Each of the four also hits an IR or binding gap, so correcting the specs alone would not make any of them encodable on the frozen catalogue (judged from the diffs; not re-run, because re-running after seeing the diffs would no longer be held-out).

## What it says
- **Dev coverage does not transfer.** Dev reached 14/26 (53.8%) because each catalogue change was driven by dev commits. On unseen commits from the same strata, the frozen catalogue made 1/14 encodable. The `activate` op covered the "default=True sentinel" revert, but not the other flag-activation semantics (9caedb92's rule) or the parent-era rule that 2cc7244b needed.
- **Spec authoring from a message alone is error-prone.** Four of the 9 written specs were wrong at C. The common causes were an era-dependent rule (activation in click 8.0) and a misread message (1a4d8c1b). The replay harness caught all four mechanically, and no wrong spec reached "encodable".
- **Bindings are the narrowest part.** Both faithful-only held-out commits failed on bindings (an anchor missing at an older parent, and a one-site template limitation), as did 2 of the 3 faithful-only dev commits.
