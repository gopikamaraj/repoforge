# Stage 3: flag activation

The `activate` op (catalogue rows 1, 8 and 9; P1-D7) has three parameters:
- `unset_flag_value`: true at the pin, `not_default` for click ≤ 8.1;
- `default_true_sentinel`: none / all-flags / non-bool-flags (the pin) / non-bool-truthy (click 8.1);
- `env`: `bool` or `flag_value_if_set`.

| commit | verdict | spec tests | at P | upstream f2p | tries |
|---|---|---|---|---|---|
| 6c4a77ba | **encodable** | 30 | 13 failed | 0 (spec tests carry faithfulness) | 1 |
| c653ec82 | **encodable** | 30 | 13 failed | 4 | 1 |
| 17874977 | **encodable** | 37 | 12 failed | 1 | 1 |
| aa6f3601 | **encodable** | 47 | 3 failed | 1 | 1 |
| 8f300853 | behaviour-preserving | – | – | empty | – |
| a2456134 | behaviour-preserving | – | – | empty | – |

The prompt's rule for 8f300853 (behaviour-preserving if its f2p set is empty) was applied by `scripts/research/p1_preserving.py`, and the same check was applied to a2456134 (P1-D11).

Spec errors found by replaying at C, each fixed in the spec and not in the criteria:
- a non-boolean flag's UNSET default is None;
- non-boolean flag values pass through the type inferred from `flag_value`;
- 17874977 needs the non-bool-truthy sentinel.

In Stage 7 one oracle error in `env: flag_value_if_set` for `unset_flag_value: true` was found and fixed (P1-D13). 17874977 is unaffected because it uses `not_default`.
