# Validation of `click-max-uses`: **ACCEPTED**

Validation id `20261129T050352Z-c8f4a7`, build `20261129T050253Z-76861a`, contract `cdd0aa20d66385cf`, total 848.1 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1 | behaviour 55/55 pass, guards 3/3 pass | 2434 / 0 | 1m 45s | 58.5 s | ok |
| nop | nop / none | 0 | behaviour 0/55 pass, guards 3/3 pass | 2434 / 0 | 1m 30s | 61.4 s | ok |
| wrong-m1-flip-precedence-tag-src | oracle / m1-flip-precedence-tag-src | 0 | behaviour 50/55 pass, guards 3/3 pass | 2434 / 0 | 1m 38s | 53.0 s | ok |
| wrong-m2-shift-boundary-tag-uses | oracle / m2-shift-boundary-tag-uses | 0 | behaviour 42/55 pass, guards 3/3 pass | 2434 / 0 | 1m 50s | 58.6 s | ok |
| wrong-m4-drop-validate-tag-min | oracle / m4-drop-validate-tag-min | 0 | behaviour 33/55 pass, guards 3/3 pass | 2434 / 0 | 1m 33s | 49.3 s | ok |
| wrong-m5-alter-error-field-too-many-msg-option | oracle / m5-alter-error-field-too-many-msg-option | 0 | behaviour 53/55 pass, guards 3/3 pass | 2434 / 0 | 1m 27s | 51.6 s | ok |
| oracle-repeat | oracle / reference | 1 | behaviour 55/55 pass, guards 3/3 pass | 2434 / 0 | 1m 37s | 61.8 s | ok |

Feature tests: 55 behaviour (must fail without the change), 3 guard (must pass with and without it).
Guards protect: Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.

## Wrong patches
- `wrong-m1-flip-precedence-tag-src` (authored): Spec mutant (flip-precedence, node tag_src): Prefers env over cli for tag
- `wrong-m2-shift-boundary-tag-uses` (authored): Spec mutant (shift-boundary, node tag_uses): Off by one at max_count=3 for tag
- `wrong-m4-drop-validate-tag-min` (authored): Spec mutant (drop-validate, node tag_min): Does not check length on tag at all
- `wrong-m5-alter-error-field-too-many-msg-option` (authored): Spec mutant (alter-error-field, node too_many_msg-option): Error message uses count instead of param.opts for {option}
