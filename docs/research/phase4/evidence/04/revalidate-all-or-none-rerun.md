# Factory report (repoforge-0.1.0, 2026-11-28 09:35 UTC)

1 contract(s), 1 accepted, total wall time 1408.5 s (23.5 min).

Feature tests are split into **behaviour** tests (must fail without the change) and **guard** tests (already pass at the pin; must pass with and without the change). The validator enforces both groups in the oracle and nop runs, not only the reward.

| Contract | Type | Prior attempt | Verdict | Oracle | Nop | Wrong patches (derived from public PRs) | Wrong-patch rewards | Oracle repeat | Repro pin -> ref | Build s | Validate s | Total s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `all-or-none` | feature | none | **ACCEPTED** | 1 (behaviour 66/66 pass, guards 3/3 pass) | 0 (behaviour 0/66 pass, guards 3/3 pass) | 4 (0) | 0,0,0,0 | 1 (behaviour 66/66 pass, guards 3/3 pass) | - | 69.5 | 1339.0 | 1408.5 |

## What the guard tests protect

- `all-or-none` (3 guards): Guard tests run the same command without the new keyword and check that click behaves exactly as before.

## Wrong patches

- `all-or-none` / `m1-narrow-sources-tls-group-cli` (authored): Spec mutant (narrow-sources, node tls_group-cli): Does not count values from cli as explicit
- `all-or-none` / `m3-widen-sources-tls-group-config` (authored): Spec mutant (widen-sources, node tls_group-config): Also counts default-map values as explicit
- `all-or-none` / `m4-alter-error-field-group-msg-missing` (authored): Spec mutant (alter-error-field, node group_msg-missing): Error message uses given.opts instead of missing.opts for {missing}
- `all-or-none` / `m2-narrow-sources-tls-group-env` (authored): Spec mutant (narrow-sources, node tls_group-env): Does not count values from env as explicit

## Evidence

- `all-or-none`: `workspace/p4-revalidate/validations/click-all-or-none/20261128T091336Z-a92546`
