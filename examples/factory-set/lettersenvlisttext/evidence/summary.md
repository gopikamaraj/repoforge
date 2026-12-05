# Validation of `click-lettersenvlisttext`: **ACCEPTED**

Validation id `20261205T141922Z-cbdd6a`, build `20261205T141852Z-cb9dc5`, contract `9e183a35d356a3a8`, total 565.1 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 69/69 pass, no guards | 2434 / 0 | 1m 7s | 39.7 s | ok |
| nop | nop / none | 0.0 | behaviour 0/69 pass, no guards | 2434 / 0 | 1m 5s | 40.2 s | ok |
| wrong-m3-drop-validate-text-pattern | oracle / m3-drop-validate-text-pattern | 0.927536 | behaviour 64/69 pass, no guards | 2434 / 0 | 1m 9s | 40.4 s | ok |
| wrong-m5-alter-error-field-text-pattern-msg-value | oracle / m5-alter-error-field-text-pattern-msg-value | 0.927536 | behaviour 64/69 pass, no guards | 2434 / 0 | 1m 8s | 40.4 s | ok |
| wrong-m6-alter-grammar-text-split-env-strip-items | oracle / m6-alter-grammar-text-split-env-strip-items | 0.927536 | behaviour 64/69 pass, no guards | 2434 / 0 | 1m 9s | 39.2 s | ok |
| wrong-m7-alter-grammar-text-split-env-drop-empty | oracle / m7-alter-grammar-text-split-env-drop-empty | 0.942029 | behaviour 65/69 pass, no guards | 2434 / 0 | 1m 8s | 39.0 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 69/69 pass, no guards | 2434 / 0 | 1m 8s | 40.3 s | ok |

Feature tests: 69 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m3-drop-validate-text-pattern` (authored): Spec mutant (drop-validate, node text_pattern): Does not check regex on text at all
- `wrong-m5-alter-error-field-text-pattern-msg-value` (authored): Spec mutant (alter-error-field, node text_pattern_msg-value): Error message uses raw.str instead of raw.repr for {value}
- `wrong-m6-alter-grammar-text-split-env-strip-items` (authored): Spec mutant (alter-grammar, node text_split_env-strip_items): Grammar of text with strip_items=False
- `wrong-m7-alter-grammar-text-split-env-drop-empty` (authored): Spec mutant (alter-grammar, node text_split_env-drop_empty): Grammar of text with drop_empty=False
