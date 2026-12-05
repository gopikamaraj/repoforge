# Validation of `click-colorenvlistname`: **ACCEPTED**

Validation id `20261205T144338Z-018869`, build `20261205T144303Z-ac4efe`, contract `dbe8ba6a28c99993`, total 671.2 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 71/71 pass, no guards | 2434 / 0 | 1m 17s | 45.0 s | ok |
| nop | nop / none | 0.0 | behaviour 0/71 pass, no guards | 2434 / 0 | 1m 19s | 47.8 s | ok |
| wrong-m3-drop-validate-color-one-of | oracle / m3-drop-validate-color-one-of | 0.915493 | behaviour 65/71 pass, no guards | 2434 / 0 | 1m 21s | 47.6 s | ok |
| wrong-m5-alter-error-field-color-one-of-msg-value | oracle / m5-alter-error-field-color-one-of-msg-value | 0.915493 | behaviour 65/71 pass, no guards | 2434 / 0 | 1m 26s | 49.6 s | ok |
| wrong-m6-alter-grammar-color-split-env-strip-items | oracle / m6-alter-grammar-color-split-env-strip-items | 0.929577 | behaviour 66/71 pass, no guards | 2434 / 0 | 1m 18s | 45.8 s | ok |
| wrong-m7-alter-grammar-color-split-env-drop-empty | oracle / m7-alter-grammar-color-split-env-drop-empty | 0.943662 | behaviour 67/71 pass, no guards | 2434 / 0 | 1m 19s | 46.2 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 71/71 pass, no guards | 2434 / 0 | 1m 13s | 41.1 s | ok |

Feature tests: 71 behaviour (must fail without the change), 0 guard (must pass with and without it).

## Wrong patches
- `wrong-m3-drop-validate-color-one-of` (authored): Spec mutant (drop-validate, node color_one_of): Does not check one_of on color at all
- `wrong-m5-alter-error-field-color-one-of-msg-value` (authored): Spec mutant (alter-error-field, node color_one_of_msg-value): Error message uses raw.str instead of raw.repr for {value}
- `wrong-m6-alter-grammar-color-split-env-strip-items` (authored): Spec mutant (alter-grammar, node color_split_env-strip_items): Grammar of color with strip_items=False
- `wrong-m7-alter-grammar-color-split-env-drop-empty` (authored): Spec mutant (alter-grammar, node color_split_env-drop_empty): Grammar of color with drop_empty=False
