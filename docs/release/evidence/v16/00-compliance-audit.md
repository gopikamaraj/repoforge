# v1.6 Stage 0: compliance audit (before)

Source: `scripts/release/v16_audit.py` (static scan of every package in `tasks/MANIFEST.json`; raw rows in `00-compliance-audit.json`, table in `00-audit-table.md`); nop numbers from `evidence/VALIDATION_SUMMARY.md` and `evidence/validation/*/nop-feature-tests.txt`. Audit date 2 Dec 2026.

| Rule (Participant Guide) | Finding at `v1.5-submission` | Status |
|---|---|---|
| 1. No bug-fix tasks; every task starts from an unmodified real commit | 7 `click-bug-*` packages (type bugfix, start from a modified repository). The reference examples `envvar-error-hint` and `invoke-parameter-source` are also typed `bugfix` in the manifest. | **FAIL** (7 counted + 2 reference) |
| 2. Exactly one repository | 25 click + 4 zod counted; zod-duration also present in `tasks/variety` (partial build left by the killed run) | **FAIL** |
| 3. `base_commit` = full 40-hex hash in `task.toml` | the 40-hex hash is present as `repo_commit` (34/34), but there is no key named `base_commit` | **FAIL** (name) |
| 3. Generated features not upstream | checked by the nearest-neighbour and upstream searches of v1.3 to v1.5 (`evidence/`), not re-run here | carried over |
| 4. `tests/fail_to_pass.json`, `tests/pass_to_pass.json` | absent in all packages | **FAIL** |
| 4. Licensing in `task.toml` | no licence field in any package | **FAIL** |
| 4. Dockerfile at the recorded commit | `environment/Dockerfile` present, builds the pin | pass |
| 5. nop 0.0 / oracle 1.0 with the exact `harbor run` commands | validated through `repoforge task validate` (Harbor underneath); the literal commands of rule 5 were not run per package | **partial** |
| 6. Reward = share of feature tests passed, 0 if any regression fails | `score.py` is binary (`reward = int(...)`): 0 or 1, no partial credit | **FAIL** |
| 6. At nop, no feature test passes | Many "feature" tests already pass at base (they are guards): e.g. `default-context` 27/67, `envvar-error-hint` 6/15, `metavar-ellipsis` 7/13, `invoke-parameter-source` 5/18, `all-or-none` 3/69. Under rule 6 these nop runs would score above 0.0; binary scoring hid it | **FAIL** under rule 6 |
| 7. No network or credentials in tests | no network call in any `tests/test_feature*` (static grep: 0 hits); Docker-no-network run still to do (Stage 2.5) | pass (static) |
| 7. Reliability: deterministic packages | `repoforge_snapshot_id` missing in the 11 variety packages (built without `--clone`); decision V16-D1 | fix pending regeneration |

What must change: remove the 7 bugfix tasks and move zod (Stage 1); add `base_commit`, a licence, `fail_to_pass.json`, `pass_to_pass.json` and the partial-credit formula, and move guard tests out of the feature set so nop scores exactly 0.0 (Stage 2); re-validate with the official commands (Stage 3).

Open question for Stage 1: the reference examples `envvar-error-hint` and `invoke-parameter-source` are typed bugfix. They are not counted, but rule 1 says no bug-fix tasks; they need a decision (V16-D2).
