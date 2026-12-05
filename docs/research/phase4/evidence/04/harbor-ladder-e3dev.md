# Factory report (repoforge-0.1.0, 2026-11-28 10:28 UTC)

2 contract(s), 2 accepted, total wall time 3150.2 s (52.5 min).

Feature tests are split into **behaviour** tests (must fail without the change) and **guard** tests (already pass at the pin; must pass with and without the change). The validator enforces both groups in the oracle and nop runs, not only the reward.

| Contract | Type | Prior attempt | Verdict | Oracle | Nop | Wrong patches (derived from public PRs) | Wrong-patch rewards | Oracle repeat | Repro pin -> ref | Build s | Validate s | Total s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `conflicts-with` | feature | none | **ACCEPTED** | 1 (behaviour 88/88 pass, guards 3/3 pass) | 0 (behaviour 0/88 pass, guards 3/3 pass) | 4 (0) | 0,0,0,0 | 1 (behaviour 88/88 pass, guards 3/3 pass) | - | 131.3 | 1567.3 | 1698.6 |
| `duration` | feature | none | **ACCEPTED** | 1 (behaviour 81/81 pass, no guards) | 0 (behaviour 0/81 pass, no guards) | 4 (0) | 0,0,0,0 | 1 (behaviour 81/81 pass, no guards) | - | 102.0 | 1349.6 | 1451.6 |

## What the guard tests protect

- `conflicts-with` (3 guards): Guard tests run the same command (or help record) without the new keyword and check that click behaves exactly as before.
- `duration` (0 guards): no guards; every feature test needs the change.

## Wrong patches

- `conflicts-with` / `m1-flip-precedence-json-src` (authored): Spec mutant (flip-precedence, node json_src): Prefers env over cli for json_
- `conflicts-with` / `m4-one-way-conflict-json-vs-yaml` (authored): Spec mutant (one-way-conflict, node json_vs_yaml): Checks a conflict only from the declaring option, so it is missed when the other option is processed after it
- `conflicts-with` / `m5-narrow-sources-json-vs-yaml-cli` (authored): Spec mutant (narrow-sources, node json_vs_yaml-cli): Does not count values from cli as explicit
- `conflicts-with` / `m7-widen-sources-json-vs-yaml-config` (authored): Spec mutant (widen-sources, node json_vs_yaml-config): Also counts default-map values as explicit
- `duration` / `m1-flip-precedence-t-src` (authored): Spec mutant (flip-precedence, node t_src): Prefers env over cli for timeout
- `duration` / `m2-shift-boundary-t-min-min` (authored): Spec mutant (shift-boundary, node t_min-min): Off by one at the min bound of timeout (range min=30 treated as exclusive)
- `duration` / `m4-drop-validate-t-min` (authored): Spec mutant (drop-validate, node t_min): Does not check range on timeout at all
- `duration` / `m6-alter-error-field-invalid-msg-value` (authored): Spec mutant (alter-error-field, node invalid_msg-value): Error message uses raw.str instead of raw.repr for {value}

## Evidence

- `conflicts-with`: `workspace/p4-harbor/validations/click-conflicts-with/20261128T093813Z-36e82b`
- `duration`: `workspace/p4-harbor/validations/click-duration/20261128T100603Z-ac0571`
