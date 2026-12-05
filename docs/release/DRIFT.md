# Drift: what changed when every shipped task was rebuilt from its source

The release rebuilt each shipped task from its source with the code on this branch, and no model: IR-spec contracts
from their spec (`scripts/release/rebuild_contracts.py`, plan `docs/release/rebuild-plan.json`), and every package from
its contract (`repoforge task build`, inside `scripts/release/validate_set.py`). Nothing was edited by hand. The base is
`a10c1a7` (the tip of `research/specgen2`, where this branch starts). The tables below are computed by
`scripts/release/drift_report.py`; this section explains them.

**Why the artefacts drifted.** Each was built when it was made, and the code kept changing after that:

- **Feature tests (5 IR contracts, +12/-1 each: all-or-none, env-presence, envvar-first, key-value, max-uses).** The test generator gained an `input=` argument to `invoke` and an
  `expect_exit` helper, for eager flags and prompts (specgen round 2). The tests' cases and expected outcomes are
  unchanged; Lean certifies them again (`evidence/lean/summary.json`).
- **`option-example`'s tests (+126/-79) and reference.** Its committed tests came from an older generator run. The
  rebuild regenerated them: 81 feature tests at the base, 87 now (`tests/feature_tests.txt`), and the reference patch
  came out smaller (+4/-8). Harbor ACCEPTED the rebuilt package, built twice identically.
- **Wrong patches.** The mutant generator now orders and filters mutants differently (precedence flips first), so
  `key-value`, `max-uses` and `option-example` have a different set of wrong patches, each kept only if a test kills it.
  `option-example`'s `m2-flip-precedence-user-src` is broader than its spec mutant (labelled in
  `tasks/SUBMISSION_SET.md` and `LIMITATIONS.md`).
- **Provenance fields in `contract.toml`.** `wrong_patches_provenance` is now a list (`["deterministic"]`), and the
  three Phase 5 contracts lose their `llm_*` fields: their references were rebuilt with the heuristic ranker (code),
  because the Phase 5 decision logs no longer answer the current advisor's questions (the candidate lists changed in
  SG2-D1). `value-pattern`'s reference changed as a result (+6/-6); `variadic-min` and `count-cap` came out the same.
- **Package files.** A changed contract changes its hash, which every package's `README.md` and `task.toml` name.
  The five Step 2 reference packages were built at Step 2, before two builder changes: apt packages pinned to exact
  Debian versions (`a257eec`) and a non-root agent user that owns `/app` (`ce36f4f`, `task.toml` `[agent].user`).
  Their rebuilt Dockerfiles and `task.toml` carry both. The four LLM-first packages were already built with both and
  came out identical.
- **Not rebuilt into the set.** `argument-hint` and `argument-envvar-help` (Phase 3, model-written references) did not
  rebuild without a model at 40 and 200 compiles; they are excluded. `option-hint` rebuilt but is a strict duplicate
  of `option-example`. See `tasks/SUBMISSION_SET.md`.


## Contracts rebuilt from their specs

| Contract | Tries | Produced by | Files changed (+/-) | Files added | Files removed |
|---|---|---|---|---|---|
| `contracts/research-ir/all-or-none` | 1 | deterministic+search; no flags | contract.toml (+2/-2), test_feature.py (+12/-1) | - | - |
| `contracts/research-ir/argument-envvar-help` | 3 | kept: no try produced a contract | none | - | - |
| `contracts/research-ir/argument-hint` | 3 | kept: no try produced a contract | none | - | - |
| `contracts/research-ir/count-cap` | 2 | bundle; --advisor heuristic; the Phase 5 decision log does not answer the current code's questions | contract.toml (+0/-4) | - | - |
| `contracts/research-ir/count-range` | 1 | deterministic+search; no flags | contract.toml (+1/-1) | - | - |
| `contracts/research-ir/default-context` | 1 | deterministic+search; no flags | contract.toml (+2/-2) | - | - |
| `contracts/research-ir/env-presence` | 1 | deterministic+search; no flags | contract.toml (+1/-1), test_feature.py (+12/-1) | - | - |
| `contracts/research-ir/envvar-first` | 1 | deterministic+search; no flags | contract.toml (+1/-1), test_feature.py (+12/-1) | - | - |
| `contracts/research-ir/key-value` | 1 | deterministic+search; no flags | contract.toml (+7/-7), test_feature.py (+12/-1), {m6-alter-grammar-def-pair-key-pattern.diff => m1-flip-precedence-def-src.diff} (+27/-2) | - | - |
| `contracts/research-ir/max-uses` | 1 | deterministic+search; no flags | contract.toml (+8/-8), test_feature.py (+12/-1), {m3-shift-boundary-tag-min-min.diff => m1-flip-precedence-tag-src.diff} (+27/-6) | - | - |
| `contracts/research-ir/option-example` | 1 | deterministic+search; no flags | contract.toml (+10/-10), instruction.md (+1/-0), reference.diff (+4/-8), test_feature.py (+126/-79), {m3-flip-precedence-mode-src.diff => m1-flip-precedence-timeout-src.diff} (+8/-15), m11-drop-help-fragment-help-example.diff (+3/-7), m12-alter-help-template-help-example.diff (+4/-8), m2-flip-precedence-user-src.diff (+4/-8) | - | - |
| `contracts/research-ir/option-hint` | 1 | deterministic+search; no flags | contract.toml (+8/-18) | m4-alter-help-template-help-hint.diff | m1-drop-help-fragment-help-default.diff, m2-alter-help-template-help-default.diff |
| `contracts/click/specgen/strip-value` | 1 | bundle; --advisor heuristic | none | - | - |
| `contracts/click/specgen/trim-value-min-size-value-regex` | 1 | bundle; --advisor heuristic | none | - | - |
| `contracts/click/specgen/trim-whitespace` | 1 | bundle; --advisor heuristic | none | - | - |
| `contracts/research-ir/value-pattern` | 2 | bundle; --advisor heuristic; the Phase 5 decision log does not answer the current code's questions | contract.toml (+0/-4), reference.diff (+6/-6) | - | - |
| `contracts/research-ir/variadic-min` | 2 | bundle; --advisor heuristic; the Phase 5 decision log does not answer the current code's questions | contract.toml (+0/-4) | - | - |

## Packages rebuilt from their contracts

| Package | Files that differ from the shipped package | Build record beyond volatile fields |
|---|---|---|
| `tasks/factory/click-conflicts-with` | `environment/Dockerfile`, `task.toml`, `tests/Dockerfile` | `calibration`, `files` |
| `tasks/factory/click-duration` | `environment/Dockerfile`, `task.toml`, `tests/Dockerfile` | `calibration`, `files` |
| `tasks/factory/click-envvar-error-hint` | `environment/Dockerfile`, `task.toml`, `tests/Dockerfile` | `calibration`, `files` |
| `tasks/factory/click-invoke-parameter-source` | `environment/Dockerfile`, `task.toml`, `tests/Dockerfile` | `calibration`, `files` |
| `tasks/factory/click-metavar-ellipsis` | `environment/Dockerfile`, `task.toml`, `tests/Dockerfile` | `calibration`, `files` |
| `tasks/generated/click-format-help-list` | none | none |
| `tasks/generated/click-format-test-result` | none | none |
| `tasks/generated/click-missing-prerequisite-error` | none | none |
| `tasks/generated/click-pass-meta-key-factory` | none | none |
| `tasks/research-ir/click-all-or-none` | `README.md`, `task.toml`, `tests/test_feature.py` | `calibration`, `contract_sha256`, `files`, `guard_note` |
| `tasks/research-ir/click-count-cap` | new package (none shipped at the release base) | - |
| `tasks/research-ir/click-count-range` | `README.md`, `task.toml` | `contract_sha256`, `files` |
| `tasks/research-ir/click-default-context` | `README.md`, `task.toml` | `contract_sha256`, `files` |
| `tasks/research-ir/click-env-presence` | `README.md`, `task.toml`, `tests/test_feature.py` | `calibration`, `contract_sha256`, `files` |
| `tasks/research-ir/click-envvar-first` | `README.md`, `task.toml`, `tests/test_feature.py` | `calibration`, `contract_sha256`, `files` |
| `tasks/research-ir/click-key-value` | `README.md`, `task.toml`, `tests/test_feature.py` | `calibration`, `contract_sha256`, `files`, `wrong_patches` |
| `tasks/research-ir/click-max-uses` | `README.md`, `task.toml`, `tests/test_feature.py` | `calibration`, `contract_sha256`, `files`, `guard_note`, `wrong_patches` |
| `tasks/research-ir/click-option-example` | `README.md`, `instruction.md`, `solution/patch.diff`, `task.toml`, `tests/feature_tests.txt`, `tests/test_feature.py` | `calibration`, `contract_sha256`, `files`, `guard_note`, `wrong_patches` |
| `tasks/research-ir/click-value-pattern` | new package (none shipped at the release base) | - |
| `tasks/research-ir/click-variadic-min` | new package (none shipped at the release base) | - |
| `tasks/specgen/click-strip-value` | new package (none shipped at the release base) | - |
| `tasks/specgen/click-trim-value-min-size-value-regex` | new package (none shipped at the release base) | - |
| `tasks/specgen/click-trim-whitespace` | new package (none shipped at the release base) | - |

## Policy fix (final merge, v1.1): the Path task no longer echoes a secret-named value

**This is a policy fix, not drift.** The code that built v1.0 would still rebuild v1.0's Path task byte for byte. What changed is a rule: a parameter whose name suggests a secret (`token`, `password`, `passwd`, `secret`, `key`, `api_key`, `credential`, `auth`) may never have its value rendered in an error message, help text or example output.
- **Where the rule lives:** `src/repoforge/ir/policy.py`. It is enforced in the spec lint, the specgen message-template filter and the instruction renderer.
- **Decisions:** `docs/release/FINAL_DECISIONS.md` (FM-D2).
- **Scan:** `docs/release/evidence/final/02-secret-echo-scan.md`.

**What was regenerated, in order** (no hand edit, no model call):

| Step | Before (v1.0) | After (v1.1) | Evidence |
|---|---|---|---|
| Spec choice `template2` (the pattern error) | `no-match`: `{value} does not match the required pattern.` with `value = raw.repr` (chosen by `gemma4:26b`) | `no-match-redacted`: `the value does not match the required pattern.` (re-made by the heuristic ranker; every other choice is the model's original one) | `docs/release/evidence/final/02-path-regen.json`; new log `docs/research/specgen2/runs/20261129T185957Z-specgen-model-s20261201/01-trim-value-min-size-value-regex.policy-fix.decisions.json` (replays byte for byte) |
| Spec `specs/click/specgen/trim-value-min-size-value-regex.ir.yaml` | spec SHA-256 `0f532f48…` | `3967e52f…`; header names the new log and the fix | +4/−3 lines |
| Contract (`scripts/research/pipeline.py`, `--advisor heuristic`) | — | reference rung `bundle`, 15 compiles, 0 model calls; the same 4 wrong patches (m2, m3, m5, m6). Spec mutants: 8 generated, 7 compiled and killed (v1.0: 9 and 8). The missing one is `m9-alter-error-field-token-pattern-msg-value`, which altered the `{value}` field the message no longer has | `docs/release/evidence/final/02-rebuild.json` |
| Contract files | | `instruction.md` +3/−3 (the message and its example; the `{value}` explanation goes); `reference.diff` and the 4 wrong patches +2/−2 each (the `self.fail(...)` line); `test_feature.py` +1/−1 (test `c017` expects the redacted message); `contract.toml` +1/−1 (spec hash) | `git diff afe76b4~1 ca6b24e -- contracts` |
| Lean (`repoforge lean certify`) | certified, 61/61 cases, 4/4 mutants | **certified, 61/61 cases, 4/4 mutants**, standard axioms | `docs/release/evidence/final/02-lean-certify-path.txt` |
| Package `tasks/specgen/click-trim-value-min-size-value-regex` | tree `f5c526b1…` | tree `28d7e309…`: README, instruction, patch, task.toml (contract hash), tests and build record differ | `tasks/MANIFEST.json` |
| Harbor (build 1) | ACCEPTED | **ACCEPTED**: oracle 1 (61/61), nop 0 (4/61), wrong patches 4/4 at 0, oracle repeat 1; baseline 2,434 passed | `evidence/validation/trim-value-min-size-value-regex/` |
| Build twice | identical | package files and build record identical; build 2's Harbor matrix and the image trees **UNVERIFIED** (run stopped for low memory, `FINAL_BLOCKERS.md` FB1) | `evidence/repeatability.md` |
| Duplicate scores | nearest `research-ir/key-value`, S_site 0.100 | unchanged (`nearest.json` byte-identical to the release's) | `docs/release/evidence/final/02-nearest.json` |

The other 22 shipped tasks had no echo and were not regenerated.
