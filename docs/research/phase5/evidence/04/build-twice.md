# Build twice (P5-D16): three proofs per contract

`scripts/research/p5_build_twice.py`; full record `build-twice.json` (first attempt, image ids only: `build-twice-run1.json`).

Volatile fields removed from `repoforge-build.json` before comparing: `build_id`, `built_at`, `contract_dir`, `calibration.image_build_seconds`, `calibration.runs.*.logs`, `calibration.runs.*.seconds`, `calibration.env_image_id`, `calibration.verifier_image_id`.

| Contract | (a) package files differing / build-json fields differing | package tree SHA-256 (build 1 = build 2) | (b) env image tree: entries, SHA-256, identical | (b) verifier image tree: entries, SHA-256, identical | (c) Harbor verdict, build 1 / build 2 | (c) every run's reward and counts equal | extra: layer digests equal | extra: image ids |
|---|---|---|---|---|---|---|---|---|
| `count-cap` | 0 of 14 / 0 | `d84096f2c6d713ea` | 9654, `d16bcc21c6657f88`, yes | 9480, `53a5985caea26fa2`, yes | ACCEPTED / ACCEPTED | yes (5 runs) | yes | differ (as expected) |
| `value-pattern` | 0 of 14 / 0 | `0f1006b5c433b3b7` | 9654, `d16bcc21c6657f88`, yes | 9480, `43ffd837f92e6fa0`, yes | ACCEPTED / ACCEPTED | yes (5 runs) | yes | differ (as expected) |
| `variadic-min` | 0 of 14 / 0 | `013e11166ee5350d` | 9654, `d16bcc21c6657f88`, yes | 9480, `a333e561381caf77`, yes | ACCEPTED / ACCEPTED | yes (7 runs) | yes | differ (as expected) |

The env image tree is the same for all three contracts (click at the pin); the verifier image tree differs per contract.
Runs compared under (c): oracle, nop, oracle repeat and each wrong patch; per run the reward, feature tests passed/total and regression passed/failed.
