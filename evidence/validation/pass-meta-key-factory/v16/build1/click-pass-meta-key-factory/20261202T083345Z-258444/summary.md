# Validation of `click-pass-meta-key-factory`: **ACCEPTED**

Validation id `20261202T083345Z-258444`, build `20261202T083100Z-68dd00`, contract `eac5499a5c1e504d`, total 702.4 s.

| Run | Agent / patch | Reward | Feature tests | Regression pass / fail | Harbor job | Verifier | Checks |
|---|---|---|---|---|---|---|---|
| oracle | oracle / reference | 1.0 | behaviour 5/5 pass, guards 5/5 pass | 2434 / 0 | 1m 26s | 50.8 s | ok |
| nop | nop / none | 0.0 | behaviour 0/5 pass, guards 5/5 pass | 2434 / 0 | 1m 27s | 54.2 s | ok |
| wrong-w1-break-r1a-not-stored | oracle / w1-break-r1a-not-stored | 0.8 | behaviour 4/5 pass, guards 5/5 pass | 2434 / 0 | 1m 36s | 56.9 s | ok |
| wrong-w2-break-r1b-treats-none-as-missing | oracle / w2-break-r1b-treats-none-as-missing | 0.8 | behaviour 4/5 pass, guards 5/5 pass | 2434 / 0 | 1m 30s | 51.6 s | ok |
| wrong-w3-break-r1e-always-calls-factory | oracle / w3-break-r1e-always-calls-factory | 0.0 | behaviour 0/5 pass, guards 1/5 pass | 2432 / 2 | 1m 40s | 60.4 s | ok |
| oracle-repeat | oracle / reference | 1.0 | behaviour 5/5 pass, guards 5/5 pass | 2434 / 0 | 1m 41s | 59.0 s | ok |

Feature tests: 5 behaviour (must fail without the change), 5 guard (must pass with and without it).
Guards protect: If `meta_factory` is not given, `pass_meta_key` behaves exactly as it does now: it passes `ctx.meta[key]`, raises `KeyError` for a missing key, and keeps the `doc_description`-based docstring of the returned decorator.

## Wrong patches
- `wrong-w1-break-r1a-not-stored` (authored): R1: The decorator calls the factory and passes the value to the function, but fails to store the result in `ctx.meta`, violating rule R1(a) which requires the value to be stored for subsequent calls.
- `wrong-w2-break-r1b-treats-none-as-missing` (authored): R1: The implementation uses `if meta.get(key) is None` instead of `key not in meta`, which violates rule R1(b) because it will trigger the factory even if the key exists but its value is explicitly `None`.
- `wrong-w3-break-r1e-always-calls-factory` (authored): R1: The implementation checks `if meta_factory is not None` but forgets to check `key not in meta`, causing the factory to be called every time the decorator is invoked, even if the key is already present. This violates R1(b).
